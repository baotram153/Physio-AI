"""Pure RBAC policy functions (plan §2, §7).

This module is the single source of truth for role checks and the role→route
map. It must stay pure — no FastAPI machinery, no DB — so it stays
unit-testable and can be mirrored 1:1 by the Next.js middleware guard
(frontend/src/lib/auth.ts). The frontend mirror is optimistic only; the
FastAPI `require_role` dependency is the authoritative check.
"""

from app.models.enums import UserRole


class ForbiddenRoleError(Exception):
    """Raised when a role is not permitted to perform an action."""

    def __init__(self, role: UserRole, allowed: tuple[UserRole, ...]) -> None:
        self.role = role
        self.allowed = allowed
        super().__init__(f"role {role.value!r} is not allowed (requires one of "
                         f"{sorted(a.value for a in allowed)})")


def role_allows(role: UserRole, allowed: tuple[UserRole, ...]) -> bool:
    return role in allowed


def ensure_role_allowed(role: UserRole, allowed: tuple[UserRole, ...]) -> None:
    if not role_allows(role, allowed):
        raise ForbiddenRoleError(role, allowed)


# --- Role → route map (frontend route groups, mirrored by middleware) -------
# ADMIN and CONTENT_REVIEWER share the /admin group: technical administration
# and catalogue/taxonomy management are deliberately separate from clinical
# approval (plan §6.2) but live in the same portal.

ROUTE_GROUP_ROLES: dict[str, frozenset[UserRole]] = {
    "/app": frozenset({UserRole.PATIENT}),
    "/clinician": frozenset({UserRole.CLINICIAN}),
    "/admin": frozenset({UserRole.ADMIN, UserRole.CONTENT_REVIEWER}),
}

HOME_ROUTE: dict[UserRole, str] = {
    UserRole.ADMIN: "/admin",
    UserRole.CLINICIAN: "/clinician",
    UserRole.CONTENT_REVIEWER: "/admin",
    UserRole.PATIENT: "/app",
}


def home_route_for_role(role: UserRole) -> str:
    return HOME_ROUTE[role]


def route_group_for_path(path: str) -> str | None:
    """The protected route-group prefix a path belongs to, if any."""
    for prefix in ROUTE_GROUP_ROLES:
        if path == prefix or path.startswith(prefix + "/"):
            return prefix
    return None


def is_route_allowed(role: UserRole, path: str) -> bool:
    group = route_group_for_path(path)
    if group is None:
        return True
    return role in ROUTE_GROUP_ROLES[group]


def can_manage_invitations(role: UserRole) -> bool:
    return role_allows(role, (UserRole.ADMIN, UserRole.CLINICIAN))


def can_administer_users(role: UserRole) -> bool:
    return role_allows(role, (UserRole.ADMIN,))
