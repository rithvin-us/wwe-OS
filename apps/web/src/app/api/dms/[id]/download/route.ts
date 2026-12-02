import { isValidResourceId, proxyToDjango } from "@/lib/api/proxy";

/**
 * Authenticated file download proxy. The browser has no API token (it lives
 * in an httpOnly cookie only this server can read), so file links point here;
 * this handler attaches the token, fetches the bytes from Django, and streams
 * them straight back to the browser.
 */
export async function GET(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<Response> {
  const { id } = await params;
  if (!isValidResourceId(id)) {
    return new Response("Not found.", { status: 404 });
  }
  const inline = new URL(request.url).searchParams.get("inline");
  return proxyToDjango(
    `/api/v1/documents/documents/${id}/download/${inline ? "?inline=1" : ""}`,
    {},
    { requireAuth: true },
  );
}
