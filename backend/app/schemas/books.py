import uuid
from typing import Literal, Optional

from pydantic import BaseModel


class BookMentionSchema(BaseModel):
    id: uuid.UUID
    video_id: uuid.UUID
    title: str
    author: Optional[str] = None
    sentiment: Literal["RECOMMENDED", "NOT_RECOMMENDED", "MENTIONED"]
    evidence: Optional[str] = None
    source_type: str

    model_config = {"from_attributes": True}
