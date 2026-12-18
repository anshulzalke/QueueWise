from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import QueueEvent, QueueToken
from tests.conftest import register_and_setup_business


async def test_token_state_machine_and_audit_trail(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    biz = await register_and_setup_business(
        client, "State Clinic", "owner@state.dev", slug="state-clinic"
    )

    join_res = await client.post(
        "/api/v1/public/businesses/state-clinic/join",
        json={
            "service_id": biz["service"]["id"],
            "customer_name": "Priya Nair",
            "customer_phone": "9876543210",
        },
    )
    assert join_res.status_code == 201
    pub = join_res.json()
    track_id = pub["public_tracking_id"]

    # Public payload never exposes internal DB id or phone
    assert "id" not in pub
    assert "customer_phone" not in pub

    # Stale version check rejected
    stale = await client.post(
        f"/api/v1/public/track/{track_id}/action",
        json={"action": "on_the_way", "expected_version": 999},
    )
    assert stale.status_code == 409

    # Valid customer transitions: WAITING -> ON_THE_WAY -> ARRIVED
    r1 = await client.post(
        f"/api/v1/public/track/{track_id}/action",
        json={"action": "on_the_way", "expected_version": pub["version"]},
    )
    assert r1.status_code == 200 and r1.json()["status"] == "ON_THE_WAY"

    r2 = await client.post(
        f"/api/v1/public/track/{track_id}/action",
        json={"action": "arrived", "expected_version": r1.json()["version"]},
    )
    assert r2.status_code == 200 and r2.json()["status"] == "ARRIVED"

    # Invalid backwards customer transition rejected
    bad = await client.post(
        f"/api/v1/public/track/{track_id}/action",
        json={"action": "on_the_way"},
    )
    assert bad.status_code == 409

    # Staff Call Next -> SERVING -> COMPLETED
    called = await client.post(
        "/api/v1/queue/call-next",
        headers=biz["headers"],
        json={"counter_id": biz["counter"]["id"]},
    )
    assert called.status_code == 200 and called.json()["status"] == "CALLED"
    tok_id = called.json()["id"]

    # Cannot jump straight from CALLED to COMPLETED without SERVING
    invalid_jump = await client.post(
        f"/api/v1/queue/tokens/{tok_id}/transition",
        headers=biz["headers"],
        json={"to_status": "COMPLETED"},
    )
    assert invalid_jump.status_code == 409

    serving = await client.post(
        f"/api/v1/queue/tokens/{tok_id}/transition",
        headers=biz["headers"],
        json={"to_status": "SERVING"},
    )
    assert serving.status_code == 200 and serving.json()["status"] == "SERVING"

    completed = await client.post(
        f"/api/v1/queue/tokens/{tok_id}/transition",
        headers=biz["headers"],
        json={"to_status": "COMPLETED"},
    )
    assert completed.status_code == 200 and completed.json()["status"] == "COMPLETED"

    # Terminal state rejects further changes
    post_terminal = await client.post(
        f"/api/v1/queue/tokens/{tok_id}/transition",
        headers=biz["headers"],
        json={"to_status": "CANCELLED"},
    )
    assert post_terminal.status_code == 409

    # Verify full audit trail in queue_events
    tok_row = (
        await db_session.execute(select(QueueToken).where(QueueToken.id == tok_id))
    ).scalar_one()
    events = (
        await db_session.execute(
            select(QueueEvent)
            .where(QueueEvent.token_id == tok_row.id)
            .order_by(QueueEvent.id.asc())
        )
    ).scalars().all()
    assert [e.to_status.value for e in events] == [
        "WAITING",
        "ON_THE_WAY",
        "ARRIVED",
        "CALLED",
        "SERVING",
        "COMPLETED",
    ]
