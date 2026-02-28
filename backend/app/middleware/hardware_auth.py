"""Hardware authentication middleware.

All /api/hardware routes require a valid x-hardware-key header.
Returns HTTP 200 with success: false on auth failure (ESP32 compatibility).
"""

from fastapi import Request, HTTPException
from app.config import settings


VALID_HARDWARE_KEYS = {
    "rpi": settings.HARDWARE_KEY_RPI,
    "esp32_1": settings.HARDWARE_KEY_ESP32_1,
    "esp32_2": settings.HARDWARE_KEY_ESP32_2,
}


async def verify_hardware_key(request: Request) -> str:
    """Verify the x-hardware-key header matches a valid hardware key.
    
    Returns the node_id associated with the key.
    Raises an exception that the route handler catches and returns 200.
    """
    hw_key = request.headers.get("x-hardware-key")
    if not hw_key:
        raise ValueError("Missing x-hardware-key header")

    for node_id, valid_key in VALID_HARDWARE_KEYS.items():
        if hw_key == valid_key:
            return node_id

    raise ValueError("Invalid hardware key")
