"""
Pytest fixtures for Trove backend tests.
"""

import os
import uuid
from collections.abc import AsyncGenerator
from typing import Any

import pytest
import pytest_asyncio

# Override settings before any app imports
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_trove.db"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["ANTHROPIC_API_KEY"] = "test-key"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing-only-32chars"
os.environ["WHISPER_MODEL"] = "tiny"

from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402
from sqlmodel.ext.asyncio.session import AsyncSession  # noqa: E402

TEST_DB_URL = "sqlite+aiosqlite:///./test_trove.db"

test_engine = create_async_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
)


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a clean database for each test."""
    # Import all models so metadata is populated
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """HTTP test client with database dependency overridden."""
    from app.database import get_session
    from app.main import app

    async def override_get_session():
        yield db_session

    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def registered_user(client: AsyncClient) -> dict[str, Any]:
    """Register a test user and return their credentials."""
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    password = "TestPassword123!"

    resp = await client.post(
        "/auth/register",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    return {"email": email, "password": password, "user": resp.json()}


@pytest_asyncio.fixture(scope="function")
async def auth_headers(client: AsyncClient, registered_user: dict[str, Any]) -> dict[str, str]:
    """Login and return Authorization headers."""
    resp = await client.post(
        "/auth/jwt/login",
        data={
            "username": registered_user["email"],
            "password": registered_user["password"],
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
