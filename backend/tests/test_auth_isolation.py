from httpx import AsyncClient

from tests.conftest import register_and_setup_business


async def test_multi_tenant_isolation_and_rbac(client: AsyncClient) -> None:
    biz_a = await register_and_setup_business(
        client, "Alpha Clinic", "owner@alpha.dev", slug="alpha-clinic"
    )
    biz_b = await register_and_setup_business(
        client, "Beta Clinic", "owner@beta.dev", slug="beta-clinic"
    )

    # Create STAFF user in Business A
    staff_res = await client.post(
        "/api/v1/auth/staff",
        headers=biz_a["headers"],
        json={
            "name": "Staff A",
            "email": "staff@alpha.dev",
            "password": "Password123!",
            "role": "STAFF",
        },
    )
    assert staff_res.status_code == 201

    staff_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "staff@alpha.dev", "password": "Password123!"},
    )
    assert staff_login.status_code == 200
    staff_headers = {"Authorization": f"Bearer {staff_login.json()['access_token']}"}

    # Staff cannot access owner-only endpoints
    assert (
        await client.post(
            "/api/v1/services",
            headers=staff_headers,
            json={"name": "VIP", "code_prefix": "V", "avg_service_minutes": 5},
        )
    ).status_code == 403
    assert (
        await client.get("/api/v1/analytics/summary", headers=staff_headers)
    ).status_code == 403

    # Join token in Business B
    join_b = await client.post(
        "/api/v1/public/businesses/beta-clinic/join",
        json={
            "service_id": biz_b["service"]["id"],
            "customer_name": "Beta Patient",
            "customer_phone": "9999988888",
        },
    )
    assert join_b.status_code == 201

    # Business B owner sees 1 token; Business A owner sees 0 tokens
    toks_b = (await client.get("/api/v1/queue/tokens", headers=biz_b["headers"])).json()
    toks_a = (await client.get("/api/v1/queue/tokens", headers=biz_a["headers"])).json()
    assert len(toks_b) == 1
    assert len(toks_a) == 0

    # Business A cannot transition Business B's token or modify Business B's counter
    b_token_id = toks_b[0]["id"]
    cross_transition = await client.post(
        f"/api/v1/queue/tokens/{b_token_id}/transition",
        headers=biz_a["headers"],
        json={"to_status": "CANCELLED"},
    )
    assert cross_transition.status_code == 404

    cross_counter = await client.post(
        f"/api/v1/counters/{biz_b['counter']['id']}/toggle",
        headers=biz_a["headers"],
    )
    assert cross_counter.status_code == 404
