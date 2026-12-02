import type { NextRequest } from "next/server";

import { isValidResourceId, proxyToDjango } from "@/lib/api/proxy";

/**
 * Proxies a generated statutory workbook out of the platform API.
 *
 * The browser cannot call Django directly — it never holds a token — so the
 * download passes through this Next.js server, which attaches the session's
 * access token from the httpOnly cookie. Same pattern as the other download
 * route handlers under `app/api`.
 */
export async function GET(_request: NextRequest, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!isValidResourceId(id)) {
    return new Response("Register not found or access denied.", { status: 404 });
  }
  return proxyToDjango(`/api/v1/hr/registers/${id}/download/`, {}, { requireAuth: true });
}
