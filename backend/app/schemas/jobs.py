import uuid
from typing import Literal, Optional

from pydantic import BaseModel, HttpUrl

from app.schemas.books import BookMentionSchema


class JobCreate(BaseModel):
    urls: list[HttpUrl]


class JobStatus(BaseModel):
    id: uuid.UUID
    status: Literal["PENDING", "TRANSCRIBING", "ANALYZING", "COMPLETE", "FAILED"]
    book_mentions: list[BookMentionSchema] = []
    error: Optional[str] = None
