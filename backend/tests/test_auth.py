"""Tests for authentication endpoints."""

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_and_login(client: AsyncClient):
    """User can register, then log in and access /users/me."""
    email = f"user_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePass123!"

    # Register
    resp = await client.post("/auth/register", json={"email": email, "password": password})
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == email
    assert data["is_active"] is True

    # Login
    resp = await client.post(
        "/auth/jwt/login",
        data={"username": email, "password": password},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    assert token

    # Access protected endpoint
    resp = await client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    me = resp.json()
    assert me["email"] == email


@pytest.mark.asyncio
async def test_unauthenticated_returns_401(client: AsyncClient):
    """Accessing /users/me without a token returns 401."""
    resp = await client.get("/users/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient):
    """Registering with an existing email returns 400."""
    email = f"dup_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePass123!"

    resp = await client.post("/auth/register", json={"email": email, "password": password})
    assert resp.status_code == 201

    resp = await client.post("/auth/register", json={"email": email, "password": password})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, registered_user: dict):
    """Logging in with the wrong password returns 400."""
    resp = await client.post(
        "/auth/jwt/login",
        data={"username": registered_user["email"], "password": "WrongPassword!"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_user_is_verified_after_register(client: AsyncClient):
    """Newly registered users are immediately verified (no email confirmation)."""
    email = f"verify_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePass123!"

    resp = await client.post("/auth/register", json={"email": email, "password": password})
    assert resp.status_code == 201

    # Login should work immediately
    resp = await client.post(
        "/auth/jwt/login",
        data={"username": email, "password": password},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 200
