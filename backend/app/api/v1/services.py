from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_owner
from app.models import QueueToken, Service, User
from app.schemas.service import ServiceCreateRequest, ServiceOut, ServiceUpdateRequest

router = APIRouter(prefix="/services", tags=["Services"])


@router.get("", response_model=list[ServiceOut])
async def list_services(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[Service]:
    result = await db.execute(
        select(Service)
        .where(Service.business_id == current_user.business_id)
        .order_by(Service.created_at.asc())
    )
    return list(result.scalars().all())


@router.post("", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
async def create_service(
    payload: ServiceCreateRequest,
    owner: Annotated[User, Depends(require_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Service:
    dup = await db.execute(
        select(Service.id).where(
            Service.business_id == owner.business_id,
            Service.code_prefix == payload.code_prefix,
        )
    )
    if dup.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Service prefix '{payload.code_prefix}' is already in use",
        )

    service = Service(
        business_id=owner.business_id,
        name=payload.name.strip(),
        code_prefix=payload.code_prefix,
        avg_service_minutes=payload.avg_service_minutes,
        is_active=payload.is_active,
    )
    db.add(service)
    await db.commit()
    await db.refresh(service)
    return service


@router.patch("/{service_id}", response_model=ServiceOut)
async def update_service(
    service_id: int,
    payload: ServiceUpdateRequest,
    owner: Annotated[User, Depends(require_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Service:
    result = await db.execute(
        select(Service).where(
            Service.id == service_id,
            Service.business_id == owner.business_id,
        )
    )
    service = result.scalar_one_or_none()
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")

    if payload.code_prefix and payload.code_prefix != service.code_prefix:
        dup = await db.execute(
            select(Service.id).where(
                Service.business_id == owner.business_id,
                Service.code_prefix == payload.code_prefix,
                Service.id != service_id,
            )
        )
        if dup.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Service prefix '{payload.code_prefix}' is already in use",
            )

    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "name" and value is not None:
            setattr(service, field, value.strip())
        else:
            setattr(service, field, value)

    await db.commit()
    await db.refresh(service)
    return service


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(
    service_id: int,
    owner: Annotated[User, Depends(require_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    result = await db.execute(
        select(Service).where(
            Service.id == service_id,
            Service.business_id == owner.business_id,
        )
    )
    service = result.scalar_one_or_none()
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")

    token_count_res = await db.execute(
        select(func.count(QueueToken.id)).where(QueueToken.service_id == service_id)
    )
    if (token_count_res.scalar_one() or 0) > 0:
        service.is_active = False
        await db.commit()
        return

    await db.delete(service)
    await db.commit()
