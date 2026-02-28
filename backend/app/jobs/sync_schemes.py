"""Sync Schemes — Daily background job to update scheme data."""

from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.models.scheme import Scheme


async def sync_schemes_job():
    """Sync scheme data from external sources.
    
    Runs daily at 2 AM. In production, would fetch from MyScheme API.
    For hackathon, just logs that it ran.
    """
    print(f"🔄 [sync_schemes] Running at {datetime.utcnow().isoformat()}")
    
    try:
        async with async_session_factory() as db:
            # Count active schemes
            result = await db.execute(
                select(Scheme).where(Scheme.is_active == True)
            )
            schemes = result.scalars().all()
            print(f"🔄 [sync_schemes] Found {len(schemes)} active schemes")

            # In production: Fetch from MyScheme API and update records
            # For now, just verify data integrity
            deactivated = 0
            for scheme in schemes:
                if scheme.deadline and scheme.deadline < datetime.utcnow():
                    scheme.is_active = False
                    deactivated += 1

            if deactivated > 0:
                await db.commit()
                print(f"🔄 [sync_schemes] Deactivated {deactivated} expired schemes")

            # Clear Redis cache for schemes
            from app.dependencies import redis_client
            if redis_client:
                try:
                    keys = []
                    async for key in redis_client.scan_iter("matches:*"):
                        keys.append(key)
                    if keys:
                        await redis_client.delete(*keys)
                        print(f"🔄 [sync_schemes] Cleared {len(keys)} cache entries")
                except Exception as e:
                    print(f"⚠️  [sync_schemes] Cache clear failed: {e}")

    except Exception as e:
        print(f"❌ [sync_schemes] Job failed: {e}")

    print(f"✅ [sync_schemes] Completed at {datetime.utcnow().isoformat()}")
