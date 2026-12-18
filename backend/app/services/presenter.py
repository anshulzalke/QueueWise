import math
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Business, Counter, QueueEvent, QueueToken, Service, TokenStatus
from app.realtime.manager import ws_manager
from app.schemas.token import PublicTokenOut, QueueEventPublicOut
from app.services.eta_engine import get_latest_prediction_for_token


async def build_public_token_out(
    db: AsyncSession,
    token: QueueToken,
    business: Business,
    service: Service,
) -> PublicTokenOut:
    """Serialize PublicTokenOut without internal DB IDs or phone numbers."""
    counter_name: str | None = None
    if token.counter_id is not None:
        ctr_res = await db.execute(select(Counter.name).where(Counter.id == token.counter_id))
        counter_name = ctr_res.scalar_one_or_none()

    ahead_count, est_wait, eta_updated_at = await get_latest_prediction_for_token(
        db, token, service
    )
    window_min = max(0, est_wait - max(2, math.floor(est_wait * 0.2))) if est_wait > 0 else 0
    window_max = est_wait + max(3, math.ceil(est_wait * 0.25)) if est_wait > 0 else 0

    events_res = await db.execute(
        select(QueueEvent)
        .where(QueueEvent.token_id == token.id)
        .order_by(QueueEvent.created_at.desc())
        .limit(10)
    )
    events = [
        QueueEventPublicOut(
            from_status=e.from_status,
            to_status=e.to_status,
            note=e.note,
            created_at=e.created_at,
        )
        for e in events_res.scalars().all()
    ]

    first_name = token.customer_name.strip().split()[0] if token.customer_name.strip() else "Guest"
    can_rejoin = (
        token.status == TokenStatus.NO_SHOW
        and token.rejoin_count < business.max_rejoin_attempts
        and business.is_open
    )

    last_updated = max(token.updated_at, eta_updated_at)

    return PublicTokenOut(
        public_tracking_id=token.public_tracking_id,
        token_number=token.token_number,
        status=token.status,
        business_name=business.name,
        business_slug=business.slug,
        is_paused=business.is_paused,
        is_open=business.is_open,
        service_name=service.name,
        counter_name=counter_name,
        customer_first_name=first_name,
        queue_ahead_count=ahead_count,
        estimated_wait_minutes=est_wait,
        eta_window_min=window_min,
        eta_window_max=window_max,
        last_updated_at=last_updated,
        called_at=token.called_at,
        grace_expires_at=token.grace_expires_at,
        rejoin_count=token.rejoin_count,
        max_rejoin_attempts=business.max_rejoin_attempts,
        can_rejoin=can_rejoin,
        version=token.version,
        created_at=token.created_at,
        events=events,
    )


async def broadcast_business_queue_change(
    db: AsyncSession,
    business: Business,
    reason: str,
    affected_tokens: list[QueueToken] | None = None,
) -> None:
    """Broadcast real-time updates to staff, display screen, and affected customer tracking rooms."""
    await ws_manager.broadcast(
        f"staff:{business.id}",
        {"event": "queue.updated", "reason": reason},
    )
    await ws_manager.broadcast(
        f"display:{business.slug}",
        {"event": "display.updated", "reason": reason},
    )

    if affected_tokens:
        token_ids = list({t.id for t in affected_tokens})
        fresh_res = await db.execute(select(QueueToken).where(QueueToken.id.in_(token_ids)))
        fresh_tokens = list(fresh_res.scalars().all())
        svcs_res = await db.execute(select(Service).where(Service.business_id == business.id))
        services_map = {s.id: s for s in svcs_res.scalars().all()}
        for tok in fresh_tokens:
            svc = services_map.get(tok.service_id)
            if svc is None:
                continue
            payload = await build_public_token_out(db, tok, business, svc)
            await ws_manager.broadcast(
                f"track:{tok.public_tracking_id}",
                {"event": "token.updated", "data": payload.model_dump(mode="json")},
            )
