"""Citizen model — represents a registered user/citizen."""

import uuid
from datetime import datetime
from sqlalchemy import String, Integer, Boolean, DateTime, ARRAY
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Citizen(Base):
    __tablename__ = "citizens"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(20), nullable=False)
    income_range: Mapped[str] = mapped_column(String(50), nullable=False)
    bpl_status: Mapped[bool] = mapped_column(Boolean, default=False)
    occupation: Mapped[str] = mapped_column(String(100), nullable=False)
    special_categories: Mapped[list[str] | None] = mapped_column(
        ARRAY(String), nullable=True, default=list
    )
    language: Mapped[str] = mapped_column(String(10), default="en")
    nfc_card_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True
    )
    phone: Mapped[str | None] = mapped_column(
        String(20), unique=True, nullable=True
    )
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )

    # Relationships
    scheme_matches = relationship("SchemeMatch", back_populates="citizen", lazy="selectin")
    chat_sessions = relationship("ChatSession", back_populates="citizen", lazy="selectin")
    hardware_events = relationship("HardwareEvent", back_populates="citizen", lazy="selectin")
