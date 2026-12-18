import asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from tests.conftest import register_and_setup_business


async def test_concurrent_token_generation_and_call_next(client: AsyncClient) -> None:
    biz = await register_and_setup_business(
        client, "Race Clinic", "owner@race.dev", slug="race-clinic"
    )
    # Add a second active counter for the same service
    ctr2_res = await client.post(
        "/api/v1/counters",
        headers=biz["headers"],
        json={"name": "Counter 2", "service_id": biz["service"]["id"], "is_active": True},
    )
    assert ctr2_res.status_code == 201
    counter1 = biz["counter"]
    counter2 = ctr2_res.json()

    # Fire 5 concurrent joins against the same service
    async def join_one(idx: int):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            return await ac.post(
                "/api/v1/public/businesses/race-clinic/join",
                json={
                    "service_id": biz["service"]["id"],
                    "customer_name": f"Customer {idx}",
                    "customer_phone": f"900000000{idx}",
                },
            )

    join_responses = await asyncio.gather(*(join_one(i) for i in range(5)))
    assert all(r.status_code == 201 for r in join_responses)
    token_numbers = sorted(r.json()["token_number"] for r in join_responses)
    assert token_numbers == ["G-001", "G-002", "G-003", "G-004", "G-005"]

    # Fire 2 simultaneous Call Next requests on Counter 1 and Counter 2
    async def call_at_counter(counter_id: int):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            return await ac.post(
                "/api/v1/queue/call-next",
                headers=biz["headers"],
                json={"counter_id": counter_id},
            )

    r_call1, r_call2 = await asyncio.gather(
        call_at_counter(counter1["id"]),
        call_at_counter(counter2["id"]),
    )
    assert r_call1.status_code == 200
    assert r_call2.status_code == 200

    # Must claim two distinct tokens, never the same token
    assert r_call1.json()["id"] != r_call2.json()["id"]
    assert r_call1.json()["token_number"] != r_call2.json()["token_number"]
