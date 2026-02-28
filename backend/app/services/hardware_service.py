"""Hardware Service — Manages IoT device communication and event logging."""

from datetime import datetime
from uuid import UUID
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hardware import HardwareEvent
from app.models.citizen import Citizen
from app.models.scheme import Scheme


async def log_hardware_event(
    db: AsyncSession,
    event_type: str,
    node_id: str,
    citizen_id: Optional[UUID] = None,
    payload: Optional[dict] = None,
) -> HardwareEvent:
    """Log a hardware event to the database."""
    event = HardwareEvent(
        event_type=event_type,
        node_id=node_id,
        citizen_id=citizen_id,
        payload=payload or {},
        timestamp=datetime.utcnow(),
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event


async def lookup_citizen_by_nfc(
    db: AsyncSession, card_uid: str
) -> Optional[Citizen]:
    """Look up a citizen by their NFC card UID."""
    result = await db.execute(
        select(Citizen).where(Citizen.nfc_card_id == card_uid)
    )
    return result.scalar_one_or_none()


async def get_hardware_status(db: AsyncSession) -> dict:
    """Get current hardware infrastructure status."""
    scheme_count_result = await db.execute(
        select(Scheme).where(Scheme.is_active == True)
    )
    schemes = scheme_count_result.scalars().all()

    from app.models.civic import CivicAlert
    alerts_result = await db.execute(
        select(CivicAlert).where(CivicAlert.is_active == True)
    )
    alerts = alerts_result.scalars().all()

    return {
        "scheme_count": len(schemes),
        "latest_update": datetime.utcnow().isoformat(),
        "alerts_active": len(alerts),
        "server_time": datetime.utcnow().isoformat(),
    }


async def get_recent_events(
    db: AsyncSession, limit: int = 50
) -> list[dict]:
    """Get recent hardware events for the dashboard."""
    result = await db.execute(
        select(HardwareEvent)
        .order_by(HardwareEvent.timestamp.desc())
        .limit(limit)
    )
    events = result.scalars().all()
    
    event_list = []
    for e in events:
        event_list.append({
            "id": str(e.id),
            "event_type": e.event_type,
            "node_id": e.node_id,
            "citizen_id": str(e.citizen_id) if e.citizen_id else None,
            "payload": e.payload,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
        })
    return event_list
