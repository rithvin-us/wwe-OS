import { djangoFetch } from "@/lib/api/server";

export interface TopCorrectedField {
  field: string;
  count: number;
  rate_pct: number;
}

export interface MonthlyImpactPoint {
  period: string;
  documents: number;
  touchless_rate_pct: number;
  duplicates: number;
}

export interface ImpactSummary {
  window_days: number;
  documents_processed: number;
  touchless_rate_pct: number | null;
  duplicates_caught: number;
  median_processing_seconds: number | null;
  attendance_auto_pct: number | null;
  automated_runs: number;
  has_baseline: boolean;
  time_saved_minutes: number | null;
  top_corrected_fields: TopCorrectedField[];
  monthly_trend: MonthlyImpactPoint[];
}

export interface ImpactBaseline {
  bill_minutes: string | null;
  invoice_minutes: string | null;
  attendance_minutes: string | null;
  payroll_minutes: string | null;
  has_any: boolean;
  updated_at?: string;
}

export async function getImpactSummary(days = 30): Promise<ImpactSummary | null> {
  try {
    return await djangoFetch<ImpactSummary>(`/api/v1/impact/summary/?days=${days}`);
  } catch {
    return null;
  }
}

export async function getImpactInsight(days = 30): Promise<string | null> {
  try {
    const res = await djangoFetch<{ insight: string }>(`/api/v1/impact/insight/?days=${days}`);
    return res.insight || null;
  } catch {
    return null;
  }
}

export async function getImpactBaseline(): Promise<ImpactBaseline | null> {
  try {
    return await djangoFetch<ImpactBaseline>("/api/v1/impact/baseline/");
  } catch {
    return null;
  }
}
