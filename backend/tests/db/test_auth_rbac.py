"""DB-level tests for auth, RBAC and invitations (plan §9 task 4).

Runs the real FastAPI app (its session dependency overridden onto the migrated
test Postgres) via httpx ASGITransport — same event loop as the test session —
so cookies, sessions, audit rows and the rate limiter are exercised for real,
not simulated (plan §10).
"""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit as rl
from app.core.deps import ROLE_COOKIE, SESSION_COOKIE
from app.core.security import hash_invitation_token, hash_password
from app.db.session import get_session
from app.main import create_app
from app.models import AuditLog, Clinic, ClinicMember, Patient, PatientInvitation, Session, User
from app.models.enums import ClinicMemberRole, UserRole

pytestmark = pytest.mark.db

PASSWORD = "Demo1234!"


@pytest.fixture
def app(db_session: AsyncSession) -> FastAPI:
    async def _override() -> AsyncIterator[AsyncSession]:
        yield db_session

    application = create_app()
    application.dependency_overrides[get_session] = _override
    return application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


async def _make_user(
    db_session: AsyncSession,
    *,
    email: str,
    role: UserRole,
    clinic: Clinic | None = None,
) -> User:
    user = User(
        email=email,
        password_hash=hash_password(PASSWORD),
        role=role,
        name="Test User",
    )
    db_session.add(user)
    await db_session.flush()
    if clinic is not None:
        db_session.add(
            ClinicMember(
                clinic_id=clinic.id,
                user_id=user.id,
                role=ClinicMemberRole.MEMBER,
            )
        )
        await db_session.flush()
    return user


@pytest.fixture
async def clinic(db_session: AsyncSession) -> Clinic:
    clinic = Clinic(name=f"clinic-{uuid.uuid4().hex[:8]}", timezone="UTC")
    db_session.add(clinic)
    await db_session.flush()
    return clinic


@pytest.fixture
async def users(db_session: AsyncSession, clinic: Clinic) -> dict[str, User]:
    made: dict[str, User] = {}
    for role in UserRole:
        made[role.value] = await _make_user(
            db_session,
            email=f"{role.value.lower()}-{uuid.uuid4().hex[:6]}@example.com",
            role=role,
            clinic=clinic if role in (UserRole.ADMIN, UserRole.CLINICIAN) else None,
        )
    return made


async def _login(client: httpx.AsyncClient, email: str, password: str = PASSWORD):
    return await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )


async def _create_invitation(
    client: httpx.AsyncClient, email: str
) -> tuple[dict, str]:
    response = await client.post(
        "/api/v1/invitations",
        json={"patient_name": "Invited Patient", "patient_email": email},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    token = body["link"].rsplit("/", 1)[-1]
    return body, token


# --- login / logout / me ------------------------------------------------------


async def test_login_sets_cookies_and_audits(
    client: httpx.AsyncClient, users: dict[str, User], db_session: AsyncSession
) -> None:
    response = await _login(client, users["CLINICIAN"].email)
    assert response.status_code == 200
    assert response.json()["role"] == "CLINICIAN"
    assert SESSION_COOKIE in response.cookies
    assert response.cookies[ROLE_COOKIE] == "CLINICIAN"

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == users["CLINICIAN"].email

    audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "LOGIN", AuditLog.actor_id == users["CLINICIAN"].id
        )
    )
    assert audit is not None


async def test_login_rejects_wrong_password_and_audits(
    client: httpx.AsyncClient, users: dict[str, User], db_session: AsyncSession
) -> None:
    response = await _login(client, users["PATIENT"].email, "wrong-password")
    assert response.status_code == 401
    assert SESSION_COOKIE not in response.cookies
    audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "LOGIN_FAILED", AuditLog.actor_id == users["PATIENT"].id
        )
    )
    assert audit is not None


async def test_login_unknown_email_401_without_actor(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    response = await _login(client, "ghost@nowhere.example.com")
    assert response.status_code == 401
    audit = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "LOGIN_FAILED")
    )
    assert audit is not None and audit.actor_id is None


async def test_logout_invalidates_session_immediately(
    client: httpx.AsyncClient, users: dict[str, User], db_session: AsyncSession
) -> None:
    assert (await _login(client, users["ADMIN"].email)).status_code == 200
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    logout = await client.post("/api/v1/auth/logout")
    assert logout.status_code == 200

    # Instant revocation: no Session row, and the cookie is gone.
    rows = await db_session.scalars(
        select(Session).where(Session.user_id == users["ADMIN"].id)
    )
    assert list(rows) == []
    client.cookies.clear()
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_stale_session_401_clears_cookies(
    client: httpx.AsyncClient,
) -> None:
    """A cookie whose Session row no longer exists (expired, revoked, or a
    reseeded database) must be cleared by the 401 itself — otherwise the
    frontend middleware (cookie-presence check) replays it forever and the
    user can never reach the login form again."""
    client.cookies.set("physio_session", "stale-token", domain="testserver")
    client.cookies.set("physio_role", "PATIENT", domain="testserver")

    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401
    set_cookies = response.headers.get_list("set-cookie")
    assert any(
        cookie.startswith("physio_session=") and "Max-Age=0" in cookie
        for cookie in set_cookies
    )
    assert any(
        cookie.startswith("physio_role=") and "Max-Age=0" in cookie
        for cookie in set_cookies
    )


async def test_failed_login_does_not_clear_valid_cookies(
    client: httpx.AsyncClient, users: dict[str, User]
) -> None:
    """A bad login attempt (e.g. a stale login tab racing the middleware
    redirect) must never delete the caller's still-valid session cookies —
    only session-dependency 401s clear them."""
    assert (await _login(client, users["ADMIN"].email)).status_code == 200
    client.cookies.set("physio_role", "ADMIN", domain="testserver")

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": users["ADMIN"].email, "password": "wrong-password"},
    )
    assert bad_login.status_code == 401
    set_cookies = bad_login.headers.get_list("set-cookie")
    assert not any(cookie.startswith("physio_session=") for cookie in set_cookies)
    assert not any(cookie.startswith("physio_role=") for cookie in set_cookies)

    # The valid session is untouched.
    assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_login_rate_limited_after_failures(
    client: httpx.AsyncClient, users: dict[str, User]
) -> None:
    for _ in range(rl.LOGIN_MAX_ATTEMPTS):
        assert (await _login(client, users["PATIENT"].email, "wrong")).status_code == 401
    assert (await _login(client, users["PATIENT"].email, "wrong")).status_code == 429
    # Even the correct password is blocked inside the window.
    assert (await _login(client, users["PATIENT"].email)).status_code == 429


# --- RBAC at the dependency (router AND endpoint gates) ----------------------


async def test_all_roles_reach_me(client: httpx.AsyncClient, users: dict[str, User]) -> None:
    for role in UserRole:
        assert (await _login(client, users[role.value].email)).status_code == 200
        assert (await client.get("/api/v1/auth/me")).status_code == 200
        await client.post("/api/v1/auth/logout")
        client.cookies.clear()


async def test_wrong_role_gets_403_at_dependency(
    client: httpx.AsyncClient, users: dict[str, User]
) -> None:
    # PATIENT calling the clinician/admin invitation endpoint.
    assert (await _login(client, users["PATIENT"].email)).status_code == 200
    response = await client.post(
        "/api/v1/invitations",
        json={"patient_name": "New Patient", "patient_email": "new-patient@example.com"},
    )
    assert response.status_code == 403

    # CONTENT_REVIEWER: catalogue role, not a clinical role.
    await client.post("/api/v1/auth/logout")
    assert (await _login(client, users["CONTENT_REVIEWER"].email)).status_code == 200
    response = await client.post(
        "/api/v1/invitations",
        json={"patient_name": "X", "patient_email": "x@example.com"},
    )
    assert response.status_code == 403

    # CLINICIAN calling the ADMIN-only user list.
    await client.post("/api/v1/auth/logout")
    assert (await _login(client, users["CLINICIAN"].email)).status_code == 200
    assert (await client.get("/api/v1/admin/users")).status_code == 403

    # Unauthenticated is 401, not 403.
    await client.post("/api/v1/auth/logout")
    client.cookies.clear()
    assert (await client.get("/api/v1/admin/users")).status_code == 401


# --- invitations --------------------------------------------------------------


async def test_invitation_lifecycle_consume_single_use(
    client: httpx.AsyncClient,
    users: dict[str, User],
    clinic: Clinic,
    db_session: AsyncSession,
) -> None:
    assert (await _login(client, users["CLINICIAN"].email)).status_code == 200
    body, token = await _create_invitation(client, "lifecycle@example.com")
    assert body["expires_at"] > datetime.now(UTC).isoformat()
    assert body["consumed_at"] is None

    # Public status endpoint reports valid.
    status = await client.get(f"/api/v1/invitations/by-token/{token}")
    assert status.status_code == 200
    assert status.json()["status"] == "valid"

    # Consume: sets password, creates PATIENT user, links patient, logs in.
    consume = await client.post(
        "/api/v1/invitations/consume",
        json={"token": token, "password": "Patient123!"},
    )
    assert consume.status_code == 200, consume.text
    assert consume.json()["user"]["role"] == "PATIENT"
    assert SESSION_COOKIE in consume.cookies
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    # The created patient is linked and onboarding is in progress.
    patient = await db_session.scalar(
        select(Patient).where(Patient.user_id.isnot(None))
    )
    assert patient is not None
    assert patient.onboarding_status == "IN_PROGRESS"
    assert patient.clinic_id == clinic.id

    # Single use: the same token cannot be consumed again.
    again = await client.post(
        "/api/v1/invitations/consume",
        json={"token": token, "password": "Patient123!"},
    )
    assert again.status_code == 409
    status = await client.get(f"/api/v1/invitations/by-token/{token}")
    assert status.json()["status"] == "already_used"

    audit = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "CONSUME_INVITATION")
    )
    assert audit is not None


async def test_invitation_expired_rejected(
    client: httpx.AsyncClient, users: dict[str, User], db_session: AsyncSession
) -> None:
    assert (await _login(client, users["CLINICIAN"].email)).status_code == 200
    body, _original_token = await _create_invitation(client, "expired@example.com")

    # Force the invitation into the expired state under a fresh token.
    invitation = await db_session.get(PatientInvitation, uuid.UUID(body["id"]))
    assert invitation is not None
    invitation.expires_at = datetime.now(UTC) - timedelta(days=1)
    token = "expiredtoken0123456789abcdef0123"
    invitation.token_hash = hash_invitation_token(token)
    await db_session.flush()

    status = await client.get(f"/api/v1/invitations/by-token/{token}")
    assert status.json()["status"] == "expired"
    consume = await client.post(
        "/api/v1/invitations/consume",
        json={"token": token, "password": "Patient123!"},
    )
    assert consume.status_code == 410
    audit = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "INVITATION_CONSUME_FAILED")
    )
    assert audit is not None


async def test_invitation_resend_rotates_token(
    client: httpx.AsyncClient, users: dict[str, User]
) -> None:
    assert (await _login(client, users["CLINICIAN"].email)).status_code == 200
    body, old_token = await _create_invitation(client, "resend@example.com")

    resend = await client.post(f"/api/v1/invitations/{body['id']}/resend")
    assert resend.status_code == 200
    new_token = resend.json()["link"].rsplit("/", 1)[-1]
    assert new_token != old_token

    # The old token is dead; the new one is valid.
    old_status = await client.get(f"/api/v1/invitations/by-token/{old_token}")
    assert old_status.json()["status"] == "not_found"
    new_status = await client.get(f"/api/v1/invitations/by-token/{new_token}")
    assert new_status.json()["status"] == "valid"


async def test_invitation_create_audited(
    client: httpx.AsyncClient, users: dict[str, User], db_session: AsyncSession
) -> None:
    assert (await _login(client, users["CLINICIAN"].email)).status_code == 200
    body, _ = await _create_invitation(client, "audited@example.com")
    audit = await db_session.scalar(
        select(AuditLog).where(
            AuditLog.action == "INVITE_PATIENT",
            AuditLog.target_id == body["id"],
        )
    )
    assert audit is not None
    assert audit.actor_id == users["CLINICIAN"].id


async def test_clinician_cannot_invite_outside_own_clinic(
    client: httpx.AsyncClient, users: dict[str, User], db_session: AsyncSession
) -> None:
    other_clinic = Clinic(name=f"other-{uuid.uuid4().hex[:8]}", timezone="UTC")
    db_session.add(other_clinic)
    await db_session.flush()

    assert (await _login(client, users["CLINICIAN"].email)).status_code == 200
    response = await client.post(
        "/api/v1/invitations",
        json={
            "patient_name": "Outsider",
            "patient_email": "outsider@example.com",
            "clinic_id": str(other_clinic.id),
        },
    )
    assert response.status_code == 403


# --- consent ------------------------------------------------------------------


async def test_consent_roundtrip(
    client: httpx.AsyncClient, users: dict[str, User], db_session: AsyncSession
) -> None:
    assert (await _login(client, users["PATIENT"].email)).status_code == 200
    response = await client.post("/api/v1/consent", json={"policy_version": "2026-11-01"})
    assert response.status_code == 201
    assert response.json()["policy_version"] == "2026-11-01"

    latest = await client.get("/api/v1/consent/latest")
    assert latest.status_code == 200
    assert latest.json()["policy_version"] == "2026-11-01"

    audit = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "ACCEPT_POLICY")
    )
    assert audit is not None

    await client.post("/api/v1/auth/logout")
    client.cookies.clear()
    assert (
        await client.post("/api/v1/consent", json={"policy_version": "x"})
    ).status_code == 401
