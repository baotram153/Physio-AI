import { NextResponse, type NextRequest } from "next/server";

import {
  ROLE_COOKIE,
  SESSION_COOKIE,
  homeRouteForRole,
  isRole,
  isRouteAllowed,
  routeGroupForPath,
} from "@/lib/auth";

/**
 * Cheap route-group guard only (plan §7): cookie presence + role→route map.
 * The FastAPI `require_role` dependency is the authoritative check on every
 * API endpoint — this middleware never makes an authorization decision, it
 * only redirects wrong-role page access before the portal shell renders.
 */
export function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);
  const roleCookie = request.cookies.get(ROLE_COOKIE)?.value;
  const role = roleCookie !== undefined && isRole(roleCookie) ? roleCookie : null;

  // Signed-in users landing on /login go straight to their portal.
  if (pathname === "/login") {
    if (hasSession && role) {
      return NextResponse.redirect(new URL(homeRouteForRole(role), request.url));
    }
    return NextResponse.next();
  }

  const group = routeGroupForPath(pathname);
  if (group === null) {
    return NextResponse.next();
  }
  if (!hasSession || role === null) {
    const login = new URL("/login", request.url);
    login.searchParams.set("next", `${pathname}${search}`);
    return NextResponse.redirect(login);
  }
  if (!isRouteAllowed(role, pathname)) {
    return NextResponse.redirect(new URL(homeRouteForRole(role), request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/app/:path*", "/clinician/:path*", "/admin/:path*", "/login"],
};
