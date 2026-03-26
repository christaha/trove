from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth import current_active_user
from app.database import get_session
from app.models.book_mention import BookMention
from app.models.user import User
from app.models.video import Video
from app.schemas.books import BookMentionSchema

router = APIRouter(prefix="/api/books", tags=["books"])


@router.get("", response_model=list[BookMentionSchema])
async def list_books(
    user: Annotated[User, Depends(current_active_user)],
    session: AsyncSession = Depends(get_session),
    sentiment: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
):
    # Get all videos for the user
    videos_result = await session.exec(select(Video).where(Video.user_id == user.id))
    video_ids = [v.id for v in videos_result.all()]

    if not video_ids:
        return []

    stmt = select(BookMention).where(BookMention.video_id.in_(video_ids))  # type: ignore[attr-defined]

    if sentiment:
        stmt = stmt.where(BookMention.sentiment == sentiment.upper())

    result = await session.exec(stmt)
    mentions = result.all()

    if q:
        q_lower = q.lower()
        mentions = [m for m in mentions if q_lower in m.title.lower()]

    return [BookMentionSchema.model_validate(m) for m in mentions]
