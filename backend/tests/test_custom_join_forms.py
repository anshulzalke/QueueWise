from httpx import AsyncClient

from tests.conftest import register_and_setup_business


async def test_salon_minimal_join_without_phone_and_clinic_meta_privacy(
    client: AsyncClient,
) -> None:
    # 1. Salon preset: Service + Name only (no phone, no extra_fields)
    salon = await register_and_setup_business(
        client, "StyleCraft Salon", "owner@salon.dev", slug="stylecraft-salon"
    )
    salon_cfg = {
        "service_label": "Service",
        "show_phone": False,
        "require_phone": False,
        "extra_fields": [],
    }
    upd_salon = await client.patch(
        "/api/v1/business",
        headers=salon["headers"],
        json={"form_config": salon_cfg},
    )
    assert upd_salon.status_code == 200
    assert upd_salon.json()["form_config"] == salon_cfg

    # Public business info returns form_config
    pub_salon = await client.get("/api/v1/public/businesses/stylecraft-salon")
    assert pub_salon.status_code == 200
    assert pub_salon.json()["form_config"] == salon_cfg

    # Customer joins with ONLY service_id + customer_name (no phone)
    join_salon = await client.post(
        "/api/v1/public/businesses/stylecraft-salon/join",
        json={
            "service_id": salon["service"]["id"],
            "customer_name": "Riya Kapoor",
        },
    )
    assert join_salon.status_code == 201, join_salon.text
    salon_staff_tokens = (
        await client.get("/api/v1/queue/tokens", headers=salon["headers"])
    ).json()
    assert len(salon_staff_tokens) == 1
    assert salon_staff_tokens[0]["customer_phone"] is None
    assert salon_staff_tokens[0]["customer_meta"] == {}

    # 2. Clinic/Hospital preset: Department + Name + optional Phone + optional Age
    clinic = await register_and_setup_business(
        client, "CityCare Diagnostics", "owner@clinic.dev", slug="citycare-diagnostics"
    )
    clinic_cfg = {
        "service_label": "Department",
        "show_phone": True,
        "require_phone": False,
        "extra_fields": [
            {"key": "age", "label": "Age", "type": "number", "required": False},
        ],
    }
    assert (
        await client.patch(
            "/api/v1/business",
            headers=clinic["headers"],
            json={"form_config": clinic_cfg},
        )
    ).status_code == 200

    # Invalid non-numeric age rejected
    bad_age = await client.post(
        "/api/v1/public/businesses/citycare-diagnostics/join",
        json={
            "service_id": clinic["service"]["id"],
            "customer_name": "Vikram Rao",
            "customer_meta": {"age": "thirty-four"},
        },
    )
    assert bad_age.status_code == 422

    # Valid clinic join with optional phone omitted + valid age + unknown key stripped
    join_clinic = await client.post(
        "/api/v1/public/businesses/citycare-diagnostics/join",
        json={
            "service_id": clinic["service"]["id"],
            "customer_name": "Vikram Rao",
            "customer_meta": {"age": "34", "rogue_key": "ignored"},
        },
    )
    assert join_clinic.status_code == 201, join_clinic.text

    # Staff sees customer_meta={"age": "34"}
    clinic_staff_tokens = (
        await client.get("/api/v1/queue/tokens", headers=clinic["headers"])
    ).json()
    assert len(clinic_staff_tokens) == 1
    assert clinic_staff_tokens[0]["customer_meta"] == {"age": "34"}
    assert clinic_staff_tokens[0]["customer_phone"] is None

    # Public display screen must never leak customer_name, customer_phone, or customer_meta
    disp = await client.get("/api/v1/public/businesses/citycare-diagnostics/display")
    assert disp.status_code == 200
    assert "Vikram" not in disp.text
    assert "34" not in disp.text
    assert "customer_meta" not in disp.text


async def test_required_phone_and_required_extra_field_validation(
    client: AsyncClient,
) -> None:
    biz = await register_and_setup_business(
        client, "Strict Desk", "owner@strict.dev", slug="strict-desk"
    )
    strict_cfg = {
        "service_label": "Counter Type",
        "show_phone": True,
        "require_phone": True,
        "extra_fields": [
            {"key": "patient_id", "label": "Patient ID", "type": "text", "required": True},
        ],
    }
    assert (
        await client.patch(
            "/api/v1/business",
            headers=biz["headers"],
            json={"form_config": strict_cfg},
        )
    ).status_code == 200

    # Missing required phone -> 422
    no_phone = await client.post(
        "/api/v1/public/businesses/strict-desk/join",
        json={
            "service_id": biz["service"]["id"],
            "customer_name": "Neha Sen",
            "customer_meta": {"patient_id": "P-42"},
        },
    )
    assert no_phone.status_code == 422

    # Missing required extra field -> 422
    no_meta = await client.post(
        "/api/v1/public/businesses/strict-desk/join",
        json={
            "service_id": biz["service"]["id"],
            "customer_name": "Neha Sen",
            "customer_phone": "9876543210",
            "customer_meta": {},
        },
    )
    assert no_meta.status_code == 422

    # Both provided -> 201
    ok = await client.post(
        "/api/v1/public/businesses/strict-desk/join",
        json={
            "service_id": biz["service"]["id"],
            "customer_name": "Neha Sen",
            "customer_phone": "9876543210",
            "customer_meta": {"patient_id": "P-42"},
        },
    )
    assert ok.status_code == 201
