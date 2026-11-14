"""Patient invitation routes (plan §3, §6.3, §7).

Two routers in this module:

- `manage_router` — clinic-scoped management (create/list/get/resend). Role-gated
  at BOTH the router and each endpoint (defense in depth), plus a clinic
  membership check so clinicians can only invite within their clinic.
- `public_router` — unauthenticated token endpoints used by the
  `/invite/[token]` page: status lookup + consume (sets the patient's
  password, links their user account, and starts a session).
"""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth import set_session_cookies
from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import require_role, session_expiry
from app.core.security import (
    generate_session_token,
    hash_invitation_token,
    hash_ip,
    hash_password,
    hash_session_token,
    hash_user_agent,
)
from app.db.session import get_session
from app.models import Clinic, ClinicMember, Patient, PatientInvitation, Session, User
from app.models.enums import OnboardingStatus, UserRole
from app.schemas.auth import UserPublic
from app.schemas.invitation import (
    InvitationConsumeRequest,
    InvitationConsumeResponse,
    InvitationCreateRequest,
    InvitationPublic,
    InvitationTokenStatus,
    InvitationWithLink,
)
from app.services.invitations import (
    InvitationNotValidError,
    build_invitation_link,
    invitation_expiry,
    new_invitation_token,
    validate_invitation,
)

manage_router = APIRouter(
    prefix="/invitations",
    tags=["invitations"],
    # Router-level role gate (defense in depth)…
    dependencies=[Depends(require_role(UserRole.ADMIN, UserRole.CLINICIAN))],
)
public_router = APIRouter(prefix="/invitations", tags=["invitations"])

_INVITATION_MANAGERS = (UserRole.ADMIN, UserRole.CLINICIAN)


def _now() -> datetime:
    return datetime.now(UTC)


def _ua_hash(request: Request) -> str | None:
    user_agent = request.headers.get("user-agent")
    if not user_agent:
        return None
    return hash_user_agent(user_agent, get_settings().session_secret)


def _ip_hash(request: Request) -> str | None:
    if request.client is None:
        return None
    return hash_ip(request.client.host, get_settings().session_secret)


async def _caller_clinic_ids(session: AsyncSession, user: User) -> list[uuid.UUID]:
    rows = await session.scalars(
        select(ClinicMember.clinic_id).where(ClinicMember.user_id == user.id)
    )
    return list(rows)


async def _resolve_clinic(
    session: AsyncSession, user: User, clinic_id: uuid.UUID | None
) -> Clinic:
    """The clinic the invitation will be issued in: the explicit clinic_id if
    given, else the caller's single membership. Membership is mandatory —
    issuing invitations is a clinic act, not a global one."""
    memberships = await _caller_clinic_ids(session, user)
    target: uuid.UUID | None = None
    if clinic_id is not None:
        target = clinic_id
    elif len(memberships) == 1:
        target = memberships[0]
    if target is None or target not in memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Caller is not a member of the target clinic",
        )
    clinic = await session.get(Clinic, target)
    if clinic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Clinic not found"
        )
    return clinic


@manage_router.post(
    "",
    response_model=InvitationWithLink,
    status_code=status.HTTP_201_CREATED,
)
async def create_invitation(
    payload: InvitationCreateRequest,
    request: Request,
    # …and the endpoint-level gate on top of it.
    user: User = Depends(require_role(*_INVITATION_MANAGERS)),
    session: AsyncSession = Depends(get_session),
) -> InvitationWithLink:
    clinic = await _resolve_clinic(session, user, payload.clinic_id)

    existing_user = await session.scalar(
        select(User).where(User.email == str(payload.patient_email))
    )
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    # Flow step 1: the clinic creates the patient record and (optionally)
    # assigns the treating clinician up front.
    patient = Patient(
        clinic_id=clinic.id,
        assigned_clinician_id=payload.assigned_clinician_id,
        onboarding_status=OnboardingStatus.PENDING,
        timezone=clinic.timezone,
    )
    session.add(patient)
    await session.flush()

    token, token_hash = new_invitation_token()
    invitation = PatientInvitation(
        token_hash=token_hash,
        clinic_id=clinic.id,
        created_by_clinician_id=user.id,
        patient_id=patient.id,
        patient_name=payload.patient_name,
        patient_email=str(payload.patient_email),
        assigned_clinician_id=payload.assigned_clinician_id,
        expires_at=invitation_expiry(),
    )
    session.add(invitation)
    await session.flush()
    await record_audit(
        session,
        action="INVITE_PATIENT",
        actor_id=user.id,
        actor_role=user.role,
        target_type="patient_invitation",
        target_id=invitation.id,
        payload={"patientId": str(patient.id), "clinicId": str(clinic.id)},
        request=request,
        salt=get_settings().session_secret,
    )
    return InvitationWithLink(
        **InvitationPublic.model_validate(invitation).model_dump(),
        link=build_invitation_link(get_settings().public_app_url, token),
    )


@manage_router.get("", response_model=list[InvitationPublic])
async def list_invitations(
    user: User = Depends(require_role(*_INVITATION_MANAGERS)),
    session: AsyncSession = Depends(get_session),
) -> list[PatientInvitation]:
    clinic_ids = await _caller_clinic_ids(session, user)
    if not clinic_ids:
        return []
    rows = await session.scalars(
        select(PatientInvitation)
        .where(PatientInvitation.clinic_id.in_(clinic_ids))
        .order_by(PatientInvitation.created_at.desc())
    )
    return list(rows)


async def _get_managed_invitation(
    invitation_id: uuid.UUID,
    user: User,
    session: AsyncSession,
) -> PatientInvitation:
    invitation = await session.get(PatientInvitation, invitation_id)
    if invitation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found"
        )
    clinic_ids = await _caller_clinic_ids(session, user)
    if invitation.clinic_id not in clinic_ids:
        # Cross-clinic access is a flat 403 (RBAC scope, plan §6.3).
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return invitation


@manage_router.get("/{invitation_id}", response_model=InvitationPublic)
async def get_invitation(
    invitation_id: uuid.UUID,
    user: User = Depends(require_role(*_INVITATION_MANAGERS)),
    session: AsyncSession = Depends(get_session),
) -> PatientInvitation:
    return await _get_managed_invitation(invitation_id, user, session)


@manage_router.post("/{invitation_id}/resend", response_model=InvitationWithLink)
async def resend_invitation(
    invitation_id: uuid.UUID,
    request: Request,
    user: User = Depends(require_role(*_INVITATION_MANAGERS)),
    session: AsyncSession = Depends(get_session),
) -> InvitationWithLink:
    invitation = await _get_managed_invitation(invitation_id, user, session)
    if invitation.consumed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Invitation was already used",
        )
    token, token_hash = new_invitation_token()
    invitation.token_hash = token_hash
    invitation.expires_at = invitation_expiry()
    await record_audit(
        session,
        action="RESEND_INVITATION",
        actor_id=user.id,
        actor_role=user.role,
        target_type="patient_invitation",
        target_id=invitation.id,
        request=request,
        salt=get_settings().session_secret,
    )
    return InvitationWithLink(
        **InvitationPublic.model_validate(invitation).model_dump(),
        link=build_invitation_link(get_settings().public_app_url, token),
    )


# --- Public (unauthenticated) token endpoints --------------------------------


async def _find_by_token(
    session: AsyncSession, token: str
) -> PatientInvitation | None:
    return await session.scalar(
        select(PatientInvitation).where(
            PatientInvitation.token_hash == hash_invitation_token(token)
        )
    )


def _token_status(invitation: PatientInvitation | None) -> InvitationTokenStatus:
    if invitation is None:
        return InvitationTokenStatus(status="not_found")
    if invitation.consumed_at is not None:
        return InvitationTokenStatus(
            status="already_used", patient_name=invitation.patient_name
        )
    if invitation.expires_at <= _now():
        return InvitationTokenStatus(
            status="expired", patient_name=invitation.patient_name
        )
    return InvitationTokenStatus(status="valid", patient_name=invitation.patient_name)


@public_router.get("/by-token/{token}", response_model=InvitationTokenStatus)
async def invitation_status(
    token: str, session: AsyncSession = Depends(get_session)
) -> InvitationTokenStatus:
    return _token_status(await _find_by_token(session, token))


@public_router.post("/consume", response_model=InvitationConsumeResponse)
async def consume_invitation(
    payload: InvitationConsumeRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> InvitationConsumeResponse:
    invitation = await _find_by_token(session, payload.token)
    if invitation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="not_found"
        )
    try:
        validate_invitation(
            token_hash_exists=True,
            expires_at=invitation.expires_at,
            consumed_at=invitation.consumed_at,
            now=_now(),
        )
    except InvitationNotValidError as exc:
        status_code = {
            "not_found": status.HTTP_404_NOT_FOUND,
            "already_used": status.HTTP_409_CONFLICT,
            "expired": status.HTTP_410_GONE,
        }[exc.reason]
        # Known invitation, unusable token — audited (plan §7).
        await record_audit(
            session,
            action="INVITATION_CONSUME_FAILED",
            target_type="patient_invitation",
            target_id=invitation.id,
            payload={"reason": exc.reason},
            request=request,
            salt=get_settings().session_secret,
        )
        raise HTTPException(status_code=status_code, detail=exc.reason) from exc

    if invitation.patient_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="already_used"
        )
    patient = await session.get(Patient, invitation.patient_id)
    if patient is None or patient.user_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="already_used"
        )

    user = User(
        email=invitation.patient_email,
        password_hash=hash_password(payload.password),
        role=UserRole.PATIENT,
        name=invitation.patient_name,
    )
    session.add(user)
    await session.flush()

    patient.user_id = user.id
    patient.onboarding_status = OnboardingStatus.IN_PROGRESS
    invitation.consumed_at = _now()

    token = generate_session_token()
    session.add(
        Session(
            user_id=user.id,
            token_hash=hash_session_token(token),
            expires_at=session_expiry(),
            ip_hash=_ip_hash(request),
            user_agent_hash=_ua_hash(request),
        )
    )
    await record_audit(
        session,
        action="CONSUME_INVITATION",
        actor_id=user.id,
        actor_role=user.role,
        target_type="patient_invitation",
        target_id=invitation.id,
        payload={"patientId": str(patient.id)},
        request=request,
        salt=get_settings().session_secret,
    )
    set_session_cookies(response, token, user.role)
    return InvitationConsumeResponse(user=UserPublic.model_validate(user))
