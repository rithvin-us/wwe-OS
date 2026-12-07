import { CircleDollarSign, ShoppingCart, Wallet } from "@bop/icons";
import type { LucideIcon } from "@bop/icons";
import type { AuditLogEntry } from "@/lib/audit";
import type { ImpactSummary } from "@/lib/impact";

export type KpiFormat = "currency" | "count";

/** "live" has a real number. "error" means a wired source's fetch failed
 * just now (worth flagging, unlike calm emptiness). "unwired" means no
 * backend exists for this metric yet — expected, not an error. All three
 * render as "—" without this distinction, which is exactly what hid a real
 * fetch failure behind the same calm copy as "not built yet." */
export type KpiStatus = "live" | "error" | "unwired";

export interface Kpi {
  key: string;
  label: string;
  icon: LucideIcon;
  format: KpiFormat;
  value: number | null;
  deltaPct: number | null;
  source: string;
  status: KpiStatus;
  /** Only set once a KPI is genuinely wired to a live area — an unwired
   * metric has nowhere honest to send the operator, so it stays a plain
   * tile rather than a dead link. */
  href?: string;
  /** Which direction of change is the good one. Revenue rising is good,
   * expenses rising is not — the change colour follows the metric's meaning,
   * never just the arithmetic sign. */
  goodWhen?: "up" | "down";
}

export interface LivePurchaseStats {
  processed: number;
  needsAttention: number;
  total: number;
  unpaid: number;
}

/** This-month revenue (from invoices) and expenses (from purchase bills).
 * Each is `null` only when its source fetch failed — a live zero (no data
 * yet) stays a real number, so a genuine failure never hides behind "—". */
export interface LiveFinancials {
  revenueMonth: number | null;
  expensesMonth: number | null;
}

/** A wired money metric is "live" when it has a number, "error" when its
 * fetch failed. It is never "unwired" — the backend for it now exists. */
function moneyStatus(value: number | null): KpiStatus {
  return value === null ? "error" : "live";
}

/** Month-over-month change, as a whole percent. `null` unless both months
 * are real numbers and last month was non-zero — a change against nothing
 * is not a change, and a KPI with no comparable prior month says nothing
 * rather than implying one. */
export function deltaPct(current: number | null, previous: number | null): number | null {
  if (current === null || previous === null || previous === 0) {
    return null;
  }
  return Math.round(((current - previous) / previous) * 100);
}

export function buildKpis(
  purchase: LivePurchaseStats | null,
  financials: LiveFinancials | null = null,
  previous: LiveFinancials | null = null,
): Kpi[] {
  const purchaseFetchFailed = purchase === null;
  const revenueMonth = financials?.revenueMonth ?? null;
  const expensesMonth = financials?.expensesMonth ?? null;

  const kpis: Kpi[] = [
    {
      key: "revenue",
      label: "Revenue (month)",
      icon: CircleDollarSign,
      format: "currency",
      value: revenueMonth,
      deltaPct: deltaPct(revenueMonth, previous?.revenueMonth ?? null),
      source: "Invoices",
      status: moneyStatus(revenueMonth),
      href: "/invoices",
    },
    {
      key: "expenses",
      label: "Expenses (month)",
      icon: Wallet,
      format: "currency",
      value: expensesMonth,
      deltaPct: deltaPct(expensesMonth, previous?.expensesMonth ?? null),
      source: "Purchases",
      status: moneyStatus(expensesMonth),
      href: "/purchase",
      goodWhen: "down",
    },
    {
      key: "digitized-purchases",
      label: "Digitized purchases",
      icon: ShoppingCart,
      format: "count",
      value: purchase?.processed ?? null,
      deltaPct: null,
      source: "Purchases",
      status: purchaseFetchFailed ? "error" : "live",
      href: "/purchase",
    },
  ];
  const rank: Record<KpiStatus, number> = { live: 0, error: 1, unwired: 2 };
  return kpis
    .map((kpi, index) => ({ kpi, index }))
    .sort((a, b) => rank[a.kpi.status] - rank[b.kpi.status] || a.index - b.index)
    .map(({ kpi }) => kpi);
}

export interface SummaryRow {
  label: string;
  value: number | null;
  format: KpiFormat;
  /** The one figure a panel is really about — rendered in the display face
   * at a larger size, so a summary panel has a focal point instead of four
   * rows of equal weight. At most one row per panel sets it. */
  emphasis?: boolean;
}

/** Live monthly financials. `Net` needs both halves, so it blanks if either
 * is missing. `Outstanding` is issued-but-unpaid invoice value from the
 * finance stats endpoint — a real receivables figure, in place of the old
 * "Cash position" row that had no data source. */
export function financialSummary(
  financials: LiveFinancials | null,
  outstanding: number | null = null,
): SummaryRow[] {
  const revenue = financials?.revenueMonth ?? null;
  const expenses = financials?.expensesMonth ?? null;
  const net = revenue !== null && expenses !== null ? revenue - expenses : null;
  return [
    { label: "Revenue (month)", value: revenue, format: "currency" },
    { label: "Expenses (month)", value: expenses, format: "currency" },
    { label: "Net (month)", value: net, format: "currency", emphasis: true },
    { label: "Outstanding", value: outstanding, format: "currency" },
  ];
}

export function procurementSummary(
  purchase: LivePurchaseStats | null,
  telegramRecentCount: number | null = null,
): SummaryRow[] {
  return [
    {
      label: "Processed purchases",
      value: purchase?.processed ?? null,
      format: "count",
    },
    {
      label: "Needs attention",
      value: purchase?.needsAttention ?? null,
      format: "count",
    },
    {
      label: "Unpaid purchases",
      value: purchase?.unpaid ?? null,
      format: "count",
    },
    {
      label: "Via Telegram (7d)",
      value: telegramRecentCount,
      format: "count",
    },
  ];
}

export interface AlertItem {
  id: string;
  message: string;
  severity: "info" | "warning" | "critical";
  area: string;
  href: string;
}

/** An alert that says a source couldn't be read, not that work is waiting.
 * These are shown, but never counted as "things that need you". */
export function isLoadFailure(alert: AlertItem): boolean {
  return alert.id.endsWith("-unavailable");
}

/** The home hero: what the day holds, counting only real work. When nothing
 * is waiting but a source failed, it says so instead of a false all-clear. */
export function dayHeadline(count: number, somethingFailed: boolean): string {
  if (count === 0) {
    return somethingFailed
      ? "Some areas couldn't be checked just now."
      : "Nothing needs you today.";
  }
  return `${count} ${count === 1 ? "thing needs" : "things need"} you today.`;
}

/** Alerts for the worklist: one for a total failure, or one per area that
 * couldn't be read while the others loaded. */
export function worklistAlerts(worklist: { unavailable?: string[] } | null): AlertItem[] {
  if (worklist === null) {
    return [
      {
        id: "worklist-unavailable",
        message: "Couldn't load approvals and deadlines just now",
        severity: "warning",
        area: "Focus",
        href: "/briefing",
      },
    ];
  }
  return (worklist.unavailable ?? []).map((label) => ({
    id: `worklist-${label.toLowerCase().replaceAll(/[^a-z0-9]+/g, "-")}-unavailable`,
    message: `Couldn't check ${label.toLowerCase()} just now`,
    severity: "warning" as const,
    area: "Focus",
    href: "/briefing",
  }));
}

export function operationalAlerts(
  purchase: LivePurchaseStats | null,
  contractsExpiringCount: number | null = 0,
): AlertItem[] {
  const alerts: AlertItem[] = [];
  // A source that failed to load is itself something to know about: without
  // these, an outage would read as "nothing needs attention".
  if (purchase === null) {
    alerts.push({
      id: "purchase-unavailable",
      message: "Couldn't load purchases just now, so bills needing attention may be missing",
      severity: "warning",
      area: "Purchases",
      href: "/purchase",
    });
  }
  if (contractsExpiringCount === null) {
    alerts.push({
      id: "contracts-unavailable",
      message: "Couldn't check contract expiry dates just now",
      severity: "warning",
      area: "Contracts",
      href: "/contracts",
    });
  }
  if (purchase !== null && purchase.needsAttention > 0) {
    alerts.push({
      id: "purchase-needs-attention",
      message: `${purchase.needsAttention} purchase document${
        purchase.needsAttention === 1 ? "" : "s"
      } need checking: some figures were hard to read`,
      severity: "warning",
      area: "Purchases",
      href: "/purchase",
    });
  }
  if (purchase !== null && purchase.unpaid > 0) {
    alerts.push({
      id: "purchase-unpaid",
      message: `${purchase.unpaid} purchase bill${
        purchase.unpaid === 1 ? "" : "s"
      } awaiting payment`,
      severity: "info",
      area: "Purchases",
      href: "/purchase",
    });
  }
  if (contractsExpiringCount !== null && contractsExpiringCount > 0) {
    alerts.push({
      id: "contracts-expiring",
      message: `${contractsExpiringCount} contract${
        contractsExpiringCount === 1 ? "" : "s"
      } expiring within 30 days`,
      severity: "warning",
      area: "Contracts",
      href: "/contracts",
    });
  }
  return alerts;
}

export interface ActivityItem {
  id: string;
  summary: string;
  area: string;
  at: string;
  /** The record the event is about, or the timeline when it has none. */
  href: string;
}

const RELATIVE_TIME = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });

export function formatRelative(iso: string): string {
  if (!iso) {
    return "recently";
  }
  const diffMs = new Date(iso).getTime() - Date.now();
  const diffMinutes = Math.round(diffMs / 60_000);
  if (Math.abs(diffMinutes) < 60) {
    return RELATIVE_TIME.format(diffMinutes, "minute");
  }
  const diffHours = Math.round(diffMinutes / 60);
  if (Math.abs(diffHours) < 24) {
    return RELATIVE_TIME.format(diffHours, "hour");
  }
  const diffDays = Math.round(diffHours / 24);
  return RELATIVE_TIME.format(diffDays, "day");
}

const MODULE_LABEL: Record<string, string> = {
  assets: "Assets",
  inventory: "Inventory",
  contracts: "Contracts",
  documents: "Documents",
  purchase: "Purchases",
  notes: "Notes",
};

/** Today's cross-module activity, straight from the audit trail (the same
 * source the Business Timeline reads) — every business module, not just
 * Purchases. */
export function recentActivity(
  entries: AuditLogEntry[],
  describe: (entry: AuditLogEntry) => string,
  link: (entry: AuditLogEntry) => string | null = () => null,
): ActivityItem[] {
  return entries.map((entry) => ({
    id: entry.id,
    summary: describe(entry),
    area: MODULE_LABEL[entry.module] ?? entry.module,
    at: formatRelative(entry.created_at),
    href: link(entry) ?? "/timeline",
  }));
}

export interface Insight {
  id: string;
  text: string;
}

// --- Trends -------------------------------------------------------------- //
// Real monthly series from the purchase (spend) and finance (revenue) stats
// endpoints, shaped for the dashboard charts. A missing series (fetch failed)
// yields an empty array, which the charts render as an honest empty state —
// never fabricated points.

export interface MonthlyPoint {
  /** "YYYY-MM". */
  period: string;
  amount: number;
}

const MONTH_ABBR = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

/** "2026-07" → "Jul". January carries its year ("Jan ’26") so a 12- or
 * 24-month axis shows where each year starts. */
export function monthLabel(period: string): string {
  const [year, monthPart] = period.split("-");
  const month = Number(monthPart);
  const name = MONTH_ABBR[month - 1];
  if (!name) {
    return period;
  }
  return month === 1 && year ? `${name} ’${year.slice(2)}` : name;
}

/** Current month as "YYYY-MM", to pick this month's figure out of a series. */
export function currentPeriod(now: Date = new Date()): string {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

/** The month before `now`, as "YYYY-MM" — the baseline every KPI change on
 * the dashboard is measured against. */
export function previousPeriod(now: Date = new Date()): string {
  const prev = new Date(now.getFullYear(), now.getMonth() - 1, 1);
  return currentPeriod(prev);
}

export type DashboardWindow = "1m" | "3m" | "6m";

export const DASHBOARD_WINDOWS: Array<{
  value: DashboardWindow;
  label: string;
  description: string;
  months: number;
}> = [
  { value: "1m", label: "1M", description: "This month", months: 1 },
  { value: "3m", label: "3M", description: "Last 3 months", months: 3 },
  { value: "6m", label: "6M", description: "Last 6 months", months: 6 },
];

export function parseDashboardWindow(raw: string | string[] | undefined): DashboardWindow {
  const value = Array.isArray(raw) ? raw[0] : raw;
  if (value === "1m" || value === "3m" || value === "6m") {
    return value;
  }
  return "6m";
}

export function windowMonths(window: DashboardWindow): number {
  return DASHBOARD_WINDOWS.find((item) => item.value === window)?.months ?? 6;
}

export function windowDescription(window: DashboardWindow): string {
  return DASHBOARD_WINDOWS.find((item) => item.value === window)?.description ?? "Last 6 months";
}

export function sliceMonthlySeries(
  series: MonthlyPoint[] | null,
  months: number,
): MonthlyPoint[] | null {
  if (series === null) {
    return null;
  }
  const sorted = [...series].sort((a, b) => a.period.localeCompare(b.period));
  return sorted.slice(-Math.max(1, months));
}

/** This month's amount from a monthly series: a live 0 when the month has no
 * entry, `null` only when the series itself is missing (its fetch failed). */
export function monthlyAmountFor(series: MonthlyPoint[] | null, period: string): number | null {
  if (series === null) {
    return null;
  }
  return series.find((point) => point.period === period)?.amount ?? 0;
}

/** Monthly bill spend, shaped for the "Procurement & Spend" bar chart. */
export function spendTrend(series: MonthlyPoint[] | null): Array<{ month: string; spend: number }> {
  return (series ?? []).map((point) => ({ month: monthLabel(point.period), spend: point.amount }));
}

/** Revenue vs expenses per month, merged across both series by period, for
 * the "Revenue vs Expenses" line chart. */
export function financialTrend(
  revenue: MonthlyPoint[] | null,
  expenses: MonthlyPoint[] | null,
): Array<{ month: string; revenue: number; expenses: number }> {
  const rev = new Map((revenue ?? []).map((point) => [point.period, point.amount]));
  const exp = new Map((expenses ?? []).map((point) => [point.period, point.amount]));
  const periods = Array.from(new Set([...rev.keys(), ...exp.keys()])).sort();
  return periods.map((period) => ({
    month: monthLabel(period),
    revenue: rev.get(period) ?? 0,
    expenses: exp.get(period) ?? 0,
  }));
}

/** One month of the HR attendance-trend series (a subset of the API's
 * TrendPoint) — enough to plot the rate and tell "no data" from a real 0%. */
export interface AttendanceTrendPoint {
  label: string;
  attendance_pct: number;
  working_units: number;
}

/** Monthly attendance rate for the "Attendance" area chart. A window with no
 * attendance recorded at all (every month's working_units is 0) returns []
 * — an honest empty state, not a misleading flat 0% line. */
export function attendanceTrend(
  points: AttendanceTrendPoint[] | null,
): Array<{ month: string; attendanceRate: number }> {
  if (!points || points.every((point) => point.working_units === 0)) {
    return [];
  }
  return points.map((point) => ({
    month: point.label.split(" ")[0],
    attendanceRate: point.attendance_pct,
  }));
}

/** One entry of the purchase spend-by-item breakdown (a subset of purchase
 * insights' top_materials / vendor_analysis rows). */
export interface SpendSlice {
  name: string;
  total_spend: number;
}

/** Spend distribution for the procurement donut — real spend per top item,
 * zero-spend entries dropped. Empty input yields an honest empty chart. */
export function categoryBreakdown(
  slices: SpendSlice[] | null,
): Array<{ name: string; value: number }> {
  return (slices ?? [])
    .filter((slice) => slice.total_spend > 0)
    .map((slice) => ({ name: slice.name, value: slice.total_spend }));
}

export function formatValue(value: number | null, format: KpiFormat): string {
  if (value === null) {
    return "—";
  }
  if (format === "currency") {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(value);
  }
  return new Intl.NumberFormat().format(value);
}

export interface ImpactTileItem {
  key: string;
  label: string;
  displayValue: string;
  detail: string;
  href?: string;
}

/** Minutes as the operator would say them: "45 min", "3.5 hours". */
export function formatTimeSaved(minutes: number): string {
  if (minutes < 60) {
    return `${Math.round(minutes)} min`;
  }
  const hours = minutes / 60;
  return `${hours.toFixed(hours < 10 ? 1 : 0)} hours`;
}

export function buildImpactKpis(impact: ImpactSummary | null): ImpactTileItem[] {
  if (!impact) {
    return [
      {
        key: "impact-docs",
        label: "Bills and documents read",
        displayValue: "—",
        detail: "Couldn't load these figures just now",
      },
      {
        key: "impact-touchless",
        label: "Read without corrections",
        displayValue: "—",
        detail: "Bills and invoices",
      },
      {
        key: "impact-duplicates",
        label: "Duplicate bills stopped",
        displayValue: "—",
        detail: "Same file or same invoice number",
      },
      {
        key: "impact-time-saved",
        label: "Time saved",
        displayValue: "—",
        detail: "Set how long these tasks take by hand to see this",
        href: "/settings",
      },
    ];
  }

  return [
    {
      key: "impact-docs",
      label: "Bills and documents read",
      displayValue: new Intl.NumberFormat("en-IN").format(impact.documents_processed),
      detail: `In the last ${impact.window_days} days`,
      href: "/reports",
    },
    {
      key: "impact-touchless",
      label: "Read without corrections",
      displayValue: impact.touchless_rate_pct !== null ? `${impact.touchless_rate_pct}%` : "—",
      detail:
        impact.median_processing_seconds !== null
          ? `Usually ready in ${impact.median_processing_seconds} seconds`
          : "No bills timed yet",
      href: "/purchase",
    },
    {
      key: "impact-duplicates",
      label: "Duplicate bills stopped",
      displayValue: new Intl.NumberFormat("en-IN").format(impact.duplicates_caught),
      detail: "Same file or same invoice number",
      href: "/purchase",
    },
    {
      key: "impact-time-saved",
      label: "Time saved",
      displayValue:
        impact.has_baseline && impact.time_saved_minutes !== null
          ? formatTimeSaved(impact.time_saved_minutes)
          : "Not set",
      detail: impact.has_baseline
        ? `Against your by-hand times, last ${impact.window_days} days`
        : "Set how long these tasks take by hand to see this",
      href: "/settings",
    },
  ];
}
