import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth import current_active_user
from app.database import get_session
from app.models.reading_list_item import ReadingListItem
from app.models.user import User
from app.schemas.reading_list import ReadingListItemCreate, ReadingListItemSchema

router = APIRouter(prefix="/api/reading-list", tags=["reading-list"])


@router.post("", response_model=ReadingListItemSchema, status_code=201)
async def add_to_reading_list(
    payload: ReadingListItemCreate,
    user: Annotated[User, Depends(current_active_user)],
    session: AsyncSession = Depends(get_session),
):
    item = ReadingListItem(
        user_id=user.id,
        book_title=payload.book_title,
        book_author=payload.book_author,
        source_video_id=payload.source_video_id,
    )
    session.add(item)
    try:
        await session.commit()
        await session.refresh(item)
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Book already in reading list")

    return ReadingListItemSchema.model_validate(item)


@router.get("", response_model=list[ReadingListItemSchema])
async def get_reading_list(
    user: Annotated[User, Depends(current_active_user)],
    session: AsyncSession = Depends(get_session),
):
    result = await session.exec(
        select(ReadingListItem)
        .where(ReadingListItem.user_id == user.id)
        .order_by(ReadingListItem.added_at.desc())  # type: ignore[union-attr]
    )
    items = result.all()
    return [ReadingListItemSchema.model_validate(i) for i in items]


@router.delete("/{book_id}", status_code=204)
async def remove_from_reading_list(
    book_id: uuid.UUID,
    user: Annotated[User, Depends(current_active_user)],
    session: AsyncSession = Depends(get_session),
):
    result = await session.exec(
        select(ReadingListItem).where(
            ReadingListItem.id == book_id,
            ReadingListItem.user_id == user.id,
        )
    )
    item = result.first()

    if not item:
        raise HTTPException(status_code=404, detail="Reading list item not found")

    await session.delete(item)
    await session.commit()
