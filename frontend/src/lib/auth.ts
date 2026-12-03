/**
 * Frontend mirror of the backend RBAC role→route map
 * (backend/app/services/rbac/policy.py).
 *
 * This is the CHEAP route-group guard only (plan §7): cookie presence + role
 * check for page redirects. It is never an authorization decision — the
 * FastAPI `require_role` dependency is authoritative for every endpoint.
 */

import type { components } from "@/lib/api-client/schema";

/** The API's `UserRole` enum, from the generated schema — never redeclare it. */
export type Role = components["schemas"]["UserRole"];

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

/** Every role. Derived from `ROLE_HOME`, whose `Record<Role, …>` type makes
 * the compiler flag a role the API adds that is not handled here. */
export const ROLES: readonly Role[] = Object.keys(ROLE_HOME) as Role[];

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

/**
 * The `?next=` return path after sign-in, if it is safe to follow: a path in
 * one of the signed-in portals on this origin. Anything else (`//host`,
 * `/\\host`, absolute URLs, public pages) is refused, so a crafted login
 * link cannot send a freshly signed-in user to another site.
 */
export function safeReturnPath(next: string | null): string | null {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.includes("\\")) {
    return null;
  }
  let url: URL;
  try {
    url = new URL(next, "http://same-origin.invalid");
  } catch {
    return null;
  }
  if (url.origin !== "http://same-origin.invalid") return null;
  if (routeGroupForPath(url.pathname) === null) return null;
  return `${url.pathname}${url.search}${url.hash}`;
}

export function isRouteAllowed(role: Role, path: string): boolean {
  const group = routeGroupForPath(path);
  if (group === null) {
    return true;
  }
  return ROUTE_GROUP_ROLES[group].includes(role);
}
