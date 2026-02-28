"""Citizen routes — Profile, matched schemes, saved schemes."""

from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.citizen import Citizen
from app.models.scheme import SchemeMatch, Scheme
from app.schemas.citizen import CitizenUpdate, CitizenResponse
from app.schemas.scheme import SchemeStatusUpdate
from app.middleware.auth import get_current_citizen
from app.services.matching_service import match_schemes
from app.dependencies import get_redis

router = APIRouter(prefix="/api/citizen", tags=["Citizen"])


@router.get("/profile")
async def get_profile(citizen: Citizen = Depends(get_current_citizen)):
    """Get current citizen's profile."""
    return {
        "success": True,
        "data": CitizenResponse.model_validate(citizen).model_dump(),
    }


@router.put("/profile")
async def update_profile(
    data: CitizenUpdate,
    citizen: Citizen = Depends(get_current_citizen),
    db: AsyncSession = Depends(get_db),
):
    """Update citizen profile."""
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(citizen, key, value)

    await db.commit()
    await db.refresh(citizen)

    # Clear cached matches since profile changed
    redis_client = await get_redis()
    if redis_client:
        try:
            await redis_client.delete(f"matches:{citizen.id}")
        except Exception:
            pass

    return {
        "success": True,
        "data": CitizenResponse.model_validate(citizen).model_dump(),
    }


@router.get("/matched-schemes")
async def get_matched_schemes(
    citizen: Citizen = Depends(get_current_citizen),
    db: AsyncSession = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Get AI-matched schemes for the citizen. Results are cached for 1 hour."""
    matched = await match_schemes(citizen, db, redis_client)
    return {
        "success": True,
        "data": {"matches": matched, "count": len(matched)},
    }


@router.get("/saved-schemes")
async def get_saved_schemes(
    citizen: Citizen = Depends(get_current_citizen),
    db: AsyncSession = Depends(get_db),
):
    """Get citizen's saved schemes."""
    result = await db.execute(
        select(SchemeMatch)
        .where(
            and_(
                SchemeMatch.citizen_id == citizen.id,
                SchemeMatch.saved == True,
            )
        )
        .order_by(SchemeMatch.match_score.desc())
    )
    matches = result.scalars().all()

    schemes_data = []
    for m in matches:
        scheme_result = await db.execute(
            select(Scheme).where(Scheme.id == m.scheme_id)
        )
        scheme = scheme_result.scalar_one_or_none()
        if scheme:
            schemes_data.append({
                "match_id": str(m.id),
                "match_score": m.match_score,
                "match_reason": m.match_reason,
                "applied": m.applied,
                "status": m.status,
                "scheme": {
                    "id": str(scheme.id),
                    "name": scheme.name,
                    "ministry": scheme.ministry,
                    "category": scheme.category,
                    "description": scheme.description,
                    "benefit": scheme.benefit,
                    "official_url": scheme.official_url,
                },
            })

    return {"success": True, "data": {"schemes": schemes_data, "count": len(schemes_data)}}


@router.post("/save-scheme/{scheme_id}")
async def toggle_save_scheme(
    scheme_id: UUID,
    citizen: Citizen = Depends(get_current_citizen),
    db: AsyncSession = Depends(get_db),
):
    """Toggle save status for a scheme match."""
    result = await db.execute(
        select(SchemeMatch).where(
            and_(
                SchemeMatch.citizen_id == citizen.id,
                SchemeMatch.scheme_id == scheme_id,
            )
        )
    )
    match = result.scalar_one_or_none()

    if not match:
        # Create a new match if it doesn't exist
        match = SchemeMatch(
            citizen_id=citizen.id,
            scheme_id=scheme_id,
            match_score=0.5,
            saved=True,
        )
        db.add(match)
    else:
        match.saved = not match.saved

    await db.commit()

    return {
        "success": True,
        "data": {"saved": match.saved, "scheme_id": str(scheme_id)},
    }


@router.put("/scheme-status/{scheme_id}")
async def update_scheme_status(
    scheme_id: UUID,
    data: SchemeStatusUpdate,
    citizen: Citizen = Depends(get_current_citizen),
    db: AsyncSession = Depends(get_db),
):
    """Update the application status for a scheme match."""
    result = await db.execute(
        select(SchemeMatch).where(
            and_(
                SchemeMatch.citizen_id == citizen.id,
                SchemeMatch.scheme_id == scheme_id,
            )
        )
    )
    match = result.scalar_one_or_none()

    if not match:
        return {"success": False, "error": "Scheme match not found"}

    if data.status is not None:
        match.status = data.status
    if data.applied is not None:
        match.applied = data.applied

    await db.commit()

    return {
        "success": True,
        "data": {
            "scheme_id": str(scheme_id),
            "status": match.status,
            "applied": match.applied,
        },
    }
