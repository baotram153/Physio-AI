/**
 * Frontend mirror of the backend RBAC role→route map
 * (backend/app/services/rbac/policy.py).
 *
 * This is the CHEAP route-group guard only (plan §7): cookie presence + role
 * check for page redirects. It is never an authorization decision — the
 * FastAPI `require_role` dependency is authoritative for every endpoint.
 */

export type Role = "ADMIN" | "CLINICIAN" | "CONTENT_REVIEWER" | "PATIENT";

export const ROLES: readonly Role[] = [
  "ADMIN",
  "CLINICIAN",
  "CONTENT_REVIEWER",
  "PATIENT",
] as const;

/** Set by the API at login; the readable (non-httpOnly) role mirror. */
export const ROLE_COOKIE = "physio_role";
/** The authoritative httpOnly session cookie — presence check only. */
export const SESSION_COOKIE = "physio_session";

export const ROLE_HOME: Record<Role, string> = {
  ADMIN: "/admin",
  CLINICIAN: "/clinician",
  CONTENT_REVIEWER: "/admin",
  PATIENT: "/app",
};

const ROUTE_GROUP_ROLES: Record<string, readonly Role[]> = {
  "/app": ["PATIENT"],
  "/clinician": ["CLINICIAN"],
  "/admin": ["ADMIN", "CONTENT_REVIEWER"],
};

export function isRole(value: string): value is Role {
  return (ROLES as readonly string[]).includes(value);
}

export function homeRouteForRole(role: Role): string {
  return ROLE_HOME[role];
}

export function routeGroupForPath(path: string): string | null {
  for (const prefix of Object.keys(ROUTE_GROUP_ROLES)) {
    if (path === prefix || path.startsWith(`${prefix}/`)) {
      return prefix;
    }
  }
  return null;
}

export function isRouteAllowed(role: Role, path: string): boolean {
  const group = routeGroupForPath(path);
  if (group === null) {
    return true;
  }
  return ROUTE_GROUP_ROLES[group].includes(role);
}
