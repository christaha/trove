import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, func
from sqlmodel import Field, SQLModel


class BookMention(SQLModel, table=True):
    __tablename__ = "book_mentions"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True, nullable=False)
    video_id: uuid.UUID = Field(foreign_key="videos.id", nullable=False, index=True)
    title: str = Field(nullable=False)
    author: Optional[str] = Field(default=None)
    sentiment: str = Field(nullable=False)  # RECOMMENDED | NOT_RECOMMENDED | MENTIONED
    evidence: Optional[str] = Field(default=None)
    source_type: str = Field(nullable=False)  # TRANSCRIPT | OCR_IMAGE
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
