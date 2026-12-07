import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

import { checkSession } from "@/lib/auth/edge-session";

/**
 * Edge gate for every page. With `JWT_PUBLIC_KEY` set it verifies the RS256
 * signature and expiry of the session cookies (`lib/auth/edge-session.ts`);
 * without it, it only checks the cookies exist. An expired access token with
 * a valid refresh token still loads the page: `SessionRefresh`
 * (`src/components/session-refresh.tsx`) renews it in the background.
 *
 * Real authorization still happens on every Django call, whatever this
 * function decides.
 */
export async function proxy(request: NextRequest) {
  const verdict = await checkSession({
    access: request.cookies.get("access_token")?.value,
    refresh: request.cookies.get("refresh_token")?.value,
  });
  if (verdict !== "none") {
    return NextResponse.next();
  }

  const loginUrl = new URL("/login", request.url);
  const { pathname, search } = request.nextUrl;
  if (pathname !== "/") {
    loginUrl.searchParams.set("next", `${pathname}${search}`);
  }
  const response = NextResponse.redirect(loginUrl);
  // Forged or expired cookies are dropped, so /login starts clean.
  if (request.cookies.has("access_token")) {
    response.cookies.delete("access_token");
  }
  if (request.cookies.has("refresh_token")) {
    response.cookies.delete("refresh_token");
  }
  return response;
}

export const config = {
  matcher: [
    /*
     * Every route except public pages (/login, /checkin, /privacy), /api/*,
     * PWA/manifest/offline fallback, static images, and Next.js internals.
     */
    // Next reads `config` statically: the matcher must stay a plain string literal.
    // oxlint-disable-next-line unicorn/prefer-string-raw
    "/((?!login|checkin|privacy|api|_next/static|_next/image|favicon\\.ico|sw\\.js|manifest\\.webmanifest|robots\\.txt|offline\\.html|images/|.*\\.(?:png|jpg|jpeg|webp|avif|gif|svg|ico)$).*)",
  ],
};
