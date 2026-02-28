"""Hardware routes — NFC tap, mesh alerts, heartbeat, status, events.

All routes ALWAYS return HTTP 200 — ESP32 and RPi cannot handle 4xx/5xx.
"""

from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Request, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.scheme import Scheme
from app.schemas.hardware import NFCTapRequest, MeshAlertRequest, HeartbeatRequest
from app.middleware.hardware_auth import verify_hardware_key
from app.services import hardware_service
from app.services.matching_service import match_schemes
from app.socket.hardware_events import (
    emit_nfc_tap,
    emit_mesh_alert,
    emit_kiosk_status,
    emit_heartbeat,
)
from app.dependencies import get_redis

router = APIRouter(prefix="/api/hardware", tags=["Hardware"])


@router.post("/nfc-tap")
async def nfc_tap(
    data: NFCTapRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Handle NFC card tap from ESP32 kiosk."""
    try:
        # Verify hardware key
        try:
            await verify_hardware_key(request)
        except ValueError as e:
            return {"success": False, "error": str(e)}

        # Look up citizen by NFC card
        citizen = await hardware_service.lookup_citizen_by_nfc(db, data.card_uid)
        if not citizen:
            # Log event even for unknown card
            await hardware_service.log_hardware_event(
                db, "nfc_tap", data.node_id,
                payload={"card_uid": data.card_uid, "status": "unknown_card"},
            )
            return {
                "success": False,
                "error": "Card not registered",
                "data": {"card_uid": data.card_uid},
            }

        # Run scheme matching
        matched_schemes = await match_schemes(citizen, db, redis_client)

        # Log hardware event
        await hardware_service.log_hardware_event(
            db, "nfc_tap", data.node_id,
            citizen_id=citizen.id,
            payload={
                "card_uid": data.card_uid,
                "matched_count": len(matched_schemes),
            },
        )

        # Emit socket event (fire even if DB logging fails)
        socket_payload = {
            "citizen_id": str(citizen.id),
            "citizen_name": citizen.name or "Unknown",
            "district": citizen.district,
            "state": citizen.state,
            "matched_schemes": [
                {
                    "name": m.get("scheme", {}).get("name", ""),
                    "benefit": m.get("scheme", {}).get("benefit", ""),
                    "match_score": m.get("match_score", 0),
                }
                for m in matched_schemes[:5]
            ],
            "timestamp": datetime.utcnow().isoformat(),
            "node_id": data.node_id,
        }
        await emit_nfc_tap(socket_payload)

        return {
            "success": True,
            "data": {
                "citizen": {
                    "id": str(citizen.id),
                    "name": citizen.name,
                    "state": citizen.state,
                    "district": citizen.district,
                },
                "matched_schemes": matched_schemes,
            },
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/mesh-alert")
async def mesh_alert(
    data: MeshAlertRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Handle mesh alert from ESP32 mesh node."""
    try:
        try:
            await verify_hardware_key(request)
        except ValueError as e:
            return {"success": False, "error": str(e)}

        # Log event
        await hardware_service.log_hardware_event(
            db, "mesh_alert", data.node_id,
            payload={"message": data.message, "alert_type": data.alert_type},
        )

        # Emit socket event
        await emit_mesh_alert({
            "message": data.message,
            "node_id": data.node_id,
            "timestamp": datetime.utcnow().isoformat(),
        })

        return {"success": True}

    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/heartbeat")
async def heartbeat(
    data: HeartbeatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Handle heartbeat from hardware nodes."""
    try:
        try:
            await verify_hardware_key(request)
        except ValueError as e:
            return {"success": False, "error": str(e)}

        # Log event
        await hardware_service.log_hardware_event(
            db, "heartbeat", data.node_id,
            payload={
                "type": data.type,
                "status": data.status,
                "uptime": data.uptime,
                "language": data.language,
            },
        )

        # Emit socket events
        await emit_heartbeat({
            "node_id": data.node_id,
            "type": data.type,
            "timestamp": datetime.utcnow().isoformat(),
            "status": data.status,
        })

        if data.type == "rpi":
            await emit_kiosk_status({
                "uptime": data.uptime,
                "language": data.language,
                "last_sync": datetime.utcnow().isoformat(),
                "node_id": data.node_id,
                "status": data.status,
            })

        # Get scheme count for RPi sync
        scheme_count = await db.execute(
            select(Scheme).where(Scheme.is_active == True)
        )
        count = len(scheme_count.scalars().all())

        return {
            "success": True,
            "data": {
                "server_time": datetime.utcnow().isoformat(),
                "latest_scheme_count": count,
            },
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/status")
async def get_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Get current hardware infrastructure status. Used by RPi on startup."""
    try:
        try:
            await verify_hardware_key(request)
        except ValueError as e:
            return {"success": False, "error": str(e)}

        status = await hardware_service.get_hardware_status(db)
        return {"success": True, "data": status}

    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/events")
async def get_events(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Get recent hardware events for the dashboard page."""
    try:
        events = await hardware_service.get_recent_events(db, limit)
        return {"success": True, "data": {"events": events, "count": len(events)}}
    except Exception as e:
        return {"success": False, "error": str(e)}
