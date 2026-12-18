from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import get_current_business, get_current_user, require_owner
from app.models import (
    WAITING_POOL_STATUSES,
    Business,
    NotificationEventType,
    QueueToken,
    User,
)
from app.schemas.business import BusinessOut, BusinessUpdateRequest
from app.services.eta_engine import recalculate_etas_for_business
from app.services.notification_service import (
    dispatch_eta_stage_alerts,
    send_token_event_notification,
)
from app.services.presenter import broadcast_business_queue_change
from app.services.qr_service import generate_qr_bytes

router = APIRouter(prefix="/business", tags=["Business"])


class QueueOperationalStatusRequest(BaseModel):
    is_paused: bool | None = None
    is_open: bool | None = None


async def _handle_operational_side_effects(
    db: AsyncSession,
    business: Business,
    was_paused: bool,
) -> None:
    waiting_res = await db.execute(
        select(QueueToken).where(
            QueueToken.business_id == business.id,
            QueueToken.status.in_(list(WAITING_POOL_STATUSES)),
        )
    )
    waiting_tokens = list(waiting_res.scalars().all())

    if not was_paused and business.is_paused:
        for tok in waiting_tokens:
            await send_token_event_notification(
                db=db,
                token=tok,
                event_type=NotificationEventType.QUEUE_PAUSED,
                title="Queue Temporarily Paused",
                message=f"{business.name} has paused service briefly. ETAs are frozen until resumed.",
            )
        await broadcast_business_queue_change(
            db, business, reason="queue_paused", affected_tokens=waiting_tokens
        )
    elif was_paused and not business.is_paused:
        predictions = await recalculate_etas_for_business(db, business)
        await dispatch_eta_stage_alerts(db, business, predictions)
        await broadcast_business_queue_change(
            db,
            business,
            reason="queue_resumed",
            affected_tokens=[t for t, _ in predictions],
        )
    else:
        await broadcast_business_queue_change(
            db, business, reason="business_updated", affected_tokens=waiting_tokens
        )


@router.get("", response_model=BusinessOut)
async def get_business(
    business: Annotated[Business, Depends(get_current_business)],
) -> Business:
    return business


@router.patch("", response_model=BusinessOut)
async def update_business_settings(
    payload: BusinessUpdateRequest,
    owner: Annotated[User, Depends(require_owner)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Business:
    was_paused = business.is_paused
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if field == "name" and value is not None:
            setattr(business, field, value.strip())
        else:
            setattr(business, field, value)

    await db.commit()
    await db.refresh(business)
    await _handle_operational_side_effects(db, business, was_paused)
    return business


@router.get("/qr")
async def download_business_qr(
    current_user: Annotated[User, Depends(get_current_user)],
    business: Annotated[Business, Depends(get_current_business)],
    fmt: str = Query(default="png", pattern="^(png|svg)$"),
) -> Response:
    settings = get_settings()
    base = settings.PUBLIC_APP_BASE_URL.rstrip("/")
    join_url = f"{base}/q/{business.slug}"
    content, media_type = generate_qr_bytes(join_url, fmt=fmt)
    ext = "svg" if fmt == "svg" else "png"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{business.slug}-queue-qr.{ext}"'},
    )


@router.patch("/queue-status", response_model=BusinessOut)
async def update_queue_status(
    payload: QueueOperationalStatusRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    business: Annotated[Business, Depends(get_current_business)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Business:
    was_paused = business.is_paused
    if payload.is_paused is not None:
        business.is_paused = payload.is_paused
    if payload.is_open is not None:
        business.is_open = payload.is_open

    await db.commit()
    await db.refresh(business)
    await _handle_operational_side_effects(db, business, was_paused)
    return business


@router.get("/qr")
async def download_business_qr(
    current_user: Annotated[User, Depends(get_current_user)],
    business: Annotated[Business, Depends(get_current_business)],
    fmt: str = Query(default="png", pattern="^(png|svg)$"),
) -> Response:
    settings = get_settings()
    base = settings.PUBLIC_APP_BASE_URL.rstrip("/")
    join_url = f"{base}/q/{business.slug}"
    content, media_type = generate_qr_bytes(join_url, fmt=fmt)
    ext = "svg" if fmt == "svg" else "png"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{business.slug}-queue-qr.{ext}"'},
    )
