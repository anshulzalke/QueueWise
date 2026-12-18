import uuid
from datetime import date, datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import (
    WAITING_POOL_STATUSES,
    Business,
    Counter,
    QueueToken,
    Service,
    TokenStatus,
)
from app.schemas.business import FormConfig
from app.schemas.display import (
    DisplayCompletedItem,
    DisplayNowServingItem,
    DisplayUpNextItem,
    PublicDisplayOut,
)
from app.schemas.token import (
    CustomerActionRequest,
    PublicBusinessInfoOut,
    PublicJoinRequest,
    PublicServiceSummaryOut,
    PublicTokenOut,
)
from app.services.eta_engine import (
    DEFAULT_PREDICTOR,
    get_rolling_service_duration,
    recalculate_etas_for_business,
)
from app.services.notification_service import dispatch_eta_stage_alerts
from app.services.presenter import broadcast_business_queue_change, build_public_token_out
from app.services.state_machine import apply_status_transition
from app.services.token_service import create_queue_token, rejoin_no_show_token

router = APIRouter(prefix="/public", tags=["Public Customer Queue"])


@router.get("/businesses/{slug}", response_model=PublicBusinessInfoOut)
async def get_public_business_info(
    slug: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicBusinessInfoOut:
    biz_res = await db.execute(select(Business).where(Business.slug == slug))
    business = biz_res.scalar_one_or_none()
    if business is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business not found")

    svc_res = await db.execute(
        select(Service)
        .where(Service.business_id == business.id, Service.is_active.is_(True))
        .order_by(Service.created_at.asc())
    )
    services = list(svc_res.scalars().all())

    summaries: list[PublicServiceSummaryOut] = []
    for svc in services:
        waiting_res = await db.execute(
            select(func.count(QueueToken.id)).where(
                QueueToken.business_id == business.id,
                QueueToken.service_id == svc.id,
                QueueToken.status.in_(list(WAITING_POOL_STATUSES)),
            )
        )
        waiting_count = int(waiting_res.scalar_one() or 0)

        serving_res = await db.execute(
            select(func.count(QueueToken.id)).where(
                QueueToken.business_id == business.id,
                QueueToken.service_id == svc.id,
                QueueToken.status.in_([TokenStatus.SERVING, TokenStatus.CALLED]),
            )
        )
        serving_count = int(serving_res.scalar_one() or 0)

        counters_res = await db.execute(
            select(func.count(Counter.id)).where(
                Counter.business_id == business.id,
                Counter.is_active.is_(True),
                or_(Counter.service_id == svc.id, Counter.service_id.is_(None)),
            )
        )
        active_counters = int(counters_res.scalar_one() or 0)
        rolling_avg = await get_rolling_service_duration(db, business.id, svc)
        est_wait = DEFAULT_PREDICTOR.predict_wait_minutes(
            queue_ahead_count=waiting_count,
            serving_count=serving_count,
            active_counters=active_counters,
            avg_service_minutes=rolling_avg,
        )

        summaries.append(
            PublicServiceSummaryOut(
                id=svc.id,
                name=svc.name,
                code_prefix=svc.code_prefix,
                avg_service_minutes=svc.avg_service_minutes,
                waiting_count=waiting_count,
                estimated_wait_minutes=est_wait,
            )
        )

    return PublicBusinessInfoOut(
        name=business.name,
        slug=business.slug,
        is_open=business.is_open,
        is_paused=business.is_paused,
        grace_period_minutes=business.grace_period_minutes,
        max_rejoin_attempts=business.max_rejoin_attempts,
        working_hours_json=business.working_hours_json,
        form_config=FormConfig.model_validate(business.form_config or {}),
        services=summaries,
    )


def _validate_join_fields(
    form_config_raw: dict,
    customer_phone: str | None,
    customer_meta: dict,
) -> tuple[str | None, dict]:
    cfg = FormConfig.model_validate(form_config_raw or {})
    phone_val = customer_phone.strip() if customer_phone else ""

    if cfg.show_phone:
        if cfg.require_phone and not phone_val:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Phone number is required",
            )
        if phone_val and len(phone_val) < 7:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Phone number must be at least 7 characters",
            )
        cleaned_phone: str | None = phone_val or None
    else:
        cleaned_phone = None

    sanitized_meta: dict[str, str] = {}
    for field_cfg in cfg.extra_fields:
        raw_val = customer_meta.get(field_cfg.key)
        str_val = str(raw_val).strip() if raw_val is not None else ""

        if field_cfg.required and not str_val:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field_cfg.label} is required",
            )
        if str_val:
            if field_cfg.type == "number":
                try:
                    float(str_val)
                except ValueError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"{field_cfg.label} must be a valid number",
                    ) from exc
            sanitized_meta[field_cfg.key] = str_val

    return cleaned_phone, sanitized_meta


@router.post(
    "/businesses/{slug}/join",
    response_model=PublicTokenOut,
    status_code=status.HTTP_201_CREATED,
)
async def join_queue(
    slug: str,
    payload: PublicJoinRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicTokenOut:
    biz_res = await db.execute(select(Business).where(Business.slug == slug))
    business = biz_res.scalar_one_or_none()
    if business is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business not found")

    if not business.is_open:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Queue registrations are currently closed",
        )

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
            detail="Selected service is unavailable",
        )

    cleaned_phone, sanitized_meta = _validate_join_fields(
        business.form_config,
        payload.customer_phone,
        payload.customer_meta,
    )

    token = await create_queue_token(
        db=db,
        business=business,
        service=service,
        customer_name=payload.customer_name,
        customer_phone=cleaned_phone,
        customer_meta=sanitized_meta,
        is_walk_in=False,
        initial_status=TokenStatus.WAITING,
    )
    predictions = await recalculate_etas_for_business(db, business)
    await dispatch_eta_stage_alerts(db, business, predictions)
    await broadcast_business_queue_change(
        db,
        business,
        reason="token_joined",
        affected_tokens=[t for t, _ in predictions],
    )
    return await build_public_token_out(db, token, business, service)


@router.get("/track/{public_tracking_id}", response_model=PublicTokenOut)
async def track_token(
    public_tracking_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicTokenOut:
    token_res = await db.execute(
        select(QueueToken).where(QueueToken.public_tracking_id == public_tracking_id)
    )
    token = token_res.scalar_one_or_none()
    if token is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    biz_res = await db.execute(select(Business).where(Business.id == token.business_id))
    svc_res = await db.execute(select(Service).where(Service.id == token.service_id))
    return await build_public_token_out(db, token, biz_res.scalar_one(), svc_res.scalar_one())


@router.post("/track/{public_tracking_id}/action", response_model=PublicTokenOut)
async def customer_token_action(
    public_tracking_id: uuid.UUID,
    payload: CustomerActionRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicTokenOut:
    action_map = {
        "on_the_way": (TokenStatus.ON_THE_WAY, "Customer confirmed they are on the way"),
        "arrived": (TokenStatus.ARRIVED, "Customer confirmed arrival at premises"),
        "cancel": (TokenStatus.CANCELLED, "Customer cancelled their token"),
    }
    target_status, note = action_map[payload.action]

    token_res = await db.execute(
        select(QueueToken)
        .where(QueueToken.public_tracking_id == public_tracking_id)
        .with_for_update()
    )
    token = token_res.scalar_one_or_none()
    if token is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")

    event = apply_status_transition(
        token=token,
        to_status=target_status,
        actor_user_id=None,
        note=note,
        expected_version=payload.expected_version,
    )
    db.add(event)
    await db.commit()
    await db.refresh(token)

    biz_res = await db.execute(select(Business).where(Business.id == token.business_id))
    svc_res = await db.execute(select(Service).where(Service.id == token.service_id))
    business = biz_res.scalar_one()
    service = svc_res.scalar_one()

    predictions = await recalculate_etas_for_business(db, business)
    await dispatch_eta_stage_alerts(db, business, predictions)
    await broadcast_business_queue_change(
        db,
        business,
        reason=f"customer_{payload.action}",
        affected_tokens=[token] + [t for t, _ in predictions if t.id != token.id],
    )
    return await build_public_token_out(db, token, business, service)


@router.post(
    "/track/{public_tracking_id}/rejoin",
    response_model=PublicTokenOut,
    status_code=status.HTTP_201_CREATED,
)
async def rejoin_queue_after_noshow(
    public_tracking_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicTokenOut:
    new_token, business, service = await rejoin_no_show_token(db, public_tracking_id)

    predictions = await recalculate_etas_for_business(db, business)
    await dispatch_eta_stage_alerts(db, business, predictions)
    await broadcast_business_queue_change(
        db,
        business,
        reason="token_rejoined",
        affected_tokens=[t for t, _ in predictions],
    )
    return await build_public_token_out(db, new_token, business, service)


@router.get("/businesses/{slug}/display", response_model=PublicDisplayOut)
async def get_public_display_screen(
    slug: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicDisplayOut:
    """Read-only waiting-room display payload: exposes token numbers and counters only (no PII)."""
    biz_res = await db.execute(select(Business).where(Business.slug == slug))
    business = biz_res.scalar_one_or_none()
    if business is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business not found")

    svcs_res = await db.execute(select(Service).where(Service.business_id == business.id))
    services_map = {s.id: s for s in svcs_res.scalars().all()}

    ctrs_res = await db.execute(select(Counter).where(Counter.business_id == business.id))
    counters_map = {c.id: c for c in ctrs_res.scalars().all()}

    today = date.today()

    serving_res = await db.execute(
        select(QueueToken)
        .where(
            QueueToken.business_id == business.id,
            QueueToken.service_date == today,
            QueueToken.status.in_(
                [TokenStatus.SERVING, TokenStatus.CALLED, TokenStatus.GRACE_PERIOD]
            ),
        )
        .order_by(QueueToken.updated_at.desc())
    )
    now_serving = [
        DisplayNowServingItem(
            token_number=t.token_number,
            service_name=services_map[t.service_id].name if t.service_id in services_map else "",
            counter_name=counters_map[t.counter_id].name
            if t.counter_id and t.counter_id in counters_map
            else None,
            status=t.status,
        )
        for t in serving_res.scalars().all()
    ]

    readiness_rank = case(
        (QueueToken.status == TokenStatus.ARRIVED, 0),
        (QueueToken.status == TokenStatus.ON_THE_WAY, 1),
        else_=2,
    )
    up_next_res = await db.execute(
        select(QueueToken)
        .where(
            QueueToken.business_id == business.id,
            QueueToken.service_date == today,
            QueueToken.status.in_(list(WAITING_POOL_STATUSES)),
        )
        .order_by(
            readiness_rank.asc(),
            QueueToken.priority_level.desc(),
            QueueToken.created_at.asc(),
        )
        .limit(12)
    )
    up_next = [
        DisplayUpNextItem(
            token_number=t.token_number,
            service_name=services_map[t.service_id].name if t.service_id in services_map else "",
            status=t.status,
        )
        for t in up_next_res.scalars().all()
    ]

    completed_res = await db.execute(
        select(QueueToken)
        .where(
            QueueToken.business_id == business.id,
            QueueToken.service_date == today,
            QueueToken.status == TokenStatus.COMPLETED,
        )
        .order_by(QueueToken.completed_at.desc())
        .limit(8)
    )
    recently_completed = [
        DisplayCompletedItem(
            token_number=t.token_number,
            service_name=services_map[t.service_id].name if t.service_id in services_map else "",
            counter_name=counters_map[t.counter_id].name
            if t.counter_id and t.counter_id in counters_map
            else None,
            completed_at=t.completed_at,
        )
        for t in completed_res.scalars().all()
    ]

    return PublicDisplayOut(
        business_name=business.name,
        business_slug=business.slug,
        is_open=business.is_open,
        is_paused=business.is_paused,
        updated_at=datetime.now(timezone.utc),
        now_serving=now_serving,
        up_next=up_next,
        recently_completed=recently_completed,
    )
