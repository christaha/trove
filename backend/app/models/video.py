import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, func
from sqlmodel import Field, SQLModel


class Video(SQLModel, table=True):
    __tablename__ = "videos"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True, nullable=False)
    user_id: uuid.UUID = Field(foreign_key="users.id", nullable=False, index=True)
    tiktok_url: str = Field(nullable=False)
    post_type: Optional[str] = Field(default=None)  # VIDEO | PHOTO
    title: Optional[str] = Field(default=None)
    author_name: Optional[str] = Field(default=None)
    thumbnail_url: Optional[str] = Field(default=None)
    transcript: Optional[str] = Field(default=None)
    job_status: str = Field(default="PENDING", nullable=False)
    job_error: Optional[str] = Field(default=None)
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
