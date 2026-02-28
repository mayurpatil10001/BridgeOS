"""Matching Service — Rule-based pre-filtering + AI-powered scheme matching."""

import json
from typing import Optional
from uuid import UUID

from sqlalchemy import select, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as aioredis

from app.models.citizen import Citizen
from app.models.scheme import Scheme, SchemeMatch
from app.services import ai_service


def _parse_income(income_range: str) -> int:
    """Parse income range string to max numeric value.
    
    Handles formats like:
    - "0-50000" → 50000
    - "50000-100000" → 100000
    - "below 50000" → 50000
    - "100000" → 100000
    """
    if not income_range:
        return 0
    cleaned = income_range.replace(",", "").replace("₹", "").strip()
    if "-" in cleaned:
        parts = cleaned.split("-")
        try:
            return int(parts[-1].strip())
        except ValueError:
            return 0
    try:
        numbers = [int(s) for s in cleaned.split() if s.isdigit()]
        return max(numbers) if numbers else int(cleaned)
    except ValueError:
        return 0


async def match_schemes(
    citizen: Citizen,
    db: AsyncSession,
    redis_client: Optional[aioredis.Redis] = None,
) -> list[dict]:
    """Match schemes to a citizen using rule-based filtering + AI ranking.
    
    Steps:
    1. Check Redis cache
    2. Rule-based pre-filter (reduces AI token costs)
    3. AI ranking (if API key available)
    4. Save matches to DB
    5. Cache result
    """

    # Step 1 — Check Redis cache
    cache_key = f"matches:{citizen.id}"
    if redis_client:
        try:
            cached = await redis_client.get(cache_key)
            if cached:
                return json.loads(cached)
        except Exception:
            pass  # Cache miss, continue

    # Step 2 — Rule-based pre-filter
    query = select(Scheme).where(Scheme.is_active == True)

    # Income filter
    citizen_income = _parse_income(citizen.income_range)
    if citizen_income > 0:
        query = query.where(
            or_(
                Scheme.income_max.is_(None),
                Scheme.income_max >= citizen_income,
            )
        )

    # Gender filter
    query = query.where(
        or_(
            Scheme.gender_filter.is_(None),
            Scheme.gender_filter == citizen.gender,
        )
    )

    # Age filters
    if citizen.age:
        query = query.where(
            or_(Scheme.age_min.is_(None), Scheme.age_min <= citizen.age)
        )
        query = query.where(
            or_(Scheme.age_max.is_(None), Scheme.age_max >= citizen.age)
        )

    query = query.limit(50)
    result = await db.execute(query)
    filtered_schemes = result.scalars().all()

    # Further filter by state (ARRAY comparison is tricky in SQL, do in Python)
    state_filtered = []
    for scheme in filtered_schemes:
        scheme_states = scheme.states or []
        if not scheme_states or "all" in scheme_states or citizen.state in scheme_states:
            state_filtered.append(scheme)

    if not state_filtered:
        return []

    # Convert to dicts for AI service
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

    schemes_data = []
    scheme_map = {}
    for s in state_filtered:
        sid = str(s.id)
        scheme_map[sid] = s
        schemes_data.append({
            "id": sid,
            "name": s.name,
            "ministry": s.ministry,
            "category": s.category,
            "description": s.description,
            "benefit": s.benefit,
            "eligibility_criteria": s.eligibility_criteria,
            "states": s.states,
            "income_max": s.income_max,
            "gender_filter": s.gender_filter,
            "age_min": s.age_min,
            "age_max": s.age_max,
            "official_url": s.official_url,
        })

    # Step 3 — AI ranking
    ai_results = await ai_service.match_schemes_ai(citizen_profile, schemes_data)

    # Step 4 — Save matches to DB
    response_data = []
    for match in ai_results:
        scheme_id_str = match.get("scheme_id", "")
        scheme_obj = scheme_map.get(scheme_id_str)
        if not scheme_obj:
            continue

        # Upsert SchemeMatch
        existing = await db.execute(
            select(SchemeMatch).where(
                and_(
                    SchemeMatch.citizen_id == citizen.id,
                    SchemeMatch.scheme_id == scheme_obj.id,
                )
            )
        )
        existing_match = existing.scalar_one_or_none()

        if existing_match:
            existing_match.match_score = match.get("match_score", 0.5)
            existing_match.match_reason = match.get("reason", "")
        else:
            new_match = SchemeMatch(
                citizen_id=citizen.id,
                scheme_id=scheme_obj.id,
                match_score=match.get("match_score", 0.5),
                match_reason=match.get("reason", ""),
            )
            db.add(new_match)

        response_data.append({
            "scheme_id": str(scheme_obj.id),
            "match_score": match.get("match_score", 0.5),
            "match_reason": match.get("reason", ""),
            "scheme": {
                "id": str(scheme_obj.id),
                "name": scheme_obj.name,
                "ministry": scheme_obj.ministry,
                "category": scheme_obj.category,
                "description": scheme_obj.description,
                "benefit": scheme_obj.benefit,
                "official_url": scheme_obj.official_url,
                "eligibility_criteria": scheme_obj.eligibility_criteria,
            },
        })

    await db.commit()

    # Step 5 — Cache result (1 hour TTL)
    if redis_client and response_data:
        try:
            await redis_client.setex(
                cache_key, 3600, json.dumps(response_data, default=str)
            )
        except Exception:
            pass

    return response_data


async def match_schemes_anonymous(
    profile: dict,
    db: AsyncSession,
) -> list[dict]:
    """Match schemes for an unauthenticated user (onboarding preview).
    
    Simplified version without caching or DB persistence.
    """
    query = select(Scheme).where(Scheme.is_active == True)
    
    citizen_income = _parse_income(profile.get("income_range", ""))
    if citizen_income > 0:
        query = query.where(
            or_(Scheme.income_max.is_(None), Scheme.income_max >= citizen_income)
        )

    query = query.where(
        or_(
            Scheme.gender_filter.is_(None),
            Scheme.gender_filter == profile.get("gender"),
        )
    )

    age = profile.get("age", 0)
    if age:
        query = query.where(
            or_(Scheme.age_min.is_(None), Scheme.age_min <= age)
        )
        query = query.where(
            or_(Scheme.age_max.is_(None), Scheme.age_max >= age)
        )

    query = query.limit(50)
    result = await db.execute(query)
    filtered_schemes = result.scalars().all()

    state = profile.get("state", "")
    state_filtered = []
    for scheme in filtered_schemes:
        scheme_states = scheme.states or []
        if not scheme_states or "all" in scheme_states or state in scheme_states:
            state_filtered.append(scheme)

    if not state_filtered:
        return []

    schemes_data = []
    scheme_map = {}
    for s in state_filtered:
        sid = str(s.id)
        scheme_map[sid] = s
        schemes_data.append({
            "id": sid,
            "name": s.name,
            "ministry": s.ministry,
            "category": s.category,
            "description": s.description,
            "benefit": s.benefit,
            "eligibility_criteria": s.eligibility_criteria,
            "states": s.states,
            "income_max": s.income_max,
            "gender_filter": s.gender_filter,
            "age_min": s.age_min,
            "age_max": s.age_max,
            "official_url": s.official_url,
        })

    ai_results = await ai_service.match_schemes_ai(profile, schemes_data)

    response_data = []
    for match in ai_results:
        scheme_obj = scheme_map.get(match.get("scheme_id", ""))
        if not scheme_obj:
            continue
        response_data.append({
            "scheme_id": str(scheme_obj.id),
            "match_score": match.get("match_score", 0.5),
            "match_reason": match.get("reason", ""),
            "scheme": {
                "id": str(scheme_obj.id),
                "name": scheme_obj.name,
                "ministry": scheme_obj.ministry,
                "category": scheme_obj.category,
                "description": scheme_obj.description,
                "benefit": scheme_obj.benefit,
                "official_url": scheme_obj.official_url,
            },
        })

    return response_data
