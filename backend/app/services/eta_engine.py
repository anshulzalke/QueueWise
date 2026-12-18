import math
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    WAITING_POOL_STATUSES,
    Business,
    Counter,
    EtaPrediction,
    QueueToken,
    Service,
    TokenStatus,
)


class ETAPredictor(ABC):
    """Modular interface so an ML model (e.g. Scikit-Learn) can plug in later."""

    @abstractmethod
    def predict_wait_minutes(
        self,
        queue_ahead_count: int,
        serving_count: int,
        active_counters: int,
        avg_service_minutes: float,
    ) -> int:
        raise NotImplementedError


class RollingAverageETAPredictor(ETAPredictor):
    """Adaptive ETA predictor using rolling historical durations and active counter capacity."""

    def predict_wait_minutes(
        self,
        queue_ahead_count: int,
        serving_count: int,
        active_counters: int,
        avg_service_minutes: float,
    ) -> int:
        counters = max(active_counters, 1)
        if queue_ahead_count == 0 and serving_count == 0:
            return 0
        # Active counters currently serving contribute ~0.5 remaining service duration on average
        serving_load = min(serving_count, counters) * 0.5
        effective_units = queue_ahead_count + serving_load
        return max(1, math.ceil((effective_units * avg_service_minutes) / counters))


DEFAULT_PREDICTOR: ETAPredictor = RollingAverageETAPredictor()


async def get_rolling_service_duration(
    db: AsyncSession,
    business_id: int,
    service: Service,
    sample_size: int = 20,
) -> float:
    """Compute rolling average duration (minutes) from recent completed tokens, falling back to configured default."""
    res = await db.execute(
        select(QueueToken.started_at, QueueToken.completed_at)
        .where(
            QueueToken.business_id == business_id,
            QueueToken.service_id == service.id,
            QueueToken.status == TokenStatus.COMPLETED,
            QueueToken.started_at.is_not(None),
            QueueToken.completed_at.is_not(None),
        )
        .order_by(QueueToken.completed_at.desc())
        .limit(sample_size)
    )
    durations: list[float] = []
    for started_at, completed_at in res.all():
        if started_at and completed_at and completed_at >= started_at:
            mins = (completed_at - started_at).total_seconds() / 60.0
            # Clamp unreasonable spikes/sub-second test completions minimally while keeping accuracy
            clamped = max(1.0, min(mins, 180.0))
            durations.append(clamped)

    if not durations:
        return float(service.avg_service_minutes)
    return sum(durations) / len(durations)


async def _count_active_counters(
    db: AsyncSession,
    business_id: int,
    service_id: int,
) -> int:
    res = await db.execute(
        select(func.count(Counter.id)).where(
            Counter.business_id == business_id,
            Counter.is_active.is_(True),
            or_(Counter.service_id == service_id, Counter.service_id.is_(None)),
        )
    )
    return int(res.scalar_one() or 0)


async def _count_serving_tokens(
    db: AsyncSession,
    business_id: int,
    service_id: int,
) -> int:
    res = await db.execute(
        select(func.count(QueueToken.id)).where(
            QueueToken.business_id == business_id,
            QueueToken.service_id == service_id,
            QueueToken.status.in_([TokenStatus.SERVING, TokenStatus.CALLED]),
        )
    )
    return int(res.scalar_one() or 0)


async def get_latest_prediction_for_token(
    db: AsyncSession,
    token: QueueToken,
    service: Service,
) -> tuple[int, int, datetime]:
    """Return (queue_ahead_count, predicted_wait_minutes, last_updated_at)."""
    if token.status in {TokenStatus.CALLED, TokenStatus.GRACE_PERIOD, TokenStatus.SERVING}:
        return 0, 0, token.updated_at
    if token.status in {TokenStatus.COMPLETED, TokenStatus.NO_SHOW, TokenStatus.CANCELLED}:
        return 0, 0, token.updated_at

    pred_res = await db.execute(
        select(EtaPrediction)
        .where(EtaPrediction.token_id == token.id)
        .order_by(EtaPrediction.created_at.desc())
        .limit(1)
    )
    latest = pred_res.scalar_one_or_none()
    if latest is not None:
        return latest.queue_ahead_count, latest.predicted_wait_minutes, latest.created_at

    # Fallback if no snapshot exists yet
    ahead_res = await db.execute(
        select(func.count(QueueToken.id)).where(
            QueueToken.business_id == token.business_id,
            QueueToken.service_id == token.service_id,
            QueueToken.status.in_(list(WAITING_POOL_STATUSES)),
            QueueToken.id != token.id,
            or_(
                QueueToken.priority_level > token.priority_level,
                (QueueToken.priority_level == token.priority_level)
                & (QueueToken.created_at < token.created_at),
            ),
        )
    )
    ahead_count = int(ahead_res.scalar_one() or 0)
    active_counters = await _count_active_counters(db, token.business_id, token.service_id)
    serving_count = await _count_serving_tokens(db, token.business_id, token.service_id)
    avg_dur = await get_rolling_service_duration(db, token.business_id, service)
    est = DEFAULT_PREDICTOR.predict_wait_minutes(
        queue_ahead_count=ahead_count,
        serving_count=serving_count,
        active_counters=active_counters,
        avg_service_minutes=avg_dur,
    )
    return ahead_count, est, token.updated_at


async def recalculate_etas_for_business(
    db: AsyncSession,
    business: Business,
    predictor: ETAPredictor = DEFAULT_PREDICTOR,
) -> list[tuple[QueueToken, int]]:
    """
    Recalculate and persist ETAs for all waiting-pool tokens of a business.
    Freezes updates when business.is_paused is True.
    Returns list of (token, predicted_wait_minutes) updated.
    """
    if business.is_paused:
        return []

    svc_res = await db.execute(
        select(Service).where(Service.business_id == business.id, Service.is_active.is_(True))
    )
    services = list(svc_res.scalars().all())
    updated_results: list[tuple[QueueToken, int]] = []

    for svc in services:
        avg_dur = await get_rolling_service_duration(db, business.id, svc)
        active_counters = await _count_active_counters(db, business.id, svc.id)
        serving_count = await _count_serving_tokens(db, business.id, svc.id)

        tok_res = await db.execute(
            select(QueueToken)
            .where(
                QueueToken.business_id == business.id,
                QueueToken.service_id == svc.id,
                QueueToken.status.in_(list(WAITING_POOL_STATUSES)),
            )
            .order_by(QueueToken.priority_level.desc(), QueueToken.created_at.asc())
        )
        waiting_tokens = list(tok_res.scalars().all())

        for idx, tok in enumerate(waiting_tokens):
            predicted = predictor.predict_wait_minutes(
                queue_ahead_count=idx,
                serving_count=serving_count,
                active_counters=active_counters,
                avg_service_minutes=avg_dur,
            )
            db.add(
                EtaPrediction(
                    token_id=tok.id,
                    predicted_wait_minutes=predicted,
                    active_counters=active_counters,
                    queue_ahead_count=idx,
                    created_at=datetime.now(timezone.utc),
                )
            )
            updated_results.append((tok, predicted))

    await db.commit()
    return updated_results
