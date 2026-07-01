"""Test fixtures.

Tests run against an in-memory sqlite database (StaticPool so the single
connection is shared within a test). Env vars are set before importing the app
so the module-level engine constructs with a sqlite driver rather than asyncpg.
"""

import os

os.environ.setdefault("JWT_SECRET", "test-secret-please-change")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
# Disable rate limiting so shared in-process counters don't bleed across tests.
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

from collections.abc import AsyncGenerator  # noqa: E402
from decimal import Decimal  # noqa: E402

import fakeredis.aioredis  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core import redis as redis_module  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Material, Supplier, User, UserRole  # noqa: E402

REQUESTER_EMAIL = "requester@example.com"
APPROVER_EMAIL = "approver@example.com"
PASSWORD = "password123"


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    """Back the materials cache with an in-process fake Redis (per test)."""
    fake = fakeredis.aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(redis_module, "get_async_redis", lambda: fake)
    return fake


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def sessionmaker_(engine):
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


@pytest_asyncio.fixture
async def seed(sessionmaker_) -> dict:
    """Seed two users, a material and a supplier. Returns useful ids."""
    async with sessionmaker_() as db:
        requester = User(
            email=REQUESTER_EMAIL,
            full_name="Requester",
            role=UserRole.requester,
            hashed_password=hash_password(PASSWORD),
        )
        approver = User(
            email=APPROVER_EMAIL,
            full_name="Approver",
            role=UserRole.approver,
            hashed_password=hash_password(PASSWORD),
        )
        material = Material(
            name="Цемент", unit="мешок", category="Вяжущие", base_price=Decimal("450.00")
        )
        supplier = Supplier(name="СтройБаза", inn="7701234567")
        db.add_all([requester, approver, material, supplier])
        await db.commit()
        return {
            "requester_id": requester.id,
            "approver_id": approver.id,
            "material_id": material.id,
            "supplier_id": supplier.id,
        }


@pytest_asyncio.fixture
async def client(sessionmaker_, seed) -> AsyncGenerator[AsyncClient, None]:
    async def _get_db():
        async with sessionmaker_() as db:
            yield db

    app.dependency_overrides[get_db] = _get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def _login(client: AsyncClient, email: str) -> dict[str, str]:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest_asyncio.fixture
async def requester_headers(client) -> dict[str, str]:
    return await _login(client, REQUESTER_EMAIL)


@pytest_asyncio.fixture
async def approver_headers(client) -> dict[str, str]:
    return await _login(client, APPROVER_EMAIL)
