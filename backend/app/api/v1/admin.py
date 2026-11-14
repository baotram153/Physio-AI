"""Admin user + clinic management routes (plan §6.3).

Task-4 scope: list users, create staff users, list/create clinics. The full
admin portal (task 10) builds on these. Patients are NEVER created here —
they exist only via the invitation handshake (schemas enforce it).
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import require_role
from app.core.security import hash_password
from app.db.session import get_session
from app.models import Clinic, ClinicMember, User
from app.models.enums import UserRole
from app.schemas.admin import AdminUserCreateRequest, ClinicCreateRequest, ClinicPublic
from app.schemas.auth import UserPublic

admin_router = APIRouter(
    prefix="/admin/users",
    tags=["admin"],
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)
clinics_router = APIRouter(
    prefix="/clinics",
    tags=["admin"],
    dependencies=[Depends(require_role(UserRole.ADMIN))],
)


@admin_router.get("", response_model=list[UserPublic])
async def list_users(
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> list[User]:
    rows = await session.scalars(select(User).order_by(User.created_at))
    return list(rows)


@admin_router.post("", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: AdminUserCreateRequest,
    request: Request,
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> User:
    existing = await session.scalar(
        select(User).where(User.email == str(payload.email))
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )
    user = User(
        email=str(payload.email),
        password_hash=hash_password(payload.password),
        role=payload.role,
        name=payload.name,
    )
    session.add(user)
    if payload.clinic_id is not None:
        clinic = await session.get(Clinic, payload.clinic_id)
        if clinic is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Clinic not found"
            )
        session.add(
            ClinicMember(clinic_id=clinic.id, user_id=user.id)
        )
    await session.flush()
    await record_audit(
        session,
        action="CREATE_USER",
        actor_id=_admin.id,
        actor_role=_admin.role,
        target_type="user",
        target_id=user.id,
        payload={"role": payload.role.value},
        request=request,
        salt=get_settings().session_secret,
    )
    return user


@clinics_router.get("", response_model=list[ClinicPublic])
async def list_clinics(
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> list[Clinic]:
    rows = await session.scalars(select(Clinic).order_by(Clinic.created_at))
    return list(rows)


@clinics_router.post("", response_model=ClinicPublic, status_code=status.HTTP_201_CREATED)
async def create_clinic(
    payload: ClinicCreateRequest,
    request: Request,
    admin: User = Depends(require_role(UserRole.ADMIN)),
    session: AsyncSession = Depends(get_session),
) -> Clinic:
    existing = await session.scalar(select(Clinic).where(Clinic.name == payload.name))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Clinic name already taken"
        )
    clinic = Clinic(name=payload.name, timezone=payload.timezone)
    session.add(clinic)
    await session.flush()
    # The creating admin becomes the clinic's owner.
    session.add(ClinicMember(clinic_id=clinic.id, user_id=admin.id))
    await record_audit(
        session,
        action="CREATE_CLINIC",
        actor_id=admin.id,
        actor_role=admin.role,
        target_type="clinic",
        target_id=clinic.id,
        request=request,
        salt=get_settings().session_secret,
    )
    return clinic
