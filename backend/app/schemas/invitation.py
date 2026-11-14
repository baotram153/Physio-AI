"""Pydantic v2 request/response models for patient invitations (plan §6.3)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.auth import UserPublic


class InvitationCreateRequest(BaseModel):
    patient_name: str = Field(min_length=1, max_length=200)
    patient_email: EmailStr
    assigned_clinician_id: uuid.UUID | None = None
    clinic_id: uuid.UUID | None = None


class InvitationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    clinic_id: uuid.UUID
    patient_id: uuid.UUID | None
    patient_name: str
    patient_email: EmailStr
    assigned_clinician_id: uuid.UUID | None
    created_by_clinician_id: uuid.UUID
    expires_at: datetime
    consumed_at: datetime | None
    created_at: datetime


class InvitationWithLink(InvitationPublic):
    link: str


class InvitationTokenStatus(BaseModel):
    """Public (unauthenticated) view for the /invite/[token] page — deliberately
    minimal: no email, no clinic, no actor IDs."""


    status: str = Field(pattern="^(valid|expired|already_used|not_found)$")
    patient_name: str | None = None


class InvitationConsumeRequest(BaseModel):
    token: str = Field(min_length=16, max_length=128)
    password: str = Field(min_length=8, max_length=256)


class InvitationConsumeResponse(BaseModel):
    user: UserPublic
