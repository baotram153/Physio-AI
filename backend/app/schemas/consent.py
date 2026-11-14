"""Pydantic v2 request/response models for consent records (plan §6.2, §6.3)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConsentAcceptRequest(BaseModel):
    # Versioned policy text is referenced by ConsentRecord (plan §6.2).
    policy_version: str = Field(min_length=1, max_length=32)


class ConsentPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    policy_version: str
    accepted_at: datetime
