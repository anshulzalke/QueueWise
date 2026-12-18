import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models import Business, QueueToken, TokenStatus
from app.services.eta_engine import recalculate_etas_for_business
from app.services.notification_service import dispatch_eta_stage_alerts
from app.services.presenter import broadcast_business_queue_change
from app.services.state_machine import apply_status_transition

logger = logging.getLogger(__name__)


async def process_grace_expiries(db: AsyncSession) -> list[QueueToken]:
    """Transition expired GRACE_PERIOD tokens to NO_SHOW and broadcast updates."""
    now = datetime.now(timezone.utc)
    res = await db.execute(
        select(QueueToken)
        .where(
            QueueToken.status == TokenStatus.GRACE_PERIOD,
            QueueToken.grace_expires_at.is_not(None),
            QueueToken.grace_expires_at <= now,
        )
        .with_for_update(skip_locked=True)
    )
    expired_tokens = list(res.scalars().all())
    if not expired_tokens:
        return []

    affected_business_ids: set[int] = set()
    for token in expired_tokens:
        event = apply_status_transition(
            token=token,
            to_status=TokenStatus.NO_SHOW,
            actor_user_id=None,
            note="Grace period expired automatically",
        )
        db.add(event)
        affected_business_ids.add(token.business_id)

    await db.commit()
    for token in expired_tokens:
        await db.refresh(token)

    for bid in affected_business_ids:
        biz_res = await db.execute(select(Business).where(Business.id == bid))
        business = biz_res.scalar_one_or_none()
        if business is None:
            continue
        predictions = await recalculate_etas_for_business(db, business)
        await dispatch_eta_stage_alerts(db, business, predictions)
        biz_expired = [t for t in expired_tokens if t.business_id == bid]
        updated_waiting = [t for t, _ in predictions]
        await broadcast_business_queue_change(
            db,
            business,
            reason="grace_expired",
            affected_tokens=biz_expired + updated_waiting,
        )

    return expired_tokens


async def process_all_business_eta_alerts(db: AsyncSession) -> int:
    """Recheck ETA stage alerts for all active, unpaused open businesses."""
    biz_res = await db.execute(
        select(Business).where(Business.is_paused.is_(False), Business.is_open.is_(True))
    )
    businesses = list(biz_res.scalars().all())
    total_sent = 0
    for business in businesses:
        predictions = await recalculate_etas_for_business(db, business)
        total_sent += await dispatch_eta_stage_alerts(db, business, predictions)
    return total_sent


async def run_background_scheduler(interval_seconds: int = 5) -> None:
    """Periodic background loop for grace expiries and multi-stage return alerts."""
    while True:
        try:
            async with AsyncSessionLocal() as db:
                await process_grace_expiries(db)
                await process_all_business_eta_alerts(db)
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error in background queue scheduler")
        await asyncio.sleep(interval_seconds)
