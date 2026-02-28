"""Pydantic schemas for chat-related requests and responses."""

from pydantic import BaseModel
from typing import Optional
from uuid import UUID


class ChatRequest(BaseModel):
    message: str
    language: str = "en"
    session_id: Optional[UUID] = None
    citizen_id: Optional[UUID] = None


class ChatResponse(BaseModel):
    success: bool = True
    data: dict
