import { NextResponse } from "next/server";
import { getAccessToken, internalApiUrl, isAuthenticated } from "@/lib/api/server";

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
const ALLOWED_GST_RATES = new Set(["18", "16", "12", "5", "0"]);

export interface ParsedPoResult {
  customer_name: string;
  customer_gstin: string;
  po_number: string;
  po_date: string;
  gst_rate: string;
  invoice_type: "sales" | "amc";
  lines: Array<{
    description: string;
    hsn: string;
    quantity: string;
    uom: string;
    rate: string;
  }>;
}

/**
 * Read a PO/invoice document into the fields the "convert to invoice" dialog
 * needs. The OCR call itself runs on the backend through the platform AI
 * gateway (`/finance/invoices/parse-document/`) — the web tier never calls a
 * provider directly.
 */
export async function POST(request: Request) {
  if (!(await isAuthenticated())) {
    return NextResponse.json({ ok: false, error: "Authentication required." }, { status: 401 });
  }

  let form: FormData;
  try {
    form = await request.formData();
  } catch {
    return NextResponse.json({ ok: false, error: "Invalid form data." }, { status: 400 });
  }

  const file = form.get("file");
  if (!(file instanceof File)) {
    return NextResponse.json({ ok: false, error: "No PO file uploaded." }, { status: 400 });
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return NextResponse.json({ ok: false, error: "File exceeds 10MB limit." }, { status: 413 });
  }

  try {
    const token = await getAccessToken();
    const upstreamForm = new FormData();
    upstreamForm.set("file", file);
    const res = await fetch(`${internalApiUrl()}/api/v1/finance/invoices/parse-document/`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: upstreamForm,
      cache: "no-store",
    });

    if (res.ok) {
      const json = await res.json().catch(() => null);
      const extraction = json?.data ?? json;
      const lineCount = Array.isArray(extraction?.lines) ? extraction.lines.length : 0;
      if (extraction && (extraction.number || extraction.consignee_name || lineCount > 0)) {
        return NextResponse.json({ ok: true, data: mapExtraction(extraction) });
      }
      return NextResponse.json(
        { ok: false, error: "Could not extract purchase order fields from this document." },
        { status: 422 },
      );
    }

    const errJson = await res.json().catch(() => null);
    return NextResponse.json(
      { ok: false, error: errJson?.detail || errJson?.message || "Document parsing failed." },
      { status: res.status || 502 },
    );
  } catch (error) {
    console.error("[/api/finance/po-parse] backend OCR error:", error);
    return NextResponse.json(
      { ok: false, error: "Document OCR service is unreachable." },
      { status: 503 },
    );
  }
}

function mapExtraction(extraction: Record<string, unknown>): ParsedPoResult {
  const invoiceType = extraction.invoice_type === "amc" ? "amc" : "sales";
  const rawLines = Array.isArray(extraction.lines)
    ? (extraction.lines as Array<Record<string, unknown>>)
    : [];

  const lines = rawLines.map((line) => {
    const description = String(line.description || "Supply item");
    return {
      description,
      hsn: String(line.hsn || defaultHsn(description, invoiceType)),
      quantity: String(line.quantity ?? "1"),
      uom: String(line.uom || "Nos"),
      rate: String(line.rate ?? "0"),
    };
  });

  return {
    customer_name: String(extraction.consignee_name || ""),
    customer_gstin: String(extraction.gstin || ""),
    po_number: String(extraction.number || ""),
    po_date: String(extraction.invoice_date || new Date().toISOString().slice(0, 10)),
    gst_rate: normalizeGstRate(extraction.gst_rate),
    invoice_type: invoiceType,
    lines,
  };
}

function defaultHsn(description: string, invoiceType: "sales" | "amc"): string {
  const desc = description.toLowerCase();
  const isService =
    invoiceType === "amc" ||
    ["maintenance", "cleaning", "service", "operation", "amc", "tank", "sludge"].some((term) =>
      desc.includes(term),
    );
  return isService ? "998714" : "8421";
}

function normalizeGstRate(value: unknown): string {
  const rounded = String(Math.round(Number.parseFloat(String(value ?? "18")) || 18));
  return ALLOWED_GST_RATES.has(rounded) ? rounded : "18";
}
