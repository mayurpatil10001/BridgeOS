"""Chat routes — AI-powered civic assistant."""

from uuid import UUID, uuid4
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.chat import ChatSession
from app.models.citizen import Citizen
from app.schemas.chat import ChatRequest
from app.services import ai_service

router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post("/")
async def send_message(
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """Send a message to the AI civic assistant."""
    session = None
    session_history = []

    # Load existing session if provided
    if data.session_id:
        result = await db.execute(
            select(ChatSession).where(ChatSession.id == data.session_id)
        )
        session = result.scalar_one_or_none()
        if session:
            session_history = session.messages or []

    # Build citizen profile context if citizen_id provided
    citizen_profile = None
    if data.citizen_id:
        result = await db.execute(
            select(Citizen).where(Citizen.id == data.citizen_id)
        )
        citizen = result.scalar_one_or_none()
        if citizen:
            citizen_profile = {
                "name": citizen.name,
                "state": citizen.state,
                "district": citizen.district,
                "age": citizen.age,
                "gender": citizen.gender,
                "income_range": citizen.income_range,
                "bpl_status": citizen.bpl_status,
                "occupation": citizen.occupation,
                "special_categories": citizen.special_categories or [],
            }

    # Call AI service
    ai_result = await ai_service.chat(
        message=data.message,
        language=data.language,
        session_history=session_history,
        citizen_profile=citizen_profile,
    )

    # Save or update session
    if session:
        session.messages = ai_result["updated_history"]
    else:
        session = ChatSession(
            citizen_id=data.citizen_id,
            messages=ai_result["updated_history"],
            language=data.language,
        )
        db.add(session)

    await db.commit()
    await db.refresh(session)

    return {
        "success": True,
        "data": {
            "reply": ai_result["reply_text"],
            "schemes": ai_result["schemes"],
            "session_id": str(session.id),
        },
    }


@router.get("/{session_id}")
async def get_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get full chat session history."""
    result = await db.execute(
        select(ChatSession).where(ChatSession.id == session_id)
    )
    session = result.scalar_one_or_none()

    if not session:
        return {"success": False, "error": "Session not found"}

    return {
        "success": True,
        "data": {
            "session_id": str(session.id),
            "messages": session.messages or [],
            "language": session.language,
            "citizen_id": str(session.citizen_id) if session.citizen_id else None,
            "created_at": session.created_at.isoformat() if session.created_at else None,
        },
    }
