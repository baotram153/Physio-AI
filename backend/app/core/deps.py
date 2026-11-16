"""FastAPI dependencies for authentication and RBAC (plan §7).

`require_role` is the authoritative check on every endpoint. Defense in depth:
routers declare a router-level role dependency AND each endpoint declares its
own — a mis-mounted router cannot silently widen access.
"""

import uuid
from collections.abc import Callable, Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_session_token
from app.db.session import get_session
from app.models import ClinicMember, Session, User
from app.models.enums import UserRole
from app.services.rbac.policy import ForbiddenRoleError, ensure_role_allowed

SESSION_COOKIE = "physio_session"
# Non-sensitive mirror of the role for the Next.js middleware route-group
# guard. Readable by design — the API never trusts it for authorization.
ROLE_COOKIE = "physio_role"
SESSION_TTL = timedelta(days=14)


def session_expiry() -> datetime:
    return datetime.now(UTC) + SESSION_TTL


async def get_current_session(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Session:
    """Resolve the httpOnly session cookie to a live Session row, or 401."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    token_hash = hash_session_token(token)
    row = await session.scalar(select(Session).where(Session.token_hash == token_hash))
    if row is None or row.expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return row


async def get_current_user(
    session_row: Session = Depends(get_current_session),
    session: AsyncSession = Depends(get_session),
) -> User:
    user = await session.get(User, session_row.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return user


def require_role(*roles: UserRole) -> Callable[[User], "Coroutine[Any, Any, User]"]:
    """Endpoint/router dependency enforcing that the caller's role is one of
    `roles`. Raises 403 (via the pure policy module) on mismatch."""

    async def dependency(user: User = Depends(get_current_user)) -> User:
        try:
            ensure_role_allowed(user.role, roles)
        except ForbiddenRoleError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc
        return user

    return dependency


async def caller_clinic_ids(session: AsyncSession, user: User) -> list[uuid.UUID]:
    """Clinic memberships of the caller — the clinic-scope RBAC check shared
    by the clinic-scoped endpoints (patients, jobs, ...)."""
    rows = await session.scalars(
        select(ClinicMember.clinic_id).where(ClinicMember.user_id == user.id)
    )
    return list(rows)
