"""Weekly Matches — Re-run matching for all citizens every Monday."""

from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.models.citizen import Citizen
from app.services.matching_service import match_schemes
from app.dependencies import redis_client


async def weekly_matches_job():
    """Re-run scheme matching for all active citizens.
    
    Runs every Monday at 6 AM. Refreshes match results
    to catch newly added schemes.
    """
    print(f"🔄 [weekly_matches] Running at {datetime.utcnow().isoformat()}")

    try:
        async with async_session_factory() as db:
            result = await db.execute(select(Citizen))
            citizens = result.scalars().all()
            print(f"🔄 [weekly_matches] Processing {len(citizens)} citizens")

            success_count = 0
            error_count = 0

            for citizen in citizens:
                try:
                    await match_schemes(citizen, db, redis_client)
                    success_count += 1
                except Exception as e:
                    error_count += 1
                    print(f"⚠️  [weekly_matches] Failed for citizen {citizen.id}: {e}")

            print(
                f"✅ [weekly_matches] Completed: {success_count} success, "
                f"{error_count} errors"
            )

    except Exception as e:
        print(f"❌ [weekly_matches] Job failed: {e}")


async def expire_alerts_job():
    """Deactivate expired civic alerts.
    
    Runs daily at midnight.
    """
    print(f"🔄 [expire_alerts] Running at {datetime.utcnow().isoformat()}")

    try:
        from app.models.civic import CivicAlert

        async with async_session_factory() as db:
            result = await db.execute(
                select(CivicAlert).where(CivicAlert.is_active == True)
            )
            alerts = result.scalars().all()

            expired = 0
            for alert in alerts:
                if alert.deadline and alert.deadline < datetime.utcnow():
                    alert.is_active = False
                    expired += 1

            if expired > 0:
                await db.commit()

            print(f"✅ [expire_alerts] Deactivated {expired} expired alerts")

    except Exception as e:
        print(f"❌ [expire_alerts] Job failed: {e}")
