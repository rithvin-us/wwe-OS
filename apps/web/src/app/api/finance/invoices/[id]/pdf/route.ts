import { isValidResourceId, proxyToDjango } from "@/lib/api/proxy";

/** Authenticated proxy for an invoice's PDF — the copy that gets sent out.
 * Served inline so it opens in the browser's viewer. */
export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<Response> {
  const { id } = await params;
  if (!isValidResourceId(id)) {
    return new Response("Not found.", { status: 404 });
  }
  return proxyToDjango(`/api/v1/finance/invoices/${id}/pdf/`, {}, { requireAuth: true });
}
