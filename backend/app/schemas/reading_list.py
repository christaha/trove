import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ReadingListItemSchema(BaseModel):
    id: uuid.UUID
    book_title: str
    book_author: Optional[str] = None
    source_video_id: Optional[uuid.UUID] = None
    added_at: datetime

    model_config = {"from_attributes": True}


class ReadingListItemCreate(BaseModel):
    book_title: str
    book_author: Optional[str] = None
    source_video_id: Optional[uuid.UUID] = None
