import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, UniqueConstraint, func
from sqlmodel import Field, SQLModel


class ReadingListItem(SQLModel, table=True):
    __tablename__ = "reading_list_items"

    __table_args__ = (UniqueConstraint("user_id", "book_title", name="uq_reading_list_user_book"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True, nullable=False)
    user_id: uuid.UUID = Field(foreign_key="users.id", nullable=False, index=True)
    book_title: str = Field(nullable=False)
    book_author: Optional[str] = Field(default=None)
    source_video_id: Optional[uuid.UUID] = Field(default=None, foreign_key="videos.id")
    added_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
