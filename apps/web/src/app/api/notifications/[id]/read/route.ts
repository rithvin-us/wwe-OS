import { isValidResourceId } from "@/lib/api/proxy";
import { djangoFetch, isAuthenticated } from "@/lib/api/server";

export async function POST(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
): Promise<Response> {
  if (!(await isAuthenticated())) {
    return Response.json({ ok: false }, { status: 401 });
  }
  const { id } = await params;
  if (!isValidResourceId(id)) {
    return Response.json({ ok: false }, { status: 404 });
  }
  try {
    await djangoFetch(`/api/v1/notifications/${id}/read/`, { method: "POST" });
    return Response.json({ ok: true });
  } catch {
    return Response.json({ ok: false }, { status: 500 });
  }
}
