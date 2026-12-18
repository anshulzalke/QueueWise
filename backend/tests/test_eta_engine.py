from datetime import datetime, timedelta, timezone
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Business, EtaPrediction, NotificationLog, QueueToken, TokenStatus
from app.services.eta_engine import recalculate_etas_for_business
from app.services.notification_service import dispatch_eta_stage_alerts
from tests.conftest import register_and_setup_business


async def test_dynamic_eta_counter_scaling_pause_freeze_and_alert_dedup(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    biz = await register_and_setup_business(
        client, "ETA Clinic", "owner@eta.dev", slug="eta-clinic"
    )
    svc_id = biz["service"]["id"]

    # Join 4 customers (service default = 10 min, 1 active counter)
    tokens = []
    for i in range(4):
        r = await client.post(
            "/api/v1/public/businesses/eta-clinic/join",
            json={
                "service_id": svc_id,
                "customer_name": f"Visitor {i}",
                "customer_phone": f"911110000{i}",
            },
        )
        assert r.status_code == 201
        tokens.append(r.json())

    # 4th customer has 3 people ahead -> 3 * 10 / 1 = 30 min
    t4 = (await client.get(f"/api/v1/public/track/{tokens[3]['public_tracking_id']}")).json()
    assert t4["queue_ahead_count"] == 3
    assert t4["estimated_wait_minutes"] == 30

    # Open a 2nd counter -> ETA drops proportionally (3 * 10 / 2 = 15 min)
    ctr2 = await client.post(
        "/api/v1/counters",
        headers=biz["headers"],
        json={"name": "Counter 2", "service_id": svc_id, "is_active": True},
    )
    assert ctr2.status_code == 201

    t4_scaled = (
        await client.get(f"/api/v1/public/track/{tokens[3]['public_tracking_id']}")
    ).json()
    assert t4_scaled["estimated_wait_minutes"] == 15

    # Verify stage alert deduplication: running dispatch twice does not duplicate NotificationLog
    biz_row = (
        await db_session.execute(select(Business).where(Business.slug == "eta-clinic"))
    ).scalar_one()
    predictions = await recalculate_etas_for_business(db_session, biz_row)
    await dispatch_eta_stage_alerts(db_session, biz_row, predictions)
    count_after_first = (
        await db_session.execute(
            select(func.count(NotificationLog.id)).where(
                NotificationLog.stage_minutes.is_not(None)
            )
        )
    ).scalar_one()
    await dispatch_eta_stage_alerts(db_session, biz_row, predictions)
    count_after_second = (
        await db_session.execute(
            select(func.count(NotificationLog.id)).where(
                NotificationLog.stage_minutes.is_not(None)
            )
        )
    ).scalar_one()
    assert count_after_first == count_after_second

    # Pause queue -> ETA updates freeze
    pred_count_before_pause = (
        await db_session.execute(select(func.count(EtaPrediction.id)))
    ).scalar_one()
    pause_res = await client.patch(
        "/api/v1/business/queue-status",
        headers=biz["headers"],
        json={"is_paused": True},
    )
    assert pause_res.status_code == 200 and pause_res.json()["is_paused"] is True

    await client.post(
        f"/api/v1/public/track/{tokens[0]['public_tracking_id']}/action",
        json={"action": "on_the_way"},
    )
    pred_count_while_paused = (
        await db_session.execute(select(func.count(EtaPrediction.id)))
    ).scalar_one()
    assert pred_count_while_paused == pred_count_before_pause

    # Rolling historical average adapts after completed tokens
    await client.patch(
        "/api/v1/business/queue-status",
        headers=biz["headers"],
        json={"is_paused": False},
    )
    # Seed a completed token with 20 min duration
    now = datetime.now(timezone.utc)
    db_session.add(
        QueueToken(
            business_id=biz_row.id,
            service_id=svc_id,
            service_date=now.date(),
            token_number="G-999",
            customer_name="History",
            customer_phone="9000000000",
            status=TokenStatus.COMPLETED,
            started_at=now - timedelta(minutes=20),
            completed_at=now,
        )
    )
    await db_session.commit()
    await recalculate_etas_for_business(db_session, biz_row)
    t4_adapted = (
        await client.get(f"/api/v1/public/track/{tokens[3]['public_tracking_id']}")
    ).json()
    # 3 ahead * 20 min / 2 counters = 30 min
    assert t4_adapted["estimated_wait_minutes"] == 30
