import { describe, expect, it } from "vitest";

import {
  ROLE_HOME,
  homeRouteForRole,
  isRole,
  isRouteAllowed,
  routeGroupForPath,
  safeReturnPath,
} from "./auth";

describe("role→route map (mirrors backend rbac/policy.py)", () => {
  it("maps every role to its portal home", () => {
    expect(ROLE_HOME).toEqual({
      ADMIN: "/admin",
      CLINICIAN: "/clinician",
      CONTENT_REVIEWER: "/admin",
      PATIENT: "/app",
    });
    expect(homeRouteForRole("PATIENT")).toBe("/app");
  });

  it("recognizes valid roles only", () => {
    expect(isRole("PATIENT")).toBe(true);
    expect(isRole("HACKER")).toBe(false);
    expect(isRole("")).toBe(false);
  });

  it("classifies protected route groups on segment boundaries", () => {
    expect(routeGroupForPath("/app")).toBe("/app");
    expect(routeGroupForPath("/app/history")).toBe("/app");
    expect(routeGroupForPath("/clinician/patients/x")).toBe("/clinician");
    expect(routeGroupForPath("/admin/audit")).toBe("/admin");
    expect(routeGroupForPath("/login")).toBeNull();
    expect(routeGroupForPath("/application")).toBeNull();
  });

  it("allows each role only into its own portal", () => {
    expect(isRouteAllowed("PATIENT", "/app")).toBe(true);
    expect(isRouteAllowed("PATIENT", "/app/exercises/123")).toBe(true);
    expect(isRouteAllowed("CLINICIAN", "/clinician/patients/x")).toBe(true);
    expect(isRouteAllowed("ADMIN", "/admin/users")).toBe(true);
    expect(isRouteAllowed("CONTENT_REVIEWER", "/admin/exercises")).toBe(true);

    expect(isRouteAllowed("PATIENT", "/clinician")).toBe(false);
    expect(isRouteAllowed("PATIENT", "/admin")).toBe(false);
    expect(isRouteAllowed("CLINICIAN", "/app")).toBe(false);
    expect(isRouteAllowed("CLINICIAN", "/admin")).toBe(false);
    expect(isRouteAllowed("CONTENT_REVIEWER", "/clinician")).toBe(false);
    expect(isRouteAllowed("CONTENT_REVIEWER", "/app")).toBe(false);
    expect(isRouteAllowed("ADMIN", "/clinician")).toBe(false);
    expect(isRouteAllowed("ADMIN", "/app")).toBe(false);

    expect(isRouteAllowed("PATIENT", "/login")).toBe(true);
    expect(isRouteAllowed("PATIENT", "/invite/abc")).toBe(true);
  });
});

describe("safeReturnPath (login ?next=)", () => {
  it("keeps return paths inside the signed-in portals", () => {
    expect(safeReturnPath("/app/history")).toBe("/app/history");
    expect(safeReturnPath("/clinician/patients/1?tab=plans")).toBe(
      "/clinician/patients/1?tab=plans",
    );
  });

  it.each([
    null,
    "",
    "//evil.example",
    "//evil.example/app",
    "/\\evil.example",
    "https://evil.example/app",
    "javascript:alert(1)",
    "app",
    "/login",
    "/",
  ])("refuses %s", (next) => {
    expect(safeReturnPath(next)).toBeNull();
  });
});
