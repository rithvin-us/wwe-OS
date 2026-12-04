import { djangoFetch } from "@/lib/api/server";

export interface Vendor {
  id: string;
  name: string;
  is_active: boolean;
  gst_number: string;
}

export type BillStatus = "processed" | "needs_attention";
export type PaymentStatus = "unpaid" | "paid";
export type ApprovalStatus = "pending" | "approved" | "rejected";

export interface VerificationCheck {
  code: string;
  passed: boolean;
  message: string;
  field: string;
}

export interface FieldRegion {
  page?: number;
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface LineItem {
  item_name: string;
  quantity: number;
  unit_price: number;
  tax: number;
  total: number;
}

export interface PurchaseBill {
  id: string;
  vendor: Vendor | null;
  seller_name: string;
  purchase_date: string;
  due_date?: string | null;
  invoice_number: string;
  invoice_date: string | null;
  gst_number: string;
  total_rate: string;
  currency: string;
  items: LineItem[];
  total_quantity: number;
  tax_amount: number;
  cgst?: number;
  sgst?: number;
  igst?: number;
  payment_method: string;
  payment_reference?: string;
  confidence_score: number;
  document_url: string;
  storage_key: string;
  raw_extraction?: Record<string, unknown> | null;
  source_channel: "telegram" | "email" | "upload";
  telegram_user_id?: number | null;
  telegram_username?: string;
  is_duplicate: boolean;
  status: BillStatus;
  verification?: VerificationCheck[];
  field_regions?: Record<string, FieldRegion>;
  approval_status?: ApprovalStatus;
  approved_by_label?: string;
  approved_at?: string | null;
  approval_note?: string;
  payment_status: PaymentStatus;
  paid_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PurchaseBillStats {
  processed: number;
  needs_attention: number;
  total: number;
  unpaid: number;
}

export interface PurchaseInsights {
  overview: {
    total_bills: number;
    processed_count: number;
    needs_attention_count: number;
    total_spend: number;
    total_gst: number;
  };
  monthly_spend: Array<{ period: string; amount: number; count: number }>;
  vendor_analysis: Array<{ id: string; name: string; total_spend: number; bills_count: number }>;
  duplicate_detection: {
    duplicates_count: number;
    recent_duplicates: Array<{
      id: string;
      seller_name: string;
      invoice_number: string;
      total_rate: number;
      purchase_date: string;
    }>;
  };
  top_materials: Array<{ name: string; quantity: number; total_spend: number }>;
  gst_summary: {
    total_gst_claimed: number;
    total_cgst?: number;
    total_sgst?: number;
    total_igst?: number;
    bills_with_gst: number;
  };
}

export async function getPurchaseBills(params: { status?: BillStatus } = {}) {
  const query = params.status ? `?status=${params.status}&page_size=100` : "?page_size=100";
  return djangoFetch<PurchaseBill[]>(`/api/v1/purchase/bills/${query}`);
}

export async function getPurchaseBillStats(): Promise<PurchaseBillStats> {
  try {
    const stats = await djangoFetch<PurchaseBillStats>("/api/v1/purchase/bills/stats/");
    if (stats) {
      return stats;
    }
  } catch {
    // Dynamic calculation fallback
  }

  return {
    processed: 0,
    needs_attention: 0,
    total: 0,
    unpaid: 0,
  };
}

export async function getPurchaseInsights(): Promise<PurchaseInsights> {
  try {
    const insights = await djangoFetch<PurchaseInsights>("/api/v1/purchase/bills/insights/");
    if (insights) {
      return insights;
    }
  } catch {
    // Dynamic calculation fallback
  }

  return {
    overview: {
      total_bills: 0,
      processed_count: 0,
      needs_attention_count: 0,
      total_spend: 0,
      total_gst: 0,
    },
    monthly_spend: [],
    vendor_analysis: [],
    duplicate_detection: {
      duplicates_count: 0,
      recent_duplicates: [],
    },
    top_materials: [],
    gst_summary: {
      total_gst_claimed: 0,
      total_cgst: 0,
      total_sgst: 0,
      total_igst: 0,
      bills_with_gst: 0,
    },
  };
}

export async function getRecentTelegramBills() {
  return djangoFetch<PurchaseBill[]>(
    "/api/v1/purchase/bills/?source_channel=telegram&ordering=-created_at&page_size=20",
  );
}

export async function getVendors() {
  return djangoFetch<Vendor[]>("/api/v1/purchase/vendors/?page_size=100&ordering=name");
}
