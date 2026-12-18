from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_business, get_current_user
from app.models import (
    ACTIVE_TOKEN_STATUSES,
    Business,
    Counter,
    NotificationEventType,
    QueueToken,
    Service,
    TokenStatus,
    User,
)
from app.schemas.token import (
    CallNextRequest,
    StaffTokenOut,
    StaffTransitionRequest,
    WalkInCreateRequest,
)
from app.services.eta_engine import get_latest_prediction_for_token, recalculate_etas_for_business
from app.services.notification_service import (
    dispatch_eta_stage_alerts,
    send_token_event_notification,
)
from app.services.presenter import broadcast_business_queue_change
from app.services.token_service import call_next_token, create_queue_token, transition_token

router = APIRouter(prefix="/queue", tags=["Staff Queue Console"])


async def _to_staff_token_out(
    db: AsyncSession,
    token: QueueToken,
    services_map: dict[int, Service],
    counters_map: dict[int, Counter],
) -> StaffTokenOut:
    svc = services_map.get(token.service_id)
    if svc is None:
        svc_res = await db.execute(select(Service).where(Service.id == token.service_id))
        svc = svc_res.scalar_one()

    ctr = counters_map.get(token.counter_id) if token.counter_id else None
    ahead_count, est_wait, _ = await get_latest_prediction_for_token(db, token, svc)

    return StaffTokenOut(
        id=token.id,
        business_id=token.business_id,
        service_id=token.service_id,
        service_name=svc.name,
        service_prefix=svc.code_prefix,
        counter_id=token.counter_id,
        counter_name=ctr.name if ctr else None,
        token_number=token.token_number,
        public_tracking_id=token.public_tracking_id,
        customer_name=token.customer_name,
        customer_phone=token.customer_phone,
        customer_meta=token.customer_meta or {},
        status=token.status,
        priority_level=token.priority_level,
        rejoin_count=token.rejoin_count,
        is_walk_in=token.is_walk_in,
        called_at=token.called_at,
        grace_expires_at=token.grace_expires_at,
        started_at=token.started_at,
        completed_at=token.completed_at,
        version=token.version,
        created_at=token.created_at,
        updated_at=token.updated_at,
        queue_ahead_count=ahead_count,
        estimated_wait_minutes=est_wait,
    )


async def _sync_after_mutation(
    db: AsyncSession,
    business: Business,
    reason: str,
    primary_token: QueueToken,
) -> None:
    predictions = await recalculate_etas_for_business(db, business)
    await dispatch_eta_stage_alerts(db, business, predictions)
    affected = [primary_token] + [t for t, _ in predictions if t.id != primary_token.id]
    await broadcast_business_queue_change(db, business, reason=reason, affected_tokens=affected)


@router.get("/tokens", response_model=list[StaffTokenOut])
async def list_queue_tokens(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    service_id: int | None = Query(default=None),
    active_only: bool = Query(default=False),
) -> list[StaffTokenOut]:
    status_order = case(
        (QueueToken.status == TokenStatus.SERVING, 0),
        (QueueToken.status == TokenStatus.CALLED, 1),
        (QueueToken.status == TokenStatus.GRACE_PERIOD, 2),
        (QueueToken.status == TokenStatus.ARRIVED, 3),
        (QueueToken.status == TokenStatus.ON_THE_WAY, 4),
        (QueueToken.status == TokenStatus.WAITING, 5),
        else_=6,
    )

    stmt = (
        select(QueueToken)
        .where(
            QueueToken.business_id == current_user.business_id,
            QueueToken.service_date == date.today(),
        )
        .order_by(status_order.asc(), QueueToken.priority_level.desc(), QueueToken.created_at.asc())
    )
    if service_id is not None:
        stmt = stmt.where(QueueToken.service_id == service_id)
    if active_only:
        stmt = stmt.where(QueueToken.status.in_(list(ACTIVE_TOKEN_STATUSES)))

    tokens_res = await db.execute(stmt)
    tokens = list(tokens_res.scalars().all())

    svcs_res = await db.execute(
        select(Service).where(Service.business_id == current_user.business_id)
    )
    services_map = {s.id: s for s in svcs_res.scalars().all()}

    ctrs_res = await db.execute(
        select(Counter).where(Counter.business_id == current_user.business_id)
    )
    counters_map = {c.id: c for c in ctrs_res.scalars().all()}

    return [await _to_staff_token_out(db, t, services_map, counters_map) for t in tokens]


@router.post("/walk-in", response_model=StaffTokenOut, status_code=status.HTTP_201_CREATED)
async def issue_walk_in_token(
    payload: WalkInCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StaffTokenOut:
    svc_res = await db.execute(
        select(Service).where(
            Service.id == payload.service_id,
            Service.business_id == business.id,
            Service.is_active.is_(True),
        )
    )
    service = svc_res.scalar_one_or_none()
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active service not found",
        )

    initial_status = TokenStatus.ARRIVED if payload.mark_arrived else TokenStatus.WAITING
    token = await create_queue_token(
        db=db,
        business=business,
        service=service,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        customer_meta=payload.customer_meta,
        is_walk_in=True,
        initial_status=initial_status,
        priority_level=payload.priority_level,
        actor_user_id=current_user.id,
        note=f"Walk-in issued by {current_user.name}",
    )

    await _sync_after_mutation(db, business, "walk_in_created", token)
    return await _to_staff_token_out(db, token, {service.id: service}, {})


@router.post("/call-next", response_model=StaffTokenOut)
async def staff_call_next(
    payload: CallNextRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StaffTokenOut:
    token = await call_next_token(
        db=db,
        business=business,
        counter_id=payload.counter_id,
        actor_user=current_user,
    )
    svc_res = await db.execute(select(Service).where(Service.id == token.service_id))
    ctr_res = await db.execute(select(Counter).where(Counter.id == token.counter_id))
    svc = svc_res.scalar_one()
    ctr = ctr_res.scalar_one_or_none()

    await send_token_event_notification(
        db=db,
        token=token,
        event_type=NotificationEventType.TOKEN_CALLED,
        title=f"Token {token.token_number} Called!",
        message=f"Please proceed to {ctr.name if ctr else 'the counter'} now.",
    )
    await _sync_after_mutation(db, business, "token_called", token)

    return await _to_staff_token_out(
        db,
        token,
        {svc.id: svc},
        {ctr.id: ctr} if ctr else {},
    )


@router.post("/tokens/{token_id}/transition", response_model=StaffTokenOut)
async def staff_transition_token(
    token_id: int,
    payload: StaffTransitionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> StaffTokenOut:
    token = await transition_token(
        db=db,
        token_id=token_id,
        business=business,
        to_status=payload.to_status,
        actor_user_id=current_user.id,
        counter_id=payload.counter_id,
        note=payload.note,
        expected_version=payload.expected_version,
    )

    if token.status == TokenStatus.GRACE_PERIOD:
        await send_token_event_notification(
            db=db,
            token=token,
            event_type=NotificationEventType.GRACE_STARTED,
            title=f"Grace Period Started ({business.grace_period_minutes} min)",
            message=(
                f"Token {token.token_number} was called. Check in within "
                f"{business.grace_period_minutes} minutes to avoid being marked No-Show."
            ),
        )

    await _sync_after_mutation(db, business, f"status_{token.status.value.lower()}", token)

    svc_res = await db.execute(select(Service).where(Service.id == token.service_id))
    svc = svc_res.scalar_one()
    ctr = None
    if token.counter_id:
        ctr_res = await db.execute(select(Counter).where(Counter.id == token.counter_id))
        ctr = ctr_res.scalar_one_or_none()
    return await _to_staff_token_out(
        db,
        token,
        {svc.id: svc},
        {ctr.id: ctr} if ctr else {},
    )
