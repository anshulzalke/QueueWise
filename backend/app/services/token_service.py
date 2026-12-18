import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    WAITING_POOL_STATUSES,
    Business,
    Counter,
    QueueEvent,
    QueueToken,
    Service,
    TokenStatus,
    User,
)
from app.services.eta_engine import get_latest_prediction_for_token
from app.services.state_machine import apply_status_transition


async def generate_daily_token_number(
    db: AsyncSession,
    business_id: int,
    service: Service,
    service_date: date,
) -> str:
    """
    Generate a unique daily sequential token number (e.g. G-001) inside a transaction.
    Locks the parent Service row FOR UPDATE to serialize concurrent generators per service.
    """
    await db.execute(
        select(Service.id)
        .where(Service.id == service.id, Service.business_id == business_id)
        .with_for_update()
    )

    res = await db.execute(
        select(QueueToken.token_number).where(
            QueueToken.business_id == business_id,
            QueueToken.service_id == service.id,
            QueueToken.service_date == service_date,
        )
    )
    existing_numbers = res.scalars().all()
    max_seq = 0
    prefix_dash = f"{service.code_prefix}-"
    for num in existing_numbers:
        if num.startswith(prefix_dash):
            suffix = num[len(prefix_dash) :]
            if suffix.isdigit():
                max_seq = max(max_seq, int(suffix))

    return f"{service.code_prefix}-{max_seq + 1:03d}"


async def create_queue_token(
    db: AsyncSession,
    business: Business,
    service: Service,
    customer_name: str,
    customer_phone: str | None = None,
    customer_meta: dict | None = None,
    is_walk_in: bool = False,
    initial_status: TokenStatus = TokenStatus.WAITING,
    priority_level: int = 0,
    actor_user_id: int | None = None,
    rejoin_count: int = 0,
    origin_token_id: int | None = None,
    note: str | None = None,
) -> QueueToken:
    today = date.today()
    token_number = await generate_daily_token_number(db, business.id, service, today)
    cleaned_phone = customer_phone.strip() if customer_phone and customer_phone.strip() else None

    token = QueueToken(
        business_id=business.id,
        service_id=service.id,
        service_date=today,
        token_number=token_number,
        public_tracking_id=uuid.uuid4(),
        customer_name=customer_name.strip(),
        customer_phone=cleaned_phone,
        customer_meta=customer_meta or {},
        status=initial_status,
        priority_level=priority_level,
        rejoin_count=rejoin_count,
        origin_token_id=origin_token_id,
        is_walk_in=is_walk_in,
    )
    db.add(token)
    await db.flush()

    event = QueueEvent(
        token_id=token.id,
        actor_user_id=actor_user_id,
        from_status=None,
        to_status=initial_status,
        note=note or ("Walk-in token issued" if is_walk_in else "Customer joined online"),
    )
    db.add(event)
    await db.commit()
    await db.refresh(token)
    return token


async def rejoin_no_show_token(
    db: AsyncSession,
    public_tracking_id: uuid.UUID,
) -> tuple[QueueToken, Business, Service]:
    """
    Create a brand-new token strictly at the tail of the active queue for a NO_SHOW token,
    preserving the old token in history and enforcing max_rejoin_attempts.
    """
    res = await db.execute(
        select(QueueToken)
        .where(QueueToken.public_tracking_id == public_tracking_id)
        .with_for_update()
    )
    old_token = res.scalar_one_or_none()
    if old_token is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    if old_token.status != TokenStatus.NO_SHOW:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only NO_SHOW tokens can rejoin the queue",
        )

    biz_res = await db.execute(select(Business).where(Business.id == old_token.business_id))
    business = biz_res.scalar_one()

    if not business.is_open:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Queue registrations are currently closed",
        )

    if old_token.rejoin_count >= business.max_rejoin_attempts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Maximum rejoin attempts ({business.max_rejoin_attempts}) reached",
        )

    already_rejoined = await db.execute(
        select(QueueToken.id).where(QueueToken.origin_token_id == old_token.id)
    )
    if already_rejoined.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This no-show token has already been rejoined",
        )

    svc_res = await db.execute(
        select(Service).where(
            Service.id == old_token.service_id,
            Service.is_active.is_(True),
        )
    )
    service = svc_res.scalar_one_or_none()
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Service is no longer active",
        )

    new_token = await create_queue_token(
        db=db,
        business=business,
        service=service,
        customer_name=old_token.customer_name,
        customer_phone=old_token.customer_phone,
        customer_meta=old_token.customer_meta,
        is_walk_in=False,
        initial_status=TokenStatus.WAITING,
        priority_level=0,
        rejoin_count=old_token.rejoin_count + 1,
        origin_token_id=old_token.id,
        note=f"Rejoined at tail of queue from {old_token.token_number}",
    )
    return new_token, business, service


async def call_next_token(
    db: AsyncSession,
    business: Business,
    counter_id: int,
    actor_user: User,
) -> QueueToken:
    """
    Concurrency-safe Call Next using PostgreSQL SELECT ... FOR UPDATE SKIP LOCKED.
    Ensures two staff members cannot claim the same token simultaneously.
    """
    counter_res = await db.execute(
        select(Counter).where(
            Counter.id == counter_id,
            Counter.business_id == business.id,
        )
    )
    counter = counter_res.scalar_one_or_none()
    if counter is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Counter not found")
    if not counter.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot call next token for a paused/inactive counter",
        )

    active_serving = await db.execute(
        select(QueueToken.id).where(
            QueueToken.business_id == business.id,
            QueueToken.counter_id == counter.id,
            QueueToken.status == TokenStatus.SERVING,
        )
    )
    if active_serving.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{counter.name} is currently serving a token. Complete it before calling next.",
        )

    readiness_rank = case(
        (QueueToken.status == TokenStatus.ARRIVED, 0),
        (QueueToken.status == TokenStatus.ON_THE_WAY, 1),
        else_=2,
    )

    stmt = (
        select(QueueToken)
        .where(
            QueueToken.business_id == business.id,
            QueueToken.status.in_(list(WAITING_POOL_STATUSES)),
        )
        .order_by(
            readiness_rank.asc(),
            QueueToken.priority_level.desc(),
            QueueToken.created_at.asc(),
        )
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if counter.service_id is not None:
        stmt = stmt.where(QueueToken.service_id == counter.service_id)

    result = await db.execute(stmt)
    token = result.scalar_one_or_none()
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No waiting tokens eligible for this counter",
        )

    token.counter_id = counter.id
    event = apply_status_transition(
        token=token,
        to_status=TokenStatus.CALLED,
        actor_user_id=actor_user.id,
        note=f"Called at {counter.name}",
    )
    db.add(event)
    await db.commit()
    await db.refresh(token)
    return token


async def transition_token(
    db: AsyncSession,
    token_id: int,
    business: Business,
    to_status: TokenStatus,
    actor_user_id: int | None = None,
    counter_id: int | None = None,
    note: str | None = None,
    expected_version: int | None = None,
) -> QueueToken:
    result = await db.execute(
        select(QueueToken)
        .where(
            QueueToken.id == token_id,
            QueueToken.business_id == business.id,
        )
        .with_for_update()
    )
    token = result.scalar_one_or_none()
    if token is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    if counter_id is not None:
        ctr_res = await db.execute(
            select(Counter.id).where(
                Counter.id == counter_id,
                Counter.business_id == business.id,
            )
        )
        if ctr_res.scalar_one_or_none() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Counter not found")
        token.counter_id = counter_id

    if to_status == TokenStatus.SERVING and token.counter_id is not None:
        serving_res = await db.execute(
            select(QueueToken.id).where(
                QueueToken.business_id == business.id,
                QueueToken.counter_id == token.counter_id,
                QueueToken.status == TokenStatus.SERVING,
                QueueToken.id != token.id,
            )
        )
        if serving_res.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This counter is already serving another token",
            )

    event = apply_status_transition(
        token=token,
        to_status=to_status,
        actor_user_id=actor_user_id,
        note=note,
        expected_version=expected_version,
    )

    if to_status == TokenStatus.GRACE_PERIOD:
        token.grace_expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=business.grace_period_minutes
        )

    db.add(event)
    await db.commit()
    await db.refresh(token)
    return token


async def compute_basic_wait_stats(
    db: AsyncSession,
    token: QueueToken,
    service: Service,
) -> tuple[int, int]:
    ahead_count, est_wait, _ = await get_latest_prediction_for_token(db, token, service)
    return ahead_count, est_wait
