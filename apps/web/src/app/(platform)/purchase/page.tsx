import type { Metadata } from "next";
import { PageHeader } from "@bop/ui/components/page-header";
import { Send, Wallet, FileText, AlertTriangle, TrendingUp } from "@bop/icons";

import { PurchasesViewToggle } from "@/app/(platform)/purchase/purchases-view-toggle";
import { SectionCard } from "@/components/dashboard/section-card";
import {
  getPurchaseBills,
  getPurchaseBillStats,
  getPurchaseInsights,
  getVendors,
} from "@/lib/purchase";
import { listTags } from "@/lib/tags";

import { GstTaxBar } from "./gst-tax-bar";
import { PurchaseCharts } from "./purchase-charts";
import { PurchaseUploadCard } from "./purchase-upload-card";

export const metadata: Metadata = {
  title: "Purchases",
};

function formatINR(amount: number): string {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(amount);
}

function StatTile({
  label,
  value,
  subtext,
  icon: Icon,
}: {
  label: string;
  value: string | number;
  subtext?: string;
  icon?: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-muted-foreground">{label}</p>
        {Icon && <Icon aria-hidden className="size-4 text-muted-foreground" />}
      </div>
      <p className="mt-2 font-display text-2xl font-semibold tabular-nums">{value}</p>
      {subtext && <p className="mt-0.5 text-xs text-muted-foreground">{subtext}</p>}
    </div>
  );
}

export default async function PurchasePage() {
  const [bills, stats, insights, vendors, allTags] = await Promise.all([
    getPurchaseBills(),
    getPurchaseBillStats(),
    getPurchaseInsights(),
    getVendors(),
    listTags(),
  ]);

  const totalSpendFormatted = formatINR(insights?.overview?.total_spend || 0);
  const duplicatesCount = insights?.duplicate_detection?.duplicates_count || 0;

  return (
    <div className="space-y-8">
      <PageHeader
        title="Purchases"
        description="Every bill that has come in, what needs checking, and what is still unpaid."
      />

      <PurchaseUploadCard />

      <PurchasesViewToggle bills={bills} vendors={vendors} allTags={allTags} />

      <section aria-labelledby="spend-heading" className="space-y-4 border-t border-border pt-8">
        <h2 id="spend-heading" className="text-lg font-medium text-foreground">
          Spend overview
        </h2>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <StatTile label="Bills read" value={stats.processed} icon={FileText} />
          <StatTile
            label="Need checking"
            value={stats.needs_attention}
            subtext={stats.needs_attention > 0 ? "Check the figures before paying" : "All clear"}
            icon={AlertTriangle}
          />
          <StatTile label="Unpaid" value={stats.unpaid} icon={Send} />
          <StatTile label="Total spend" value={totalSpendFormatted} icon={TrendingUp} />
        </div>

        <PurchaseCharts
          vendorAnalysis={insights?.vendor_analysis || []}
          trend={insights?.monthly_spend?.map((m) => ({ month: m.period, spend: m.amount })) || []}
        />

        <GstTaxBar
          totalGst={insights?.overview?.total_gst || 0}
          cgst={insights?.gst_summary?.total_cgst || 0}
          sgst={insights?.gst_summary?.total_sgst || 0}
          igst={insights?.gst_summary?.total_igst || 0}
          billsCount={insights?.gst_summary?.bills_with_gst || 0}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <SectionCard title="Spend by vendor" icon={Wallet}>
            {insights?.vendor_analysis?.length ? (
              <div className="space-y-2">
                {insights.vendor_analysis.map((v) => (
                  <div key={v.id} className="flex items-center justify-between text-xs">
                    <span className="font-medium text-foreground truncate max-w-[140px]">
                      {v.name}
                    </span>
                    <span className="font-mono tabular-nums text-muted-foreground">
                      {formatINR(v.total_spend)} ({v.bills_count})
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">No vendor spend recorded yet.</p>
            )}
          </SectionCard>

          <SectionCard
            title="Duplicate bills"
            icon={AlertTriangle}
            tone={duplicatesCount > 0 ? "warning" : "default"}
          >
            <p className="font-display text-xl font-semibold tabular-nums">{duplicatesCount}</p>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {duplicatesCount === 0
                ? "No duplicate bills found."
                : "Possible duplicate bills held back for you to check."}
            </p>
          </SectionCard>
        </div>
      </section>
    </div>
  );
}
