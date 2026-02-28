"""Pydantic schemas for scheme-related requests and responses."""

from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime


class SchemeMatchRequest(BaseModel):
    state: str
    district: str
    age: int
    gender: str
    income_range: str
    bpl_status: bool = False
    occupation: str
    special_categories: Optional[list[str]] = []


class SchemeResponse(BaseModel):
    id: UUID
    name: str
    ministry: str
    category: str
    description: str
    benefit: str
    eligibility_criteria: Optional[dict] = None
    states: Optional[list[str]] = None
    income_max: Optional[int] = None
    gender_filter: Optional[str] = None
    age_min: Optional[int] = None
    age_max: Optional[int] = None
    official_url: Optional[str] = None
    deadline: Optional[datetime] = None
    is_active: bool = True

    class Config:
        from_attributes = True


class SchemeMatchResponse(BaseModel):
    id: UUID
    citizen_id: UUID
    scheme_id: UUID
    match_score: float
    match_reason: Optional[str] = None
    saved: bool = False
    applied: bool = False
    status: str = "discovered"
    matched_at: datetime
    scheme: Optional[SchemeResponse] = None

    class Config:
        from_attributes = True


class SchemeStatusUpdate(BaseModel):
    status: Optional[str] = None
    applied: Optional[bool] = None
