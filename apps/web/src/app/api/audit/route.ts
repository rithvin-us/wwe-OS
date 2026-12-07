import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { djangoFetchPage } from "@/lib/api/server";
import type { AuditLogEntry } from "@/lib/audit";

export async function GET(request: NextRequest) {
  const sp = request.nextUrl.searchParams;
  const objectType = sp.get("object_type");
  const objectId = sp.get("object_id");
  const pageSize = sp.get("page_size") || "50";

  const params = new URLSearchParams({ ordering: "-created_at", page_size: pageSize });
  if (objectType) {
    params.set("object_type", objectType);
  }
  if (objectId) {
    params.set("object_id", objectId);
  }

  try {
    const { data, meta } = await djangoFetchPage<AuditLogEntry[]>(
      `/api/v1/audit/?${params.toString()}`,
    );
    return NextResponse.json({ success: true, data, meta });
  } catch (error) {
    console.error("[api/audit] failed to load record history", error);
    return NextResponse.json(
      { success: false, error: "Could not load record history." },
      { status: 502 },
    );
  }
}
