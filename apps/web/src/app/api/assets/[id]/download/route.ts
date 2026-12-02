import { isValidResourceId, proxyToDjango } from "@/lib/api/proxy";

/** Authenticated download proxy for an asset's attached file. See the DMS
 * equivalent — the browser has no API token, so file links point here. */
export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<Response> {
  const { id } = await params;
  if (!isValidResourceId(id)) {
    return new Response("Not found.", { status: 404 });
  }
  return proxyToDjango(`/api/v1/assets/assets/${id}/download/`, {}, { requireAuth: true });
}
