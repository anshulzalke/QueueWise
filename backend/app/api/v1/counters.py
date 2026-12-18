from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_business, get_current_user, require_owner
from app.models import Business, Counter, Service, User
from app.schemas.counter import CounterCreateRequest, CounterOut, CounterUpdateRequest
from app.services.eta_engine import recalculate_etas_for_business
from app.services.notification_service import dispatch_eta_stage_alerts
from app.services.presenter import broadcast_business_queue_change

router = APIRouter(prefix="/counters", tags=["Counters"])


async def _validate_counter_links(
    db: AsyncSession,
    business_id: int,
    service_id: int | None,
    assigned_staff_id: int | None,
) -> None:
    if service_id is not None:
        svc = await db.execute(
            select(Service.id).where(Service.id == service_id, Service.business_id == business_id)
        )
        if svc.scalar_one_or_none() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")

    if assigned_staff_id is not None:
        staff = await db.execute(
            select(User.id).where(User.id == assigned_staff_id, User.business_id == business_id)
        )
        if staff.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assigned staff user not found",
            )


async def _refresh_business_etas(db: AsyncSession, business: Business, reason: str) -> None:
    predictions = await recalculate_etas_for_business(db, business)
    await dispatch_eta_stage_alerts(db, business, predictions)
    await broadcast_business_queue_change(
        db,
        business,
        reason=reason,
        affected_tokens=[t for t, _ in predictions],
    )


@router.get("", response_model=list[CounterOut])
async def list_counters(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[Counter]:
    result = await db.execute(
        select(Counter)
        .where(Counter.business_id == current_user.business_id)
        .order_by(Counter.created_at.asc())
    )
    return list(result.scalars().all())


@router.post("", response_model=CounterOut, status_code=status.HTTP_201_CREATED)
async def create_counter(
    payload: CounterCreateRequest,
    owner: Annotated[User, Depends(require_owner)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Counter:
    await _validate_counter_links(
        db,
        owner.business_id,
        payload.service_id,
        payload.assigned_staff_id,
    )

    counter = Counter(
        business_id=owner.business_id,
        name=payload.name.strip(),
        service_id=payload.service_id,
        assigned_staff_id=payload.assigned_staff_id,
        is_active=payload.is_active,
    )
    db.add(counter)
    await db.commit()
    await db.refresh(counter)
    await _refresh_business_etas(db, business, "counter_created")
    return counter


@router.patch("/{counter_id}", response_model=CounterOut)
async def update_counter(
    counter_id: int,
    payload: CounterUpdateRequest,
    owner: Annotated[User, Depends(require_owner)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Counter:
    result = await db.execute(
        select(Counter).where(
            Counter.id == counter_id,
            Counter.business_id == owner.business_id,
        )
    )
    counter = result.scalar_one_or_none()
    if counter is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Counter not found")

    data = payload.model_dump(exclude_unset=True)
    await _validate_counter_links(
        db,
        owner.business_id,
        data.get("service_id"),
        data.get("assigned_staff_id"),
    )

    for field, value in data.items():
        if field == "name" and value is not None:
            setattr(counter, field, value.strip())
        else:
            setattr(counter, field, value)

    await db.commit()
    await db.refresh(counter)
    await _refresh_business_etas(db, business, "counter_updated")
    return counter


@router.post("/{counter_id}/toggle", response_model=CounterOut)
async def toggle_counter(
    counter_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Counter:
    result = await db.execute(
        select(Counter).where(
            Counter.id == counter_id,
            Counter.business_id == current_user.business_id,
        )
    )
    counter = result.scalar_one_or_none()
    if counter is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Counter not found")

    counter.is_active = not counter.is_active
    await db.commit()
    await db.refresh(counter)
    await _refresh_business_etas(db, business, "counter_toggled")
    return counter


@router.delete("/{counter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_counter(
    counter_id: int,
    owner: Annotated[User, Depends(require_owner)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    result = await db.execute(
        select(Counter).where(
            Counter.id == counter_id,
            Counter.business_id == owner.business_id,
        )
    )
    counter = result.scalar_one_or_none()
    if counter is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Counter not found")

    await db.delete(counter)
    await db.commit()
    await _refresh_business_etas(db, business, "counter_deleted")
