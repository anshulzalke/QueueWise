from httpx import AsyncClient

from tests.conftest import register_and_setup_business


async def test_display_screen_qr_and_owner_analytics(client: AsyncClient) -> None:
    biz = await register_and_setup_business(
        client, "Display Clinic", "owner@display.dev", slug="display-clinic"
    )

    # Join 2 customers
    await client.post(
        "/api/v1/public/businesses/display-clinic/join",
        json={
            "service_id": biz["service"]["id"],
            "customer_name": "Secret Name One",
            "customer_phone": "9888877777",
        },
    )
    await client.post(
        "/api/v1/public/businesses/display-clinic/join",
        json={
            "service_id": biz["service"]["id"],
            "customer_name": "Secret Name Two",
            "customer_phone": "9777766666",
        },
    )

    # Call and serve first token
    called = await client.post(
        "/api/v1/queue/call-next",
        headers=biz["headers"],
        json={"counter_id": biz["counter"]["id"]},
    )
    assert called.status_code == 200
    await client.post(
        f"/api/v1/queue/tokens/{called.json()['id']}/transition",
        headers=biz["headers"],
        json={"to_status": "SERVING"},
    )

    # Public display screen exposes tokens & counters, NEVER customer names or phones
    disp_res = await client.get("/api/v1/public/businesses/display-clinic/display")
    assert disp_res.status_code == 200
    disp_text = disp_res.text
    assert "Secret Name" not in disp_text
    assert "9888877777" not in disp_text
    disp = disp_res.json()
    assert len(disp["now_serving"]) == 1
    assert disp["now_serving"][0]["token_number"] == "G-001"
    assert len(disp["up_next"]) == 1
    assert disp["up_next"][0]["token_number"] == "G-002"

    # Complete G-001
    await client.post(
        f"/api/v1/queue/tokens/{called.json()['id']}/transition",
        headers=biz["headers"],
        json={"to_status": "COMPLETED"},
    )

    # QR endpoints return PNG and SVG
    qr_png = await client.get("/api/v1/business/qr?fmt=png", headers=biz["headers"])
    assert qr_png.status_code == 200 and qr_png.headers["content-type"] == "image/png"
    assert qr_png.content.startswith(b"\x89PNG")

    qr_svg = await client.get("/api/v1/business/qr?fmt=svg", headers=biz["headers"])
    assert qr_svg.status_code == 200 and "image/svg+xml" in qr_svg.headers["content-type"]
    assert b"<svg" in qr_svg.content

    # Owner analytics reflects real token counts
    analytics = await client.get("/api/v1/analytics/summary?days=7", headers=biz["headers"])
    assert analytics.status_code == 200
    summary = analytics.json()
    assert summary["total_tokens"] == 2
    assert summary["completed_tokens"] == 1
    assert summary["active_tokens"] == 1
