"""Tests for /api/reading-list endpoints."""

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_reading_list_requires_auth(client: AsyncClient):
    """GET /api/reading-list without auth returns 401."""
    resp = await client.get("/api/reading-list")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_add_to_reading_list(client: AsyncClient, auth_headers: dict):
    """POST /api/reading-list adds a book and returns 201."""
    resp = await client.post(
        "/api/reading-list",
        json={"book_title": "The Midnight Library", "book_author": "Matt Haig"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["book_title"] == "The Midnight Library"
    assert data["book_author"] == "Matt Haig"
    assert "id" in data
    assert "added_at" in data


@pytest.mark.asyncio
async def test_get_reading_list(client: AsyncClient, auth_headers: dict):
    """GET /api/reading-list returns all added books."""
    await client.post(
        "/api/reading-list",
        json={"book_title": "Book One"},
        headers=auth_headers,
    )
    await client.post(
        "/api/reading-list",
        json={"book_title": "Book Two"},
        headers=auth_headers,
    )

    resp = await client.get("/api/reading-list", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    titles = {item["book_title"] for item in data}
    assert "Book One" in titles
    assert "Book Two" in titles


@pytest.mark.asyncio
async def test_delete_reading_list_item(client: AsyncClient, auth_headers: dict):
    """DELETE /api/reading-list/{id} removes the item."""
    add_resp = await client.post(
        "/api/reading-list",
        json={"book_title": "To Delete"},
        headers=auth_headers,
    )
    item_id = add_resp.json()["id"]

    del_resp = await client.delete(f"/api/reading-list/{item_id}", headers=auth_headers)
    assert del_resp.status_code == 204

    # Verify it's gone
    list_resp = await client.get("/api/reading-list", headers=auth_headers)
    titles = [i["book_title"] for i in list_resp.json()]
    assert "To Delete" not in titles


@pytest.mark.asyncio
async def test_delete_nonexistent_item_returns_404(client: AsyncClient, auth_headers: dict):
    """DELETE /api/reading-list/{id} with unknown ID returns 404."""
    resp = await client.delete(f"/api/reading-list/{uuid.uuid4()}", headers=auth_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_duplicate_book_returns_409(client: AsyncClient, auth_headers: dict):
    """Adding the same book title twice returns 409."""
    payload = {"book_title": "Duplicate Book"}
    first = await client.post("/api/reading-list", json=payload, headers=auth_headers)
    assert first.status_code == 201

    second = await client.post("/api/reading-list", json=payload, headers=auth_headers)
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_delete_other_users_item_returns_404(client: AsyncClient, auth_headers: dict):
    """A user cannot delete another user's reading list item."""
    # User 1 adds a book
    add_resp = await client.post(
        "/api/reading-list",
        json={"book_title": "Owned by User1"},
        headers=auth_headers,
    )
    item_id = add_resp.json()["id"]

    # Register and login as user 2
    email2 = f"user2_{uuid.uuid4().hex[:8]}@example.com"
    await client.post("/auth/register", json={"email": email2, "password": "Pass123!"})
    login = await client.post(
        "/auth/jwt/login",
        data={"username": email2, "password": "Pass123!"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await client.delete(f"/api/reading-list/{item_id}", headers=other_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_reading_list_contains_all_added_items(client: AsyncClient, auth_headers: dict):
    """GET /api/reading-list returns all items that were added."""
    for title in ["First", "Second", "Third"]:
        await client.post(
            "/api/reading-list",
            json={"book_title": title},
            headers=auth_headers,
        )

    resp = await client.get("/api/reading-list", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    titles = {item["book_title"] for item in data}
    assert "First" in titles
    assert "Second" in titles
    assert "Third" in titles
