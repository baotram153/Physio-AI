"""Consent routes (plan §6.2 onboarding step 2, §7).

Wires ConsentRecord: versioned policy acceptance with IP/UA hashes. Used by
the onboarding wizard (task 5); any authenticated user can accept.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.security import hash_ip, hash_user_agent
from app.db.session import get_session
from app.models import ConsentRecord, User
from app.models.enums import UserRole
from app.schemas.consent import ConsentAcceptRequest, ConsentPublic

router = APIRouter(
    prefix="/consent",
    tags=["consent"],
    dependencies=[Depends(get_current_user)],
)

_ALL_ROLES = tuple(UserRole)


@router.post("", response_model=ConsentPublic, status_code=status.HTTP_201_CREATED)
async def accept_consent(
    payload: ConsentAcceptRequest,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ConsentRecord:
    salt = get_settings().session_secret
    ip_hash = (
        hash_ip(request.client.host, salt) if request.client is not None else None
    )
    user_agent = request.headers.get("user-agent")
    ua_hash = hash_user_agent(user_agent, salt) if user_agent else None
    record = ConsentRecord(
        user_id=user.id,
        policy_version=payload.policy_version,
        ip_hash=ip_hash,
        user_agent_hash=ua_hash,
    )
    session.add(record)
    await session.flush()
    await record_audit(
        session,
        action="ACCEPT_POLICY",
        actor_id=user.id,
        actor_role=user.role,
        target_type="consent_record",
        target_id=record.id,
        payload={"policyVersion": payload.policy_version},
        request=request,
        salt=salt,
    )
    return record


@router.get("/latest", response_model=ConsentPublic)
async def latest_consent(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ConsentRecord:
    record = await session.scalar(
        select(ConsentRecord)
        .where(ConsentRecord.user_id == user.id)
        .order_by(ConsentRecord.accepted_at.desc())
        .limit(1)
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="No consent recorded"
        )
    return record
