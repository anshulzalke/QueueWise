from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ACTIVE_TOKEN_STATUSES, QueueToken, Service, TokenStatus
from app.schemas.analytics import (
    AnalyticsSummaryOut,
    DailyVolumePoint,
    PeakHourPoint,
    ServiceBreakdownPoint,
)


async def compute_business_analytics(
    db: AsyncSession,
    business_id: int,
    days: int = 7,
) -> AnalyticsSummaryOut:
    end_date = date.today()
    start_date = end_date - timedelta(days=max(days - 1, 0))

    tokens_res = await db.execute(
        select(QueueToken).where(
            QueueToken.business_id == business_id,
            QueueToken.service_date >= start_date,
        )
    )
    tokens = list(tokens_res.scalars().all())

    svcs_res = await db.execute(select(Service).where(Service.business_id == business_id))
    services_map = {s.id: s for s in svcs_res.scalars().all()}

    total = len(tokens)
    completed = sum(1 for t in tokens if t.status == TokenStatus.COMPLETED)
    no_show = sum(1 for t in tokens if t.status == TokenStatus.NO_SHOW)
    cancelled = sum(1 for t in tokens if t.status == TokenStatus.CANCELLED)
    active = sum(1 for t in tokens if t.status in ACTIVE_TOKEN_STATUSES)

    resolved_count = completed + no_show
    no_show_rate = round((no_show / resolved_count) * 100, 1) if resolved_count > 0 else 0.0

    wait_durations: list[float] = []
    service_durations: list[float] = []
    for t in tokens:
        if t.started_at and t.created_at and t.started_at >= t.created_at:
            wait_durations.append((t.started_at - t.created_at).total_seconds() / 60.0)
        if t.completed_at and t.started_at and t.completed_at >= t.started_at:
            service_durations.append((t.completed_at - t.started_at).total_seconds() / 60.0)

    avg_wait = round(sum(wait_durations) / len(wait_durations), 1) if wait_durations else 0.0
    avg_service = (
        round(sum(service_durations) / len(service_durations), 1) if service_durations else 0.0
    )

    daily_buckets: dict[date, dict[str, int]] = {}
    cursor = start_date
    while cursor <= end_date:
        daily_buckets[cursor] = {"total": 0, "completed": 0, "no_show": 0, "cancelled": 0}
        cursor += timedelta(days=1)

    hour_buckets: dict[int, int] = defaultdict(int)
    svc_buckets: dict[int, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "completed": 0, "no_show": 0}
    )

    for t in tokens:
        bucket = daily_buckets.get(t.service_date)
        if bucket is not None:
            bucket["total"] += 1
            if t.status == TokenStatus.COMPLETED:
                bucket["completed"] += 1
            elif t.status == TokenStatus.NO_SHOW:
                bucket["no_show"] += 1
            elif t.status == TokenStatus.CANCELLED:
                bucket["cancelled"] += 1

        local_hour = t.created_at.astimezone().hour if t.created_at else 0
        hour_buckets[local_hour] += 1

        sb = svc_buckets[t.service_id]
        sb["total"] += 1
        if t.status == TokenStatus.COMPLETED:
            sb["completed"] += 1
        elif t.status == TokenStatus.NO_SHOW:
            sb["no_show"] += 1

    daily_volume = [
        DailyVolumePoint(
            date=d.isoformat(),
            total=vals["total"],
            completed=vals["completed"],
            no_show=vals["no_show"],
            cancelled=vals["cancelled"],
        )
        for d, vals in sorted(daily_buckets.items())
    ]

    peak_hours = [
        PeakHourPoint(hour_label=f"{h:02d}:00", count=hour_buckets.get(h, 0))
        for h in range(7, 22)
    ]

    by_service = [
        ServiceBreakdownPoint(
            service_name=services_map[sid].name if sid in services_map else f"Service #{sid}",
            code_prefix=services_map[sid].code_prefix if sid in services_map else "?",
            total=vals["total"],
            completed=vals["completed"],
            no_show=vals["no_show"],
        )
        for sid, vals in svc_buckets.items()
    ]

    return AnalyticsSummaryOut(
        days=days,
        total_tokens=total,
        completed_tokens=completed,
        no_show_tokens=no_show,
        cancelled_tokens=cancelled,
        active_tokens=active,
        no_show_rate_percent=no_show_rate,
        avg_wait_minutes=avg_wait,
        avg_service_minutes=avg_service,
        daily_volume=daily_volume,
        peak_hours=peak_hours,
        by_service=by_service,
    )
