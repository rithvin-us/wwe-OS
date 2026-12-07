import {
  ArrowRight,
  ChevronRight,
  CircleCheck,
  CircleDollarSign,
  History,
  ShoppingCart,
  Sparkles,
} from "@bop/icons";
import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { AlertRow } from "@/components/dashboard/alert-row";
import {
  MainFinancialChart,
  SupportingAnalyticsGrid,
} from "@/components/dashboard/dashboard-charts";
import { DashboardClock } from "@/components/dashboard/dashboard-clock";
import { HomeSearch, RefreshButton } from "@/components/dashboard/home-controls";
import { KpiTile } from "@/components/dashboard/kpi-tile";
import { SectionCard, SummaryRows } from "@/components/dashboard/section-card";
import { WindowSwitcher } from "@/components/dashboard/window-switcher";
import { PullToRefresh } from "@/components/pull-to-refresh";
import {
  attendanceTrend,
  buildImpactKpis,
  buildKpis,
  categoryBreakdown,
  currentPeriod,
  financialSummary,
  financialTrend,
  monthlyAmountFor,
  operationalAlerts,
  parseDashboardWindow,
  previousPeriod,
  QUICK_ACTIONS,
  procurementSummary,
  recentActivity,
  sliceMonthlySeries,
  spendTrend,
  windowDescription,
  windowMonths,
} from "@/config/dashboard";
import type { AttendanceTrendPoint, LiveFinancials, LivePurchaseStats } from "@/config/dashboard";
import { activityLabel, getTodayActivity } from "@/lib/audit";
import { getContracts } from "@/lib/contracts";
import { getAttendanceTrends } from "@/lib/hr";
import { getImpactInsight, getImpactSummary } from "@/lib/impact";
import { getInvoiceStats } from "@/lib/invoices";
import { getPurchaseBillStats, getPurchaseInsights, getRecentTelegramBills } from "@/lib/purchase";

export const metadata: Metadata = {
  title: "Home",
};

const CONTRACT_EXPIRY_WINDOW_DAYS = 30;
const TELEGRAM_WINDOW_DAYS = 7;
const DAY_MS = 24 * 60 * 60 * 1000;

async function loadPurchaseStats(): Promise<LivePurchaseStats | null> {
  try {
    const stats = await getPurchaseBillStats();
    return {
      processed: stats.processed,
      needsAttention: stats.needs_attention,
      total: stats.total,
      unpaid: stats.unpaid,
    };
  } catch {
    return null;
  }
}

async function loadTelegramCount(): Promise<number | null> {
  try {
    const bills = await getRecentTelegramBills();
    const cutoff = Date.now() - TELEGRAM_WINDOW_DAYS * DAY_MS;
    return bills.filter((bill) => new Date(bill.created_at).getTime() >= cutoff).length;
  } catch {
    return null;
  }
}

async function loadContractsExpiringCount(): Promise<number | null> {
  try {
    const contracts = await getContracts({ status: "active" });
    const cutoff = Date.now() + CONTRACT_EXPIRY_WINDOW_DAYS * DAY_MS;
    return contracts.filter(
      (contract) => contract.end_date && new Date(contract.end_date).getTime() <= cutoff,
    ).length;
  } catch {
    return null;
  }
}

async function loadAttendanceTrend(months: number): Promise<AttendanceTrendPoint[] | null> {
  try {
    const now = new Date();
    const { points } = await getAttendanceTrends(now.getFullYear(), now.getMonth() + 1, months);
    return points;
  } catch {
    return null;
  }
}

/** A column of the "pick up" row: a linked heading, then its rows. */
function HomeColumn({
  title,
  href,
  children,
}: {
  title: string;
  href?: string;
  children: ReactNode;
}) {
  return (
    <section aria-label={title} className="min-w-0 space-y-2">
      <h2 className="flex h-8 items-center text-sm text-muted-foreground">
        {href ? (
          <Link
            href={href}
            className="inline-flex items-center gap-1 rounded-sm transition-colors hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            {title}
            <ChevronRight aria-hidden className="size-3.5" />
          </Link>
        ) : (
          title
        )}
      </h2>
      {children}
    </section>
  );
}

/** One row in a home column: icon, text, chevron, hairline below. */
function HomeRow({ href, icon, children }: { href: string; icon: ReactNode; children: ReactNode }) {
  return (
    <li className="border-b border-border last:border-b-0">
      <Link
        href={href}
        className="group -mx-2 flex min-h-12 items-center gap-3 rounded-md px-2 py-3 text-sm text-foreground transition-colors duration-(--duration-fast) hover:bg-accent focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        <span className="flex size-4 shrink-0 items-center justify-center text-muted-foreground">
          {icon}
        </span>
        <span className="min-w-0 flex-1 truncate">{children}</span>
        <ChevronRight
          aria-hidden
          className="size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-foreground"
        />
      </Link>
    </li>
  );
}

/** Quiet filled tile for a column with nothing in it yet. */
function HomeEmpty({ icon, children }: { icon: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-h-12 items-center justify-center gap-2 rounded-lg bg-muted px-3 py-3 text-center text-sm text-muted-foreground">
      <span className="shrink-0">{icon}</span>
      {children}
    </div>
  );
}

export default async function DashboardPage({
  searchParams,
}: {
  searchParams: Promise<{ window?: string | string[] }>;
}) {
  const params = await searchParams;
  const activeWindow = parseDashboardWindow(params.window);
  const months = windowMonths(activeWindow);
  const activeWindowLabel = windowDescription(activeWindow);

  const [
    purchaseStats,
    purchaseInsights,
    invoiceStats,
    attendanceTrendPoints,
    telegramCount,
    contractsExpiringCount,
    activityEntries,
    impactSummary,
    impactInsight,
  ] = await Promise.all([
    loadPurchaseStats(),
    getPurchaseInsights(),
    getInvoiceStats(),
    loadAttendanceTrend(months),
    loadTelegramCount(),
    loadContractsExpiringCount(),
    getTodayActivity(6),
    getImpactSummary(30),
    getImpactInsight(30),
  ]);

  const financials: LiveFinancials = {
    revenueMonth: invoiceStats ? invoiceStats.revenue_month : null,
    // Expenses share the purchase API's fate — if its stats fetch failed,
    // report the failure honestly rather than a live-looking 0.
    expensesMonth:
      purchaseStats === null
        ? null
        : monthlyAmountFor(purchaseInsights.monthly_spend, currentPeriod()),
  };
  const outstanding = invoiceStats ? invoiceStats.outstanding : null;
  const slicedRevenue = sliceMonthlySeries(invoiceStats?.monthly ?? null, months);
  const slicedSpend = sliceMonthlySeries(purchaseInsights.monthly_spend, months);
  const revenueVsExpenses = financialTrend(slicedRevenue, slicedSpend);
  const spend = spendTrend(slicedSpend);
  const attendance = attendanceTrend(attendanceTrendPoints);
  const categories = categoryBreakdown(purchaseInsights.top_materials);

  // Last month's figures, so every KPI change says what it compares to
  // instead of implying a trend no series backs.
  const lastMonth: LiveFinancials = {
    revenueMonth: monthlyAmountFor(invoiceStats?.monthly ?? null, previousPeriod()),
    expensesMonth:
      purchaseStats === null
        ? null
        : monthlyAmountFor(purchaseInsights.monthly_spend, previousPeriod()),
  };

  const dataAsOf = new Date().toISOString();
  const kpis = buildKpis(purchaseStats, financials, lastMonth);
  const impactKpis = buildImpactKpis(impactSummary);
  const alerts = operationalAlerts(purchaseStats, contractsExpiringCount);
  const activity = recentActivity(activityEntries, activityLabel);

  return (
    <PullToRefresh>
      <div className="mx-auto w-full max-w-5xl space-y-12 pb-12">
        {/* Hero: where the day starts */}
        <header className="flex flex-col items-center gap-6 pt-4 text-center md:pt-10">
          <Link
            href="/briefing"
            className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-4 py-1.5 text-sm text-foreground transition-colors duration-(--duration-fast) hover:bg-accent focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            Open today&rsquo;s focus
            <ArrowRight aria-hidden className="size-3.5 text-muted-foreground" />
          </Link>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-foreground md:text-4xl">
            Pick up where you left off.
          </h1>
        </header>

        <div className="space-y-8">
          <HomeSearch />

          <div className="grid gap-8 md:grid-cols-3 md:gap-6">
            <HomeColumn title="Needs attention" href="/approvals">
              {alerts.length === 0 ? (
                <HomeEmpty icon={<CircleCheck aria-hidden className="size-4" />}>
                  Nothing needs you right now
                </HomeEmpty>
              ) : (
                <ul>
                  {alerts.map((alert) => (
                    <AlertRow key={alert.id} alert={alert} />
                  ))}
                </ul>
              )}
            </HomeColumn>

            <HomeColumn title="Quick actions">
              <ul>
                {QUICK_ACTIONS.map((action) => (
                  <HomeRow
                    key={action.href + action.label}
                    href={action.href}
                    icon={<action.icon aria-hidden className="size-4" />}
                  >
                    {action.label}
                  </HomeRow>
                ))}
              </ul>
            </HomeColumn>

            <HomeColumn title="Recents" href="/timeline">
              {activity.length === 0 ? (
                <HomeEmpty icon={<History aria-hidden className="size-4" />}>
                  Today&rsquo;s activity shows here
                </HomeEmpty>
              ) : (
                <ul>
                  {activity.map((item) => (
                    <HomeRow
                      key={item.id}
                      href="/timeline"
                      icon={<History aria-hidden className="size-4" />}
                    >
                      <span className="text-muted-foreground">{item.area} / </span>
                      {item.summary}
                    </HomeRow>
                  ))}
                </ul>
              )}
            </HomeColumn>
          </div>
        </div>

        {/* Analytics */}
        <section aria-labelledby="analytics-heading" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-0.5">
              <h2 id="analytics-heading" className="text-lg font-medium text-foreground">
                Analytics
              </h2>
              <DashboardClock dataAsOf={dataAsOf} />
            </div>
            <div className="flex items-center gap-1">
              <WindowSwitcher current={activeWindow} />
              <RefreshButton />
            </div>
          </div>

          <div className="overflow-hidden rounded-lg border border-border bg-card">
            <div className="grid grid-cols-1 divide-y divide-border sm:grid-cols-2 sm:divide-x lg:grid-cols-4 lg:divide-y-0">
              {kpis.map((kpi) => (
                <KpiTile key={kpi.key} kpi={kpi} />
              ))}
            </div>
          </div>

          <MainFinancialChart windowLabel={activeWindowLabel} financialTrend={revenueVsExpenses} />

          <SupportingAnalyticsGrid
            spendTrend={spend}
            attendanceTrend={attendance}
            categoryBreakdown={categories}
          />

          <div className="grid gap-4 md:grid-cols-2">
            <SectionCard title="Financial summary" icon={CircleDollarSign} href="/reports">
              <SummaryRows rows={financialSummary(financials, outstanding)} />
            </SectionCard>
            <SectionCard title="Procurement" icon={ShoppingCart} href="/purchase">
              <SummaryRows rows={procurementSummary(purchaseStats, telegramCount)} />
            </SectionCard>
          </div>
        </section>

        {/* Impact */}
        <section aria-labelledby="impact-heading" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-0.5">
              <h2 id="impact-heading" className="text-lg font-medium text-foreground">
                Impact
              </h2>
              <p className="text-xs text-muted-foreground">
                Measured automation throughput and correction rates across the last 30 days.
              </p>
            </div>
            <Link
              href="/reports"
              className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground"
            >
              Operations impact report
              <ChevronRight aria-hidden className="size-3.5" />
            </Link>
          </div>

          <div className="overflow-hidden rounded-lg border border-border bg-card">
            <div className="grid grid-cols-1 divide-y divide-border sm:grid-cols-2 sm:divide-x lg:grid-cols-4 lg:divide-y-0">
              {impactKpis.map((item) => {
                const body = (
                  <>
                    <span className="text-xs font-medium text-muted-foreground">{item.label}</span>
                    <span className="font-display text-2xl font-semibold tracking-tight tabular-nums text-foreground">
                      {item.displayValue}
                    </span>
                    <span className="text-xs text-muted-foreground">{item.detail}</span>
                  </>
                );
                return item.href ? (
                  <Link
                    key={item.key}
                    href={item.href}
                    className="flex flex-col justify-between gap-1.5 px-4 py-3.5 transition-colors hover:bg-accent/60"
                  >
                    {body}
                  </Link>
                ) : (
                  <div key={item.key} className="flex flex-col justify-between gap-1.5 px-4 py-3.5">
                    {body}
                  </div>
                );
              })}
            </div>
          </div>

          {impactInsight ? (
            <div className="flex items-start gap-2.5 rounded-lg border border-border bg-muted/30 px-4 py-3 text-sm text-foreground">
              <Sparkles aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
              <p>{impactInsight}</p>
            </div>
          ) : null}
        </section>
      </div>
    </PullToRefresh>
  );
}
