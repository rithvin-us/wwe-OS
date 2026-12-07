import { NextResponse } from "next/server";
import { getAccessToken, internalApiUrl, isAuthenticated } from "@/lib/api/server";

const MAX_UPLOAD_BYTES = 8 * 1024 * 1024;

export async function POST(request: Request) {
  if (!(await isAuthenticated())) {
    return NextResponse.json({ message: "Sign in to upload a bill." }, { status: 401 });
  }

  const form = await request.formData();
  const file = form.get("file");
  if (!(file instanceof File)) {
    return NextResponse.json({ message: "No file provided." }, { status: 400 });
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return NextResponse.json({ message: "File is over the 8MB limit." }, { status: 413 });
  }

  const token = await getAccessToken();
  const forward = new FormData();
  const bytes = await file.arrayBuffer();
  forward.append(
    "file",
    new Blob([bytes], { type: file.type || "application/octet-stream" }),
    file.name || "bill",
  );

  try {
    const upstream = await fetch(`${internalApiUrl()}/api/v1/purchase/bills/upload/`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: forward,
      cache: "no-store",
    });

    const json = await upstream.json().catch(() => null);
    if (!upstream.ok) {
      const msg = json?.error?.message ?? json?.message ?? "Bill upload failed.";
      return NextResponse.json({ message: msg }, { status: upstream.status });
    }
    return NextResponse.json(json?.data ?? json ?? { success: true }, { status: upstream.status });
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : "Bill upload failed.";
    return NextResponse.json({ message }, { status: 503 });
  }
}
