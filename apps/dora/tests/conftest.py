import os
os.environ.setdefault("APP_ENV", "test")  # must be set before app.config is imported

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.session import Base
from app.dependencies import get_db
from app.main import app
from app.models.user import User
from app.models.rate_catalog import RateCatalog, Multiplier
from app.services.auth import create_access_token

# Use in-memory SQLite for tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine = create_async_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSession = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db():
    async with TestSession() as session:
        yield session


@pytest.fixture
async def client(db):
    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


# ── Seed helpers ──────────────────────────────────────────────────────────────

@pytest.fixture
async def pm_user(db):
    user = User(email="pm@example.com", name="PM User", role="pm")
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@pytest.fixture
async def approver_user(db):
    user = User(email="approver@example.com", name="Approver User", role="approver")
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@pytest.fixture
async def admin_user(db):
    user = User(email="admin@example.com", name="Admin", role="admin")
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@pytest.fixture
async def rate_catalog(db):
    rates = [
        RateCatalog(role_name="Backend Engineer", seniority="mid", rate_idr=250_000),
        RateCatalog(role_name="Frontend Engineer", seniority="junior", rate_idr=140_000),
    ]
    for r in rates:
        db.add(r)
    await db.commit()
    return rates


@pytest.fixture
async def multiplier(db):
    m = Multiplier(name="Rush Delivery", factor=0.20, description="20% rush fee")
    db.add(m)
    await db.commit()
    await db.refresh(m)
    return m


def auth_headers(user: User) -> dict:
    token = create_access_token(user.id, user.email, user.role)
    return {"Authorization": f"Bearer {token}"}
