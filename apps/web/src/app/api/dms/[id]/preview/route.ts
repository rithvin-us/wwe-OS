import { isValidResourceId, proxyToDjango } from "@/lib/api/proxy";

/**
 * Authenticated inline preview proxy. Same idea as the download route, but
 * hits the `preview` endpoint, which streams the file with an `inline`
 * disposition for browser-safe types (PDF, images, text) so it renders in a
 * tab instead of downloading. Unsafe types come back as an attachment.
 */
export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<Response> {
  const { id } = await params;
  if (!isValidResourceId(id)) {
    return new Response("Not found.", { status: 404 });
  }
  return proxyToDjango(
    `/api/v1/documents/documents/${id}/preview/`,
    {},
    { requireAuth: true, extraHeaders: { "x-content-type-options": "nosniff" } },
  );
}
