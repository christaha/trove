import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth import current_active_user
from app.database import get_session
from app.models.book_mention import BookMention
from app.models.user import User
from app.models.video import Video
from app.schemas.books import BookMentionSchema
from app.schemas.jobs import JobCreate, JobStatus

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("", response_model=list[JobStatus])
async def create_jobs(
    payload: JobCreate,
    user: Annotated[User, Depends(current_active_user)],
    session: AsyncSession = Depends(get_session),
):
    from app.workers.tasks import fetch_metadata  # avoid circular import at module load

    results = []
    for url in payload.urls:
        video = Video(
            user_id=user.id,
            tiktok_url=str(url),
            job_status="PENDING",
        )
        session.add(video)
        await session.commit()
        await session.refresh(video)

        fetch_metadata.delay(str(video.id))

        results.append(
            JobStatus(
                id=video.id,
                status="PENDING",
                book_mentions=[],
                error=None,
            )
        )

    return results


@router.get("/{job_id}", response_model=JobStatus)
async def get_job(
    job_id: uuid.UUID,
    user: Annotated[User, Depends(current_active_user)],
    session: AsyncSession = Depends(get_session),
):
    result = await session.exec(
        select(Video).where(Video.id == job_id, Video.user_id == user.id)
    )
    video = result.first()

    if not video:
        raise HTTPException(status_code=404, detail="Job not found")

    mentions_result = await session.exec(
        select(BookMention).where(BookMention.video_id == video.id)
    )
    mentions = mentions_result.all()

    return JobStatus(
        id=video.id,
        status=video.job_status,  # type: ignore[arg-type]
        book_mentions=[BookMentionSchema.model_validate(m) for m in mentions],
        error=video.job_error,
    )
