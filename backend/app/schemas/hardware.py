"""Pydantic schemas for hardware-related requests and responses."""

from pydantic import BaseModel
from typing import Optional


class NFCTapRequest(BaseModel):
    card_uid: str
    node_id: str = "esp32_1"


class MeshAlertRequest(BaseModel):
    message: str
    node_id: str = "esp32_2"
    alert_type: str = "info"


class HeartbeatRequest(BaseModel):
    node_id: str
    type: str
    status: str = "online"
    uptime: Optional[int] = None
    language: Optional[str] = None


class HardwareEventResponse(BaseModel):
    success: bool = True
    data: Optional[dict] = None
    error: Optional[str] = None
