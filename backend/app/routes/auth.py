"""Auth routes — Register, Login, NFC Login."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from passlib.context import CryptContext

from app.database import get_db
from app.models.citizen import Citizen
from app.schemas.citizen import CitizenRegister, CitizenLogin, NFCLogin, CitizenResponse
from app.middleware.auth import create_token
from app.services.matching_service import match_schemes
from app.dependencies import get_redis

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


@router.post("/register")
async def register(
    data: CitizenRegister,
    db: AsyncSession = Depends(get_db),
):
    """Register a new citizen."""
    # Check if phone already exists
    if data.phone:
        existing = await db.execute(
            select(Citizen).where(Citizen.phone == data.phone)
        )
        if existing.scalar_one_or_none():
            return {"success": False, "error": "Phone number already registered"}

    # Check if NFC card already exists
    if data.nfc_card_id:
        existing = await db.execute(
            select(Citizen).where(Citizen.nfc_card_id == data.nfc_card_id)
        )
        if existing.scalar_one_or_none():
            return {"success": False, "error": "NFC card already registered"}

    # Create citizen
    citizen = Citizen(
        name=data.name,
        phone=data.phone,
        state=data.state,
        district=data.district,
        age=data.age,
        gender=data.gender,
        income_range=data.income_range,
        bpl_status=data.bpl_status,
        occupation=data.occupation,
        special_categories=data.special_categories or [],
        language=data.language,
        nfc_card_id=data.nfc_card_id,
        password_hash=pwd_context.hash(data.password) if data.password else None,
    )

    db.add(citizen)
    await db.commit()
    await db.refresh(citizen)

    token = create_token(str(citizen.id))

    return {
        "success": True,
        "data": {
            "token": token,
            "citizen": CitizenResponse.model_validate(citizen).model_dump(),
        },
    }


@router.post("/login")
async def login(
    data: CitizenLogin,
    db: AsyncSession = Depends(get_db),
):
    """Login with phone and password."""
    result = await db.execute(
        select(Citizen).where(Citizen.phone == data.phone)
    )
    citizen = result.scalar_one_or_none()

    if not citizen:
        return {"success": False, "error": "Invalid phone or password"}

    if not citizen.password_hash or not pwd_context.verify(
        data.password, citizen.password_hash
    ):
        return {"success": False, "error": "Invalid phone or password"}

    token = create_token(str(citizen.id))

    return {
        "success": True,
        "data": {
            "token": token,
            "citizen": CitizenResponse.model_validate(citizen).model_dump(),
        },
    }


@router.post("/nfc-login")
async def nfc_login(
    data: NFCLogin,
    db: AsyncSession = Depends(get_db),
    redis_client=Depends(get_redis),
):
    """Login via NFC card tap (used by Raspberry Pi kiosk)."""
    result = await db.execute(
        select(Citizen).where(Citizen.nfc_card_id == data.nfc_card_id)
    )
    citizen = result.scalar_one_or_none()

    if not citizen:
        return {"success": False, "error": "NFC card not registered"}

    token = create_token(str(citizen.id))

    # Run scheme matching
    matched_schemes = await match_schemes(citizen, db, redis_client)

    return {
        "success": True,
        "data": {
            "token": token,
            "citizen": CitizenResponse.model_validate(citizen).model_dump(),
            "matched_schemes": matched_schemes,
        },
    }
