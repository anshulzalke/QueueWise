import os

# Must be set before importing app.* so engine & AsyncSessionLocal bind to the test DB
os.environ["DATABASE_URL"] = (
    "postgresql+psycopg://queuewise:queuewise_dev_password@localhost:5432/queuewise_test"
)
os.environ["JWT_SECRET"] = "test-jwt-secret-key-queuewise"

from collections.abc import AsyncGenerator
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal, Base, engine
from app.main import app


@pytest_asyncio.fixture(scope="session", autouse=True)
async def prepare_test_database() -> AsyncGenerator[None, None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def clean_tables() -> AsyncGenerator[None, None]:
    yield
    async with AsyncSessionLocal() as db:
        await db.execute(
            text(
                "TRUNCATE TABLE eta_predictions, notification_logs, queue_events, "
                "queue_tokens, counters, services, users, businesses RESTART IDENTITY CASCADE"
            )
        )
        await db.commit()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def register_and_setup_business(
    client: AsyncClient,
    business_name: str,
    owner_email: str,
    slug: str | None = None,
) -> dict:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "business_name": business_name,
            "business_slug": slug,
            "owner_name": "Owner Admin",
            "email": owner_email,
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    svc_res = await client.post(
        "/api/v1/services",
        headers=headers,
        json={"name": "General Desk", "code_prefix": "G", "avg_service_minutes": 10},
    )
    assert svc_res.status_code == 201, svc_res.text
    service = svc_res.json()

    ctr_res = await client.post(
        "/api/v1/counters",
        headers=headers,
        json={"name": "Counter 1", "service_id": service["id"], "is_active": True},
    )
    assert ctr_res.status_code == 201, ctr_res.text
    counter = ctr_res.json()

    return {
        "headers": headers,
        "business": data["business"],
        "user": data["user"],
        "service": service,
        "counter": counter,
    }
