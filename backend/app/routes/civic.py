"""Civic routes — Civic alerts and notifications."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.civic import CivicAlert

router = APIRouter(prefix="/api/civic", tags=["Civic"])


@router.get("/alerts")
async def list_civic_alerts(
    state: Optional[str] = None,
    district: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    """List active civic alerts with optional state/district filter."""
    query = select(CivicAlert).where(CivicAlert.is_active == True)

    if state:
        query = query.where(CivicAlert.state == state)
    if district:
        query = query.where(CivicAlert.district == district)

    query = query.order_by(CivicAlert.created_at.desc())

    result = await db.execute(query)
    alerts = result.scalars().all()

    alerts_data = []
    for a in alerts:
        alerts_data.append({
            "id": str(a.id),
            "title": a.title,
            "description": a.description,
            "state": a.state,
            "district": a.district,
            "category": a.category,
            "deadline": a.deadline.isoformat() if a.deadline else None,
            "is_active": a.is_active,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        })

    return {
        "success": True,
        "data": {"alerts": alerts_data, "count": len(alerts_data)},
    }
