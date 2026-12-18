import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import Business, Counter, Service, User, UserRole

CLINIC_FORM_CONFIG = {
    "service_label": "Department",
    "show_phone": True,
    "require_phone": False,
    "extra_fields": [
        {"key": "age", "label": "Age", "type": "number", "required": False},
    ],
}

SALON_FORM_CONFIG = {
    "service_label": "Service",
    "show_phone": False,
    "require_phone": False,
    "extra_fields": [],
}


async def _seed_business(
    db,
    *,
    name: str,
    slug: str,
    form_config: dict,
    owner_email: str,
    owner_name: str,
    staff_email: str,
    staff_name: str,
    services_spec: list[tuple[str, str, int]],
    counters_spec: list[tuple[str, str, str]],
) -> None:
    existing_biz = await db.execute(select(Business).where(Business.slug == slug))
    business = existing_biz.scalar_one_or_none()

    if business is None:
        business = Business(
            name=name,
            slug=slug,
            grace_period_minutes=5,
            alert_intervals_json=[30, 15, 5],
            working_hours_json={
                "mon": "08:00-19:00",
                "tue": "08:00-19:00",
                "wed": "08:00-19:00",
                "thu": "08:00-19:00",
                "fri": "08:00-19:00",
                "sat": "08:00-15:00",
                "sun": "Closed",
            },
            form_config=form_config,
            max_rejoin_attempts=2,
            is_paused=False,
            is_open=True,
        )
        db.add(business)
        await db.flush()
    else:
        business.form_config = form_config

    async def get_or_create_user(email: str, full_name: str, password: str, role: UserRole) -> User:
        res = await db.execute(select(User).where(User.email == email))
        user = res.scalar_one_or_none()
        if user is None:
            user = User(
                business_id=business.id,
                name=full_name,
                email=email,
                password_hash=hash_password(password),
                role=role,
            )
            db.add(user)
            await db.flush()
        return user

    owner = await get_or_create_user(owner_email, owner_name, "OwnerPass123!", UserRole.OWNER)
    staff = await get_or_create_user(staff_email, staff_name, "StaffPass123!", UserRole.STAFF)
    role_users = {"owner": owner, "staff": staff}

    services_by_prefix: dict[str, Service] = {}
    for svc_name, prefix, avg_mins in services_spec:
        res = await db.execute(
            select(Service).where(
                Service.business_id == business.id,
                Service.code_prefix == prefix,
            )
        )
        svc = res.scalar_one_or_none()
        if svc is None:
            svc = Service(
                business_id=business.id,
                name=svc_name,
                code_prefix=prefix,
                avg_service_minutes=avg_mins,
                is_active=True,
            )
            db.add(svc)
            await db.flush()
        services_by_prefix[prefix] = svc

    for counter_name, prefix, assignee_key in counters_spec:
        res = await db.execute(
            select(Counter).where(
                Counter.business_id == business.id,
                Counter.name == counter_name,
            )
        )
        if res.scalar_one_or_none() is None:
            db.add(
                Counter(
                    business_id=business.id,
                    name=counter_name,
                    service_id=services_by_prefix[prefix].id,
                    assigned_staff_id=role_users[assignee_key].id,
                    is_active=True,
                )
            )


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        await _seed_business(
            db,
            name="CityCare Diagnostics",
            slug="citycare-diagnostics",
            form_config=CLINIC_FORM_CONFIG,
            owner_email="owner@citycare.dev",
            owner_name="Dr. Meera Nair",
            staff_email="staff@citycare.dev",
            staff_name="Rohan Verma",
            services_spec=[
                ("General Consultation", "G", 12),
                ("Blood Lab & Diagnostics", "L", 8),
                ("Radiology & X-Ray", "X", 15),
            ],
            counters_spec=[
                ("Counter 1 (Consultation)", "G", "owner"),
                ("Counter 2 (Blood Lab)", "L", "staff"),
                ("Counter 3 (Radiology)", "X", "staff"),
            ],
        )

        await _seed_business(
            db,
            name="StyleCraft Salon",
            slug="stylecraft-salon",
            form_config=SALON_FORM_CONFIG,
            owner_email="owner@stylecraft.dev",
            owner_name="Kavya Kapoor",
            staff_email="staff@stylecraft.dev",
            staff_name="Arjun Mehta",
            services_spec=[
                ("Haircut", "H", 25),
                ("Beard Trim", "B", 15),
                ("Hair Color", "C", 45),
            ],
            counters_spec=[
                ("Chair 1 (Haircut)", "H", "owner"),
                ("Chair 2 (Beard Trim)", "B", "staff"),
                ("Chair 3 (Hair Color)", "C", "staff"),
            ],
        )

        await db.commit()
        print("Seeded demo businesses:")
        print("  1) citycare-diagnostics (Clinic/Hospital preset)")
        print("     Owner: owner@citycare.dev / OwnerPass123!")
        print("     Staff: staff@citycare.dev / StaffPass123!")
        print("  2) stylecraft-salon (Salon minimal preset)")
        print("     Owner: owner@stylecraft.dev / OwnerPass123!")
        print("     Staff: staff@stylecraft.dev / StaffPass123!")


if __name__ == "__main__":
    asyncio.run(seed())
