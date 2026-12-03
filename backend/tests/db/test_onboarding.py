"""DB-level tests for patient onboarding (plan §9 task 5 done-when).

Runs the real FastAPI app against the migrated test Postgres — so wizard
resume-after-login, ConsentRecord wiring, missing-field tracking and the
clinician's patient-record view are exercised for real (plan §10).
"""

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.session import get_session
from app.main import create_app
from app.models import Clinic, ClinicMember, Patient, User
from app.models.enums import ClinicMemberRole, OnboardingStatus, UserRole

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


async def _make_clinician(db_session: AsyncSession, clinic: Clinic) -> User:
    user = User(
        email=f"clinician-{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password(PASSWORD),
        role=UserRole.CLINICIAN,
        name="Test Clinician",
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(
        ClinicMember(
            clinic_id=clinic.id, user_id=user.id, role=ClinicMemberRole.MEMBER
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


async def _make_patient(
    db_session: AsyncSession, clinic: Clinic, *, with_user: bool = True
) -> tuple[User | None, Patient]:
    patient_user: User | None = None
    if with_user:
        patient_user = User(
            email=f"patient-{uuid.uuid4().hex[:6]}@example.com",
            password_hash=hash_password(PASSWORD),
            role=UserRole.PATIENT,
            name="Test Patient",
        )
        db_session.add(patient_user)
        await db_session.flush()
    patient = Patient(
        clinic_id=clinic.id,
        user_id=patient_user.id if patient_user else None,
        onboarding_status=OnboardingStatus.IN_PROGRESS,
        timezone="UTC",
    )
    db_session.add(patient)
    await db_session.flush()
    return patient_user, patient


async def _login(client: httpx.AsyncClient, email: str) -> None:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


# --- resumable wizard ----------------------------------------------------------


async def test_onboarding_resumes_after_logout_login(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    patient_user, _ = await _make_patient(db_session, clinic)

    await _login(client, patient_user.email)
    response = await client.put(
        "/api/v1/patients/me/onboarding/profile",
        json={"preferred_name": "Alex", "timezone": "Europe/Berlin"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["saved_steps"] == ["profile"]

    # Logout deletes the session; a fresh login must see the same progress.
    await client.post("/api/v1/auth/logout")
    await _login(client, patient_user.email)
    state = await client.get("/api/v1/patients/me/onboarding")
    assert state.status_code == 200
    body = state.json()
    assert body["saved_steps"] == ["profile"]
    assert body["resume_step"] == "policy"
    assert body["steps"]["profile"]["preferred_name"] == "Alex"
    assert body["onboarding_status"] == "IN_PROGRESS"


async def test_policy_step_writes_consent_record(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    patient_user, _ = await _make_patient(db_session, clinic)
    await _login(client, patient_user.email)

    response = await client.post(
        "/api/v1/consent", json={"policy_version": "2026-11-01"}
    )
    assert response.status_code == 201, response.text
    consent = response.json()
    assert consent["policy_version"] == "2026-11-01"

    state = await client.get("/api/v1/patients/me/onboarding")
    assert state.json()["consent_accepted"] is True


async def test_skipped_steps_populate_missing_fields_for_clinician(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    patient_user, patient = await _make_patient(db_session, clinic)
    clinician = await _make_clinician(db_session, clinic)

    await _login(client, patient_user.email)
    # Consent + profile filled; history saved EMPTY (skipped); goals +
    # experience never visited.
    await client.post("/api/v1/consent", json={"policy_version": "2026-11-01"})
    await client.put(
        "/api/v1/patients/me/onboarding/profile", json={"preferred_name": "Alex"}
    )
    skipped = await client.put(
        "/api/v1/patients/me/onboarding/history", json={}
    )
    assert skipped.status_code == 200, skipped.text
    assert skipped.json()["missing_fields"] == ["history", "goals", "experience"]
    assert skipped.json()["wizard_completed"] is False

    # Skipping the last two steps finishes the wizard (the patient app opens)
    # while the skipped steps stay on the clarification list.
    await client.put("/api/v1/patients/me/onboarding/goals", json={})
    done = await client.put("/api/v1/patients/me/onboarding/experience", json={})
    assert done.json()["wizard_completed"] is True
    assert done.json()["onboarding_status"] == "IN_PROGRESS"

    # The clinician sees the missing-field list on the patient record.
    await client.post("/api/v1/auth/logout")
    await _login(client, clinician.email)
    detail = await client.get(f"/api/v1/patients/{patient.id}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["missing_fields"] == ["history", "goals", "experience"]
    assert detail.json()["onboarding_status"] == "IN_PROGRESS"


async def test_onboarding_completes_when_all_steps_and_consent(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    patient_user, _ = await _make_patient(db_session, clinic)
    await _login(client, patient_user.email)

    await client.post("/api/v1/consent", json={"policy_version": "2026-11-01"})
    await client.put(
        "/api/v1/patients/me/onboarding/profile", json={"preferred_name": "Alex"}
    )
    await client.put(
        "/api/v1/patients/me/onboarding/history",
        json={"conditions": ["ACL reconstruction"]},
    )
    await client.put(
        "/api/v1/patients/me/onboarding/goals", json={"chips": ["Walk pain-free"]}
    )
    final = await client.put(
        "/api/v1/patients/me/onboarding/experience",
        json={"experiences": ["Home cycling"]},
    )
    assert final.status_code == 200, final.text
    body = final.json()
    assert body["onboarding_status"] == "COMPLETED"
    assert body["wizard_completed"] is True
    assert body["missing_fields"] == []
    assert body["resume_step"] == "experience"


# --- RBAC ----------------------------------------------------------------------


async def test_patient_cannot_access_clinician_patient_views(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    patient_user, patient = await _make_patient(db_session, clinic)
    await _login(client, patient_user.email)

    response = await client.get("/api/v1/patients")
    assert response.status_code == 403, response.text
    response = await client.get(f"/api/v1/patients/{patient.id}")
    assert response.status_code == 403, response.text


async def test_clinician_cannot_access_patient_onboarding(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    clinician = await _make_clinician(db_session, clinic)
    await _login(client, clinician.email)

    response = await client.get("/api/v1/patients/me/onboarding")
    assert response.status_code == 403, response.text


async def test_cross_clinic_patient_access_is_forbidden(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    other_clinic = Clinic(name=f"other-{uuid.uuid4().hex[:8]}", timezone="UTC")
    db_session.add(other_clinic)
    await db_session.flush()
    _, patient = await _make_patient(db_session, other_clinic)

    clinic = Clinic(name=f"mine-{uuid.uuid4().hex[:8]}", timezone="UTC")
    db_session.add(clinic)
    await db_session.flush()
    clinician = await _make_clinician(db_session, clinic)
    await _login(client, clinician.email)

    response = await client.get(f"/api/v1/patients/{patient.id}")
    assert response.status_code == 403, response.text


async def test_list_patients_returns_clinic_patients(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    patient_user, patient = await _make_patient(db_session, clinic)
    clinician = await _make_clinician(db_session, clinic)
    await _login(client, clinician.email)

    response = await client.get("/api/v1/patients")
    assert response.status_code == 200, response.text
    rows = response.json()
    assert [row["id"] for row in rows] == [str(patient.id)]
    assert rows[0]["email"] == patient_user.email


# --- Reflection round 3: timezone alias + seed-survival regressions -------------


async def test_profile_step_accepts_iana_alias_timezones(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    """Browser timezone dropdowns (Intl.supportedValuesOf) emit CLDR names —
    legacy IANA aliases like Asia/Saigon. The profile step must accept them
    (the tzdata package supplies the backward-compat links)."""
    patient_user, _patient = await _make_patient(db_session, clinic)
    await db_session.commit()
    await _login(client, patient_user.email)

    for alias in ("Asia/Saigon", "Asia/Calcutta", "Europe/Kiev"):
        response = await client.put(
            "/api/v1/patients/me/onboarding/profile",
            json={"preferred_name": None, "date_of_birth": None, "timezone": alias},
        )
        assert response.status_code == 200, f"{alias}: {response.text}"


async def test_completed_patient_with_consent_survives_profile_save(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    """The seeded demo patient (COMPLETED + accepted consent) must not be
    downgraded by a later onboarding save — the recompute requires the
    consent record, so it must exist (regression: seed used to omit it)."""
    from datetime import UTC, datetime

    from app.models import ConsentRecord

    patient_user, patient = await _make_patient(db_session, clinic)
    patient.onboarding_status = OnboardingStatus.COMPLETED
    patient.onboarding_state = {
        "savedSteps": ["profile", "history", "goals", "experience"]
    }
    patient.profile = {"preferred_name": "Complete"}
    patient.history = {"structured": {"conditions": []}, "free_text": "ok"}
    patient.goals = {"chips": ["Return to sport"], "free_text": ""}
    patient.practical_limitations = {"items": [], "free_text": ""}
    patient.previous_exercise_history = {
        "experiences": ["Stationary cycling"],
        "free_text": "",
    }
    patient.missing_fields = []
    db_session.add(
        ConsentRecord(
            user_id=patient_user.id,
            policy_version="2026-11-01",
            accepted_at=datetime.now(UTC),
            payload={"test": True},
        )
    )
    await db_session.commit()
    await _login(client, patient_user.email)

    response = await client.put(
        "/api/v1/patients/me/onboarding/profile",
        json={"preferred_name": "Still complete", "date_of_birth": None, "timezone": "UTC"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["onboarding_status"] == "COMPLETED"
    patient_id = patient.id
    await db_session.rollback()
    db_session.expire_all()
    refreshed = await db_session.get(Patient, patient_id)
    assert refreshed is not None
    assert refreshed.onboarding_status is OnboardingStatus.COMPLETED


async def test_profile_tab_can_clear_fields_and_timezone_changes_are_audited(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    clinic: Clinic,
) -> None:
    from sqlalchemy import select

    from app.models import AuditLog

    patient_user, _patient = await _make_patient(db_session, clinic)
    await db_session.commit()
    await _login(client, patient_user.email)
    url = "/api/v1/patients/me/onboarding/profile"

    filled = await client.put(
        url,
        json={"preferred_name": "Alex", "date_of_birth": "1990-04-02", "timezone": "UTC"},
    )  # the patient was already on UTC: no zone change
    assert filled.json()["steps"]["profile"]["date_of_birth"] == "1990-04-02"

    # Omitted fields are left alone (the wizard's "Skip for now").
    skipped = await client.put(url, json={})
    assert skipped.json()["steps"]["profile"]["preferred_name"] == "Alex"

    # Fields sent empty are cleared (the Profile tab), and the step is missing again.
    cleared = await client.put(
        url, json={"preferred_name": "  ", "date_of_birth": None, "timezone": "Asia/Tokyo"}
    )
    body = cleared.json()
    assert body["steps"]["profile"]["preferred_name"] == ""
    assert body["steps"]["profile"]["date_of_birth"] is None
    assert "profile" in body["missing_fields"]
    assert body["timezone"] == "Asia/Tokyo"

    payloads = [
        row.payload
        for row in await db_session.scalars(
            select(AuditLog)
            .where(AuditLog.action == "SAVE_ONBOARDING_STEP")
            .order_by(AuditLog.created_at)
        )
    ]
    # Whether the zone changed is audited; the zone itself is not.
    assert [p["timezoneChanged"] for p in payloads] == [False, False, True]
    assert all("Asia/Tokyo" not in str(p) for p in payloads)
