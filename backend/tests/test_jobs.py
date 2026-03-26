"""Tests for /api/jobs endpoints."""

import uuid
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.book_mention import BookMention
from app.models.video import Video


@pytest.mark.asyncio
async def test_create_job_requires_auth(client: AsyncClient):
    """POST /api/jobs without auth returns 401."""
    resp = await client.post(
        "/api/jobs",
        json={"urls": ["https://www.tiktok.com/@user/video/123"]},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_create_jobs_returns_pending_status(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    """POST /api/jobs creates Video rows and returns PENDING statuses."""
    with patch("app.workers.tasks.fetch_metadata.delay"):
        resp = await client.post(
            "/api/jobs",
            json={"urls": ["https://www.tiktok.com/@user/video/123456789"]},
            headers=auth_headers,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["status"] == "PENDING"
    assert "id" in data[0]
    assert data[0]["book_mentions"] == []


@pytest.mark.asyncio
async def test_create_multiple_jobs(client: AsyncClient, auth_headers: dict):
    """POST /api/jobs with multiple URLs creates multiple jobs."""
    urls = [
        "https://www.tiktok.com/@user/video/111",
        "https://www.tiktok.com/@user/video/222",
    ]
    with patch("app.workers.tasks.fetch_metadata.delay"):
        resp = await client.post("/api/jobs", json={"urls": urls}, headers=auth_headers)

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2


@pytest.mark.asyncio
async def test_get_job_not_found(client: AsyncClient, auth_headers: dict):
    """GET /api/jobs/{id} with unknown ID returns 404."""
    random_id = uuid.uuid4()
    resp = await client.get(f"/api/jobs/{random_id}", headers=auth_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_job_wrong_user_returns_404(
    client: AsyncClient, db_session: AsyncSession
):
    """A user cannot access another user's job."""
    # Create a second user
    email2 = f"other_{uuid.uuid4().hex[:8]}@example.com"
    password2 = "OtherPass123!"
    await client.post("/auth/register", json={"email": email2, "password": password2})
    login_resp = await client.post(
        "/auth/jwt/login",
        data={"username": email2, "password": password2},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    other_token = login_resp.json()["access_token"]
    other_headers = {"Authorization": f"Bearer {other_token}"}

    # First user creates a job
    email1 = f"owner_{uuid.uuid4().hex[:8]}@example.com"
    password1 = "OwnerPass123!"
    await client.post("/auth/register", json={"email": email1, "password": password1})
    login_resp1 = await client.post(
        "/auth/jwt/login",
        data={"username": email1, "password": password1},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    owner_token = login_resp1.json()["access_token"]
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    with patch("app.workers.tasks.fetch_metadata.delay"):
        create_resp = await client.post(
            "/api/jobs",
            json={"urls": ["https://www.tiktok.com/@user/video/999"]},
            headers=owner_headers,
        )
    job_id = create_resp.json()[0]["id"]

    # Second user tries to access first user's job
    resp = await client.get(f"/api/jobs/{job_id}", headers=other_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_job_returns_book_mentions(
    client: AsyncClient, auth_headers: dict, db_session: AsyncSession
):
    """GET /api/jobs/{id} includes book_mentions when job is COMPLETE."""
    with patch("app.workers.tasks.fetch_metadata.delay"):
        create_resp = await client.post(
            "/api/jobs",
            json={"urls": ["https://www.tiktok.com/@user/video/777"]},
            headers=auth_headers,
        )
    job_id = create_resp.json()[0]["id"]

    # Manually update the video to COMPLETE and add a book mention
    from sqlmodel import select

    result = await db_session.exec(select(Video).where(Video.id == uuid.UUID(job_id)))
    video = result.first()
    assert video is not None

    video.job_status = "COMPLETE"
    db_session.add(video)

    mention = BookMention(
        video_id=video.id,
        title="The Midnight Library",
        author="Matt Haig",
        sentiment="RECOMMENDED",
        evidence="The creator loved this book",
        source_type="TRANSCRIPT",
    )
    db_session.add(mention)
    await db_session.commit()

    resp = await client.get(f"/api/jobs/{job_id}", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "COMPLETE"
    assert len(data["book_mentions"]) == 1
    assert data["book_mentions"][0]["title"] == "The Midnight Library"


@pytest.mark.asyncio
async def test_get_job_requires_auth(client: AsyncClient):
    """GET /api/jobs/{id} without auth returns 401."""
    resp = await client.get(f"/api/jobs/{uuid.uuid4()}")
    assert resp.status_code == 401
