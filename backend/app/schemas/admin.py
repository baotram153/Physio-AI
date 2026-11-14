"""Pydantic v2 request/response models for admin user/clinic management
(plan §6.3 — full admin UI is task 10; these are the task-4 management
endpoints)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import UserRole


class AdminUserCreateRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)
    name: str = Field(min_length=1, max_length=200)
    role: UserRole
    clinic_id: uuid.UUID | None = None

    @field_validator("role")
    @classmethod
    def _reject_patient_role(cls, value: UserRole) -> UserRole:
        # Patients are created exclusively via the invitation flow — an admin
        # cannot mint a patient account without the single-use token handshake.
        if value == UserRole.PATIENT:
            raise ValueError("patients are created via the invitation flow")
        return value


class ClinicCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    timezone: str = Field(default="UTC", max_length=64)


class ClinicPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    timezone: str
    created_at: datetime
