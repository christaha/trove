"""Tests for /api/books endpoint."""

import uuid
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.book_mention import BookMention
from app.models.video import Video


async def _create_video_with_books(
    client: AsyncClient,
    auth_headers: dict,
    db_session: AsyncSession,
    books: list[dict],
) -> str:
    """Helper: create a job and inject book mentions directly."""
    with patch("app.workers.tasks.fetch_metadata.delay"):
        resp = await client.post(
            "/api/jobs",
            json={"urls": [f"https://www.tiktok.com/@user/video/{uuid.uuid4().hex[:8]}"]},
            headers=auth_headers,
        )
    job_id = resp.json()[0]["id"]

    from sqlmodel import select

    result = await db_session.exec(select(Video).where(Video.id == uuid.UUID(job_id)))
    video = result.first()
    video.job_status = "COMPLETE"
    db_session.add(video)

    for book in books:
        mention = BookMention(
            video_id=video.id,
            title=book["title"],
            author=book.get("author"),
            sentiment=book["sentiment"],
            evidence=book.get("evidence", ""),
            source_type="TRANSCRIPT",
        )
        db_session.add(mention)

    await db_session.commit()
    return job_id


@pytest.mark.asyncio
async def test_books_requires_auth(client: AsyncClient):
    """GET /api/books without auth returns 401."""
    resp = await client.get("/api/books")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_books_returns_all_user_books(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    """GET /api/books returns all book mentions for the user."""
    books = [
        {"title": "Book A", "sentiment": "RECOMMENDED"},
        {"title": "Book B", "sentiment": "MENTIONED"},
    ]
    await _create_video_with_books(client, auth_headers, db_session, books)

    resp = await client.get("/api/books", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    titles = {b["title"] for b in data}
    assert "Book A" in titles
    assert "Book B" in titles


@pytest.mark.asyncio
async def test_books_filter_by_sentiment(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    """GET /api/books?sentiment=RECOMMENDED only returns recommended books."""
    books = [
        {"title": "Loved It", "sentiment": "RECOMMENDED"},
        {"title": "Hated It", "sentiment": "NOT_RECOMMENDED"},
        {"title": "Just Read", "sentiment": "MENTIONED"},
    ]
    await _create_video_with_books(client, auth_headers, db_session, books)

    resp = await client.get("/api/books?sentiment=RECOMMENDED", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert all(b["sentiment"] == "RECOMMENDED" for b in data)
    assert any(b["title"] == "Loved It" for b in data)


@pytest.mark.asyncio
async def test_books_search_by_title(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    """GET /api/books?q=midnight filters by title substring."""
    books = [
        {"title": "The Midnight Library", "sentiment": "RECOMMENDED"},
        {"title": "Project Hail Mary", "sentiment": "RECOMMENDED"},
    ]
    await _create_video_with_books(client, auth_headers, db_session, books)

    resp = await client.get("/api/books?q=midnight", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert all("midnight" in b["title"].lower() for b in data)


@pytest.mark.asyncio
async def test_books_empty_when_no_videos(client: AsyncClient, auth_headers: dict):
    """GET /api/books returns empty list when user has no videos."""
    resp = await client.get("/api/books", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_books_isolation_between_users(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    """Books from one user's videos are not visible to another user."""
    books = [{"title": "Private Book", "sentiment": "RECOMMENDED"}]
    await _create_video_with_books(client, auth_headers, db_session, books)

    # Register second user
    email2 = f"other_{uuid.uuid4().hex[:8]}@example.com"
    await client.post("/auth/register", json={"email": email2, "password": "OtherPass123!"})
    login = await client.post(
        "/auth/jwt/login",
        data={"username": email2, "password": "OtherPass123!"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await client.get("/api/books", headers=other_headers)
    assert resp.status_code == 200
    titles = [b["title"] for b in resp.json()]
    assert "Private Book" not in titles
