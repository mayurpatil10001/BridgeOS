"""Pydantic schemas for citizen-related requests and responses."""

from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
from datetime import datetime


# ── Request Schemas ──────────────────────────────────────────────

class CitizenRegister(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    state: str
    district: str
    age: int = Field(ge=1, le=150)
    gender: str
    income_range: str
    bpl_status: bool = False
    occupation: str
    special_categories: Optional[list[str]] = []
    language: str = "en"
    password: Optional[str] = None
    nfc_card_id: Optional[str] = None


class CitizenLogin(BaseModel):
    phone: str
    password: str


class NFCLogin(BaseModel):
    nfc_card_id: str


class CitizenUpdate(BaseModel):
    name: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    income_range: Optional[str] = None
    bpl_status: Optional[bool] = None
    occupation: Optional[str] = None
    special_categories: Optional[list[str]] = None
    language: Optional[str] = None
    nfc_card_id: Optional[str] = None


# ── Response Schemas ─────────────────────────────────────────────

class CitizenResponse(BaseModel):
    id: UUID
    name: Optional[str] = None
    state: str
    district: str
    age: int
    gender: str
    income_range: str
    bpl_status: bool
    occupation: str
    special_categories: Optional[list[str]] = []
    language: str
    nfc_card_id: Optional[str] = None
    phone: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    success: bool = True
    data: dict
