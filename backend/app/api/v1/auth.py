import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_business, get_current_user, require_owner
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Business, User, UserRole
from app.schemas.auth import (
    AuthTokenResponse,
    BusinessSummaryOut,
    LoginRequest,
    RegisterBusinessRequest,
    StaffCreateRequest,
    StaffUpdateRequest,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Auth & Staff"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "business"


async def _ensure_unique_slug(db: AsyncSession, base_slug: str) -> str:
    candidate = base_slug
    suffix = 1
    while True:
        existing = await db.execute(select(Business.id).where(Business.slug == candidate))
        if existing.scalar_one_or_none() is None:
            return candidate
        suffix += 1
        candidate = f"{base_slug}-{suffix}"


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def register_business(
    payload: RegisterBusinessRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthTokenResponse:
    existing_user = await db.execute(select(User.id).where(User.email == payload.email.lower()))
    if existing_user.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    requested_slug = payload.business_slug or _slugify(payload.business_name)
    if payload.business_slug:
        slug_taken = await db.execute(select(Business.id).where(Business.slug == requested_slug))
        if slug_taken.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This business slug is already taken",
            )
        slug = requested_slug
    else:
        slug = await _ensure_unique_slug(db, requested_slug)

    business = Business(
        name=payload.business_name.strip(),
        slug=slug,
        working_hours_json={
            "mon": "09:00-18:00",
            "tue": "09:00-18:00",
            "wed": "09:00-18:00",
            "thu": "09:00-18:00",
            "fri": "09:00-18:00",
            "sat": "09:00-14:00",
            "sun": "Closed",
        },
    )
    db.add(business)
    await db.flush()

    owner = User(
        business_id=business.id,
        name=payload.owner_name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=UserRole.OWNER,
    )
    db.add(owner)
    await db.commit()
    await db.refresh(business)
    await db.refresh(owner)

    token = create_access_token(
        subject=str(owner.id),
        extra_claims={"business_id": business.id, "role": owner.role.value},
    )
    return AuthTokenResponse(
        access_token=token,
        user=UserOut.model_validate(owner),
        business=BusinessSummaryOut.model_validate(business),
    )


@router.post("/login", response_model=AuthTokenResponse)
async def login(
    payload: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthTokenResponse:
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated",
        )

    business_res = await db.execute(select(Business).where(Business.id == user.business_id))
    business = business_res.scalar_one()

    token = create_access_token(
        subject=str(user.id),
        extra_claims={"business_id": business.id, "role": user.role.value},
    )
    return AuthTokenResponse(
        access_token=token,
        user=UserOut.model_validate(user),
        business=BusinessSummaryOut.model_validate(business),
    )


@router.get("/me")
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
    business: Annotated[Business, Depends(get_current_business)],
) -> dict:
    return {
        "user": UserOut.model_validate(current_user),
        "business": BusinessSummaryOut.model_validate(business),
    }


@router.get("/staff", response_model=list[UserOut])
async def list_staff(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[User]:
    result = await db.execute(
        select(User)
        .where(User.business_id == current_user.business_id)
        .order_by(User.created_at.asc())
    )
    return list(result.scalars().all())


@router.post("/staff", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_staff(
    payload: StaffCreateRequest,
    owner: Annotated[User, Depends(require_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    existing = await db.execute(select(User.id).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    staff = User(
        business_id=owner.business_id,
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(staff)
    await db.commit()
    await db.refresh(staff)
    return staff


@router.patch("/staff/{staff_id}", response_model=UserOut)
async def update_staff(
    staff_id: int,
    payload: StaffUpdateRequest,
    owner: Annotated[User, Depends(require_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    result = await db.execute(
        select(User).where(User.id == staff_id, User.business_id == owner.business_id)
    )
    staff = result.scalar_one_or_none()
    if staff is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found")

    if staff.id == owner.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own owner account",
        )

    if payload.name is not None:
        staff.name = payload.name.strip()
    if payload.role is not None:
        staff.role = payload.role
    if payload.is_active is not None:
        staff.is_active = payload.is_active

    await db.commit()
    await db.refresh(staff)
    return staff
