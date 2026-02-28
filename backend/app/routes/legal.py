"""Legal Aid routes — Legal aid center listings."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.civic import LegalAidCenter

router = APIRouter(prefix="/api/legal-aid", tags=["Legal Aid"])


@router.get("/")
async def list_legal_aid_centers(
    district: Optional[str] = None,
    state: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """List legal aid centers with optional district/state filter."""
    query = select(LegalAidCenter)

    if state:
        query = query.where(LegalAidCenter.state == state)
    if district:
        query = query.where(LegalAidCenter.district == district)

    result = await db.execute(query)
    centers = result.scalars().all()

    centers_data = []
    for c in centers:
        centers_data.append({
            "id": str(c.id),
            "name": c.name,
            "district": c.district,
            "state": c.state,
            "address": c.address,
            "phone": c.phone,
            "services": c.services or [],
            "lat": c.lat,
            "lng": c.lng,
        })

    return {
        "success": True,
        "data": {"centers": centers_data, "count": len(centers_data)},
    }
