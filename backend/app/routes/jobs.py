"""Jobs routes — Employment listings."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.civic import JobListing

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


@router.get("/")
async def list_jobs(
    district: Optional[str] = None,
    state: Optional[str] = None,
    skill: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List job listings with optional filters."""
    query = select(JobListing).where(JobListing.is_active == True)

    if state:
        query = query.where(JobListing.state == state)
    if district:
        query = query.where(JobListing.district == district)

    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    jobs = result.scalars().all()

    # Skill filter in Python (ARRAY field)
    if skill:
        jobs = [
            j for j in jobs
            if j.skill_tags and skill.lower() in [s.lower() for s in j.skill_tags]
        ]

    jobs_data = []
    for j in jobs:
        jobs_data.append({
            "id": str(j.id),
            "title": j.title,
            "organization": j.organization,
            "district": j.district,
            "state": j.state,
            "skill_tags": j.skill_tags or [],
            "salary_range": j.salary_range,
            "deadline": j.deadline.isoformat() if j.deadline else None,
            "source_url": j.source_url,
            "is_active": j.is_active,
        })

    return {
        "success": True,
        "data": {"jobs": jobs_data, "count": len(jobs_data), "page": page},
    }
