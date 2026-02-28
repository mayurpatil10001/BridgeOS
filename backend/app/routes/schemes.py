"""Schemes routes — Browse, search, match."""

from uuid import UUID
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.scheme import Scheme
from app.schemas.scheme import SchemeMatchRequest, SchemeResponse
from app.services.matching_service import match_schemes_anonymous

router = APIRouter(prefix="/api/schemes", tags=["Schemes"])


@router.get("/")
async def list_schemes(
    category: Optional[str] = None,
    state: Optional[str] = None,
    income: Optional[int] = None,
    gender: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List all active schemes with optional filters."""
    query = select(Scheme).where(Scheme.is_active == True)

    if category:
        query = query.where(Scheme.category == category)
    if gender:
        query = query.where(
            or_(Scheme.gender_filter.is_(None), Scheme.gender_filter == gender)
        )
    if income:
        query = query.where(
            or_(Scheme.income_max.is_(None), Scheme.income_max >= income)
        )

    # Pagination
    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    schemes = result.scalars().all()

    # State filter in Python (ARRAY comparison)
    if state:
        schemes = [
            s for s in schemes
            if not s.states or "all" in s.states or state in s.states
        ]

    schemes_data = [
        SchemeResponse.model_validate(s).model_dump() for s in schemes
    ]

    return {
        "success": True,
        "data": {"schemes": schemes_data, "count": len(schemes_data), "page": page},
    }


@router.get("/search")
async def search_schemes(
    q: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
):
    """Search schemes by keyword in name or description."""
    search_term = f"%{q}%"
    result = await db.execute(
        select(Scheme)
        .where(Scheme.is_active == True)
        .where(
            or_(
                Scheme.name.ilike(search_term),
                Scheme.description.ilike(search_term),
                Scheme.category.ilike(search_term),
                Scheme.ministry.ilike(search_term),
                Scheme.benefit.ilike(search_term),
            )
        )
        .limit(20)
    )
    schemes = result.scalars().all()

    schemes_data = [
        SchemeResponse.model_validate(s).model_dump() for s in schemes
    ]

    return {
        "success": True,
        "data": {"schemes": schemes_data, "count": len(schemes_data), "query": q},
    }


@router.get("/{scheme_id}")
async def get_scheme(
    scheme_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get a single scheme by ID."""
    result = await db.execute(select(Scheme).where(Scheme.id == scheme_id))
    scheme = result.scalar_one_or_none()

    if not scheme:
        return {"success": False, "error": "Scheme not found"}

    return {
        "success": True,
        "data": SchemeResponse.model_validate(scheme).model_dump(),
    }


@router.post("/match")
async def match_schemes_public(
    data: SchemeMatchRequest,
    db: AsyncSession = Depends(get_db),
):
    """Match schemes without authentication (onboarding preview)."""
    profile = data.model_dump()
    matched = await match_schemes_anonymous(profile, db)
    return {
        "success": True,
        "data": {"matches": matched, "count": len(matched)},
    }
