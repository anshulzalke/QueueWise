from datetime import datetime, timedelta, timezone
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import QueueToken
from app.services.scheduler import process_grace_expiries
from tests.conftest import register_and_setup_business


async def test_grace_expiry_and_rejoin_limits(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    biz = await register_and_setup_business(
        client, "Grace Clinic", "owner@grace.dev", slug="grace-clinic"
    )
    # Set max_rejoin_attempts = 1
    pol = await client.patch(
        "/api/v1/business",
        headers=biz["headers"],
        json={"max_rejoin_attempts": 1, "grace_period_minutes": 3},
    )
    assert pol.status_code == 200

    # Customer joins (G-001) and another joins behind them (G-002)
    j1 = await client.post(
        "/api/v1/public/businesses/grace-clinic/join",
        json={
            "service_id": biz["service"]["id"],
            "customer_name": "Late Customer",
            "customer_phone": "9000000011",
        },
    )
    j2 = await client.post(
        "/api/v1/public/businesses/grace-clinic/join",
        json={
            "service_id": biz["service"]["id"],
            "customer_name": "Second Customer",
            "customer_phone": "9000000022",
        },
    )
    assert j1.status_code == 201 and j2.status_code == 201
    t1_uuid = j1.json()["public_tracking_id"]

    # Call G-001 -> start grace period -> simulate expiry
    c1 = await client.post(
        "/api/v1/queue/call-next",
        headers=biz["headers"],
        json={"counter_id": biz["counter"]["id"]},
    )
    assert c1.status_code == 200 and c1.json()["token_number"] == "G-001"
    t1_id = c1.json()["id"]

    g1 = await client.post(
        f"/api/v1/queue/tokens/{t1_id}/transition",
        headers=biz["headers"],
        json={"to_status": "GRACE_PERIOD"},
    )
    assert g1.status_code == 200

    tok_row = (
        await db_session.execute(select(QueueToken).where(QueueToken.id == t1_id))
    ).scalar_one()
    tok_row.grace_expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    await db_session.commit()

    expired = await process_grace_expiries(db_session)
    assert len(expired) == 1

    # G-001 is now NO_SHOW and eligible to rejoin
    t1_track = (await client.get(f"/api/v1/public/track/{t1_uuid}")).json()
    assert t1_track["status"] == "NO_SHOW"
    assert t1_track["can_rejoin"] is True

    # Rejoin -> creates G-003 at tail (behind G-002), rejoin_count = 1
    rj1 = await client.post(f"/api/v1/public/track/{t1_uuid}/rejoin")
    assert rj1.status_code == 201
    rejoined = rj1.json()
    assert rejoined["token_number"] == "G-003"
    assert rejoined["rejoin_count"] == 1
    assert rejoined["queue_ahead_count"] == 1  # G-002 is ahead

    # Old NO_SHOW token cannot rejoin twice
    assert (await client.post(f"/api/v1/public/track/{t1_uuid}/rejoin")).status_code == 409

    # Even if G-003 later becomes NO_SHOW, max_rejoin_attempts=1 blocks a 2nd rejoin
    # Call G-002 & complete, then call G-003 -> NO_SHOW
    c2 = await client.post(
        "/api/v1/queue/call-next",
        headers=biz["headers"],
        json={"counter_id": biz["counter"]["id"]},
    )
    assert c2.status_code == 200
    await client.post(
        f"/api/v1/queue/tokens/{c2.json()['id']}/transition",
        headers=biz["headers"],
        json={"to_status": "SERVING"},
    )
    await client.post(
        f"/api/v1/queue/tokens/{c2.json()['id']}/transition",
        headers=biz["headers"],
        json={"to_status": "COMPLETED"},
    )

    c3 = await client.post(
        "/api/v1/queue/call-next",
        headers=biz["headers"],
        json={"counter_id": biz["counter"]["id"]},
    )
    assert c3.status_code == 200 and c3.json()["token_number"] == "G-003"
    await client.post(
        f"/api/v1/queue/tokens/{c3.json()['id']}/transition",
        headers=biz["headers"],
        json={"to_status": "NO_SHOW"},
    )

    t3_track = (
        await client.get(f"/api/v1/public/track/{rejoined['public_tracking_id']}")
    ).json()
    assert t3_track["can_rejoin"] is False
    assert (
        await client.post(f"/api/v1/public/track/{rejoined['public_tracking_id']}/rejoin")
    ).status_code == 409
