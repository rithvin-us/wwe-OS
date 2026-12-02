import { isValidResourceId, proxyToDjango } from "@/lib/api/proxy";

/** Back-fill this item into the register under its printed number. */
export async function POST(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<Response> {
  const { id } = await params;
  if (!isValidResourceId(id)) {
    return new Response("Not found.", { status: 404 });
  }
  return proxyToDjango(
    `/api/v1/finance/invoice-import-items/${id}/commit/`,
    { method: "POST" },
    { requireAuth: true },
  );
}
