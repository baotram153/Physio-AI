"""Auth routes: login / logout / me (plan §6.3).

Backend session auth (plan §7): argon2 password verification, opaque hashed
session tokens in Postgres, httpOnly Secure SameSite=Lax cookie. Logout
deletes the Session row = instant revocation. Login is rate limited by the
Postgres-backed limiter.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import (
    ROLE_COOKIE,
    SESSION_COOKIE,
    SESSION_TTL,
    get_current_session,
    get_current_user,
    session_expiry,
)
from app.core.rate_limit import (
    clear_failed_attempts,
    is_rate_limited,
    login_rate_limit_key,
    record_failed_attempt,
)
from app.core.security import (
    generate_session_token,
    hash_ip,
    hash_password,
    hash_session_token,
    hash_user_agent,
    verify_password,
)
from app.db.session import get_session
from app.models import Session, User
from app.models.enums import UserRole
from app.schemas.auth import LoginRequest, LogoutResponse, UserPublic

router = APIRouter(prefix="/auth", tags=["auth"])

# Burned on a dummy hash for unknown emails so login timing does not reveal
# whether an account exists.
_DUMMY_HASH = hash_password("physio-ai-dummy-password")


def _cookie_secure() -> bool:
    return get_settings().environment != "dev"


def _request_hashes(request: Request) -> tuple[str | None, str | None]:
    salt = get_settings().session_secret
    ip_hash: str | None = None
    ua_hash: str | None = None
    if request.client is not None:
        ip_hash = hash_ip(request.client.host, salt)
    user_agent = request.headers.get("user-agent")
    if user_agent:
        ua_hash = hash_user_agent(user_agent, salt)
    return ip_hash, ua_hash


def set_session_cookies(response: Response, token: str, role: UserRole) -> None:
    max_age = int(SESSION_TTL.total_seconds())
    # The authoritative session cookie: opaque token, httpOnly, Secure
    # (outside dev), SameSite=Lax (plan §7).
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=max_age,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )
    # Non-authoritative role mirror for the Next.js middleware route-group
    # guard. The API never reads it for authorization.
    response.set_cookie(
        ROLE_COOKIE,
        role.value,
        max_age=max_age,
        httponly=False,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(ROLE_COOKIE, path="/")


@router.post("/login", response_model=UserPublic)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> User:
    ip_hash, ua_hash = _request_hashes(request)
    limit_key = login_rate_limit_key(payload.email, ip_hash)
    if await is_rate_limited(session, limit_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later.",
        )

    user = await session.scalar(select(User).where(User.email == str(payload.email)))
    stored_hash = user.password_hash if user is not None and user.password_hash else _DUMMY_HASH
    password_ok = verify_password(payload.password, stored_hash)
    if user is None or not password_ok:
        await record_failed_attempt(session, limit_key)
        await record_audit(
            session,
            action="LOGIN_FAILED",
            actor_id=user.id if user else None,
            request=request,
            salt=get_settings().session_secret,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    token = generate_session_token()
    session.add(
        Session(
            user_id=user.id,
            token_hash=hash_session_token(token),
            expires_at=session_expiry(),
            ip_hash=ip_hash,
            user_agent_hash=ua_hash,
        )
    )
    await clear_failed_attempts(session, limit_key)
    await record_audit(
        session,
        action="LOGIN",
        actor_id=user.id,
        actor_role=user.role,
        request=request,
        salt=get_settings().session_secret,
    )
    set_session_cookies(response, token, user.role)
    return user


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    request: Request,
    response: Response,
    session_row: Session = Depends(get_current_session),
    db: AsyncSession = Depends(get_session),
) -> LogoutResponse:
    # Deleting the row revokes the session instantly (plan §7).
    await db.delete(session_row)
    await record_audit(
        db,
        action="LOGOUT",
        actor_id=session_row.user_id,
        request=request,
        salt=get_settings().session_secret,
    )
    clear_session_cookies(response)
    return LogoutResponse(logged_out=True)


@router.get("/me", response_model=UserPublic)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
