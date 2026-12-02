import { type NextRequest, NextResponse } from "next/server";

/**
 * Cheap, edge-level gate: no session cookie at all means "never signed in"
 * or "explicitly signed out" — redirect immediately, no need to ask Django.
 * An expired-but-present token is a different case, handled by the pages
 * themselves (a 401 from `djangoFetch` redirects to login) and kept alive
 * transparently in the background by `SessionRefresh` — see
 * `src/components/session-refresh.tsx`.
 *
 * This is deliberately an optimistic check only, per Next's own guidance:
 * proxy isn't a full session/authorization solution. Real authorization
 * happens on every Django call regardless of what this function decides.
 */
export function proxy(request: NextRequest) {
  const hasAccess = request.cookies.has("access_token");
  const hasRefresh = request.cookies.has("refresh_token");
  if (!hasAccess && !hasRefresh) {
    const loginUrl = new URL("/login", request.url);
    const { pathname, search } = request.nextUrl;
    if (pathname !== "/") {
      loginUrl.searchParams.set("next", `${pathname}${search}`);
    }
    return NextResponse.redirect(loginUrl);
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    /*
     * Every route except public pages (/login, /checkin, /privacy), /api/*,
     * PWA/manifest/static assets, and Next.js internals.
     */
    "/((?!login|checkin|privacy|api|_next/static|_next/image|favicon\\.ico|sw\\.js|manifest\\.webmanifest|robots\\.txt|.*\\.png$).*)",
  ],
};
