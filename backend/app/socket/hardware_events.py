"""Socket.IO server for hardware real-time events."""

import socketio


# Create async Socket.IO server
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
    logger=False,
    engineio_logger=False,
)


@sio.event
async def connect(sid, environ):
    """Handle client connection."""
    print(f"🔌 Socket connected: {sid}")
    await sio.enter_room(sid, "hardware_dashboard")


@sio.event
async def disconnect(sid):
    """Handle client disconnection."""
    print(f"🔌 Socket disconnected: {sid}")


@sio.event
async def join_hardware_dashboard(sid, data=None):
    """Client explicitly joins the hardware dashboard room."""
    await sio.enter_room(sid, "hardware_dashboard")
    await sio.emit("joined", {"room": "hardware_dashboard"}, to=sid)


async def emit_nfc_tap(payload: dict):
    """Emit NFC tap event to hardware dashboard."""
    try:
        await sio.emit("nfc_tap", payload, room="hardware_dashboard")
    except Exception as e:
        print(f"⚠️  Socket emit nfc_tap failed: {e}")


async def emit_mesh_alert(payload: dict):
    """Emit mesh alert event to hardware dashboard."""
    try:
        await sio.emit("mesh_alert", payload, room="hardware_dashboard")
    except Exception as e:
        print(f"⚠️  Socket emit mesh_alert failed: {e}")


async def emit_kiosk_status(payload: dict):
    """Emit kiosk status event to hardware dashboard."""
    try:
        await sio.emit("kiosk_status", payload, room="hardware_dashboard")
    except Exception as e:
        print(f"⚠️  Socket emit kiosk_status failed: {e}")


async def emit_heartbeat(payload: dict):
    """Emit heartbeat event to hardware dashboard."""
    try:
        await sio.emit("heartbeat", payload, room="hardware_dashboard")
    except Exception as e:
        print(f"⚠️  Socket emit heartbeat failed: {e}")
