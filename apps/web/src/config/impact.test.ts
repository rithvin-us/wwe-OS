import { describe, expect, it } from "vitest";
import { buildImpactKpis } from "@/config/dashboard";

describe("buildImpactKpis", () => {
  it("shows Set a baseline prompt when baseline is missing", () => {
    const kpis = buildImpactKpis({
      window_days: 30,
      documents_processed: 12,
      touchless_rate_pct: 75,
      duplicates_caught: 2,
      median_processing_seconds: 18.4,
      attendance_auto_pct: 90,
      automated_runs: 3,
      has_baseline: false,
      time_saved_minutes: null,
      top_corrected_fields: [],
      monthly_trend: [],
    });
    const timeSaved = kpis.find((item) => item.key === "impact-time-saved");
    expect(timeSaved?.displayValue).toBe("Not set");
    expect(timeSaved?.detail).toContain("Set a baseline");
    expect(timeSaved?.href).toBe("/settings");
  });

  it("shows computed time saved when baseline exists", () => {
    const kpis = buildImpactKpis({
      window_days: 30,
      documents_processed: 10,
      touchless_rate_pct: 80,
      duplicates_caught: 1,
      median_processing_seconds: 12.0,
      attendance_auto_pct: 100,
      automated_runs: 2,
      has_baseline: true,
      time_saved_minutes: 42.5,
      top_corrected_fields: [],
      monthly_trend: [],
    });
    const timeSaved = kpis.find((item) => item.key === "impact-time-saved");
    expect(timeSaved?.displayValue).toBe("42.5 min");
  });
});
