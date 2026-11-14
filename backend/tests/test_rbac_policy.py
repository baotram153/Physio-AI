"""RBAC policy unit tests (plan §9 task 4 done-when: wrong-role access is
403 at the dependency — the policy functions here are what the dependency
enforces; pure, no FastAPI/DB)."""

import pytest

from app.models.enums import UserRole
from app.services.rbac.policy import (
    ForbiddenRoleError,
    ensure_role_allowed,
    home_route_for_role,
    is_route_allowed,
    role_allows,
    route_group_for_path,
)


@pytest.mark.parametrize(
    ("role", "allowed", "result"),
    [
        (UserRole.PATIENT, (UserRole.CLINICIAN, UserRole.ADMIN), False),
        (UserRole.CLINICIAN, (UserRole.CLINICIAN, UserRole.ADMIN), True),
        (UserRole.ADMIN, (UserRole.ADMIN,), True),
        (UserRole.CONTENT_REVIEWER, (UserRole.CONTENT_REVIEWER,), True),
        (UserRole.CONTENT_REVIEWER, (UserRole.CLINICIAN,), False),
    ],
)
def test_role_allows(role: UserRole, allowed: tuple[UserRole, ...], result: bool) -> None:
    assert role_allows(role, allowed) is result


def test_ensure_role_allowed_raises_forbidden() -> None:
    with pytest.raises(ForbiddenRoleError) as excinfo:
        ensure_role_allowed(UserRole.PATIENT, (UserRole.CLINICIAN, UserRole.ADMIN))
    assert excinfo.value.role == UserRole.PATIENT


def test_ensure_role_allowed_passes() -> None:
    ensure_role_allowed(UserRole.CLINICIAN, (UserRole.CLINICIAN, UserRole.ADMIN))


# --- role→route map (mirrored by the Next.js middleware) ----------------------


@pytest.mark.parametrize(
    ("role", "home"),
    [
        (UserRole.ADMIN, "/admin"),
        (UserRole.CLINICIAN, "/clinician"),
        (UserRole.CONTENT_REVIEWER, "/admin"),
        (UserRole.PATIENT, "/app"),
    ],
)
def test_home_route_for_role(role: UserRole, home: str) -> None:
    assert home_route_for_role(role) == home


@pytest.mark.parametrize(
    ("path", "group"),
    [
        ("/app", "/app"),
        ("/app/history", "/app"),
        ("/clinician", "/clinician"),
        ("/clinician/patients/x", "/clinician"),
        ("/admin/audit", "/admin"),
        ("/login", None),
        ("/privacy", None),
        ("/application", None),  # prefix must match on segment boundary
    ],
)
def test_route_group_for_path(path: str, group: str | None) -> None:
    assert route_group_for_path(path) == group


@pytest.mark.parametrize(
    ("role", "path", "allowed"),
    [
        # Own portal: allowed.
        (UserRole.PATIENT, "/app", True),
        (UserRole.PATIENT, "/app/exercises/123", True),
        (UserRole.CLINICIAN, "/clinician/patients/x", True),
        (UserRole.ADMIN, "/admin/users", True),
        (UserRole.CONTENT_REVIEWER, "/admin/exercises", True),
        # Wrong portal: wrong-role page access is redirected by middleware.
        (UserRole.PATIENT, "/clinician", False),
        (UserRole.PATIENT, "/admin/audit", False),
        (UserRole.CLINICIAN, "/app", False),
        (UserRole.CLINICIAN, "/admin", False),
        (UserRole.CONTENT_REVIEWER, "/clinician", False),
        (UserRole.CONTENT_REVIEWER, "/app", False),
        (UserRole.ADMIN, "/clinician", False),
        (UserRole.ADMIN, "/app", False),
        # Public routes: open to all.
        (UserRole.PATIENT, "/", True),
        (UserRole.PATIENT, "/login", True),
        (UserRole.PATIENT, "/invite/abc", True),
    ],
)
def test_is_route_allowed(role: UserRole, path: str, allowed: bool) -> None:
    assert is_route_allowed(role, path) is allowed
