"use client";

import { useState } from "react";
import { FileText, Wallet, Send } from "@bop/icons";
import { LiveRefresh } from "@/components/live-refresh";
import { BillsTable } from "@/app/(platform)/purchase/bills-table";
import { VendorsPanel } from "@/app/(platform)/purchase/vendors-panel";
import type { PurchaseBill, Vendor } from "@/lib/purchase";
import type { Tag } from "@/lib/tags";

type BillFilter = "all" | "review" | "unpaid";

const TAB_CLASS =
  "flex min-h-9 items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors cursor-pointer focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none";

export function PurchasesViewToggle({
  bills,
  vendors,
  allTags,
}: {
  bills: PurchaseBill[];
  vendors: Vendor[];
  allTags: Tag[];
}) {
  const [activeTab, setActiveTab] = useState<"bills" | "vendors">("bills");
  const reviewCount = bills.filter((bill) => bill.status === "needs_attention").length;
  const unpaidCount = bills.filter((bill) => bill.payment_status === "unpaid").length;
  // Open on the work: if bills need checking, show those first.
  const [filter, setFilter] = useState<BillFilter>(reviewCount > 0 ? "review" : "all");
  const shownBills =
    filter === "review"
      ? bills.filter((bill) => bill.status === "needs_attention")
      : filter === "unpaid"
        ? bills.filter((bill) => bill.payment_status === "unpaid")
        : bills;

  const filters: Array<{ key: BillFilter; label: string; count: number }> = [
    { key: "review", label: "Needs checking", count: reviewCount },
    { key: "unpaid", label: "Unpaid", count: unpaidCount },
    { key: "all", label: "All bills", count: bills.length },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div className="flex items-center gap-1.5 rounded-xl border border-border bg-muted/60 p-1">
          <button
            type="button"
            aria-pressed={activeTab === "bills"}
            onClick={() => setActiveTab("bills")}
            className={`${TAB_CLASS} ${
              activeTab === "bills"
                ? "border border-border bg-background text-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <FileText aria-hidden className="size-4" />
            Bills ({bills.length})
          </button>

          <button
            type="button"
            aria-pressed={activeTab === "vendors"}
            onClick={() => setActiveTab("vendors")}
            className={`${TAB_CLASS} ${
              activeTab === "vendors"
                ? "border border-border bg-background text-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Wallet aria-hidden className="size-4" />
            Vendors ({vendors.length})
          </button>
        </div>
      </div>

      {/* Tab 1: Purchase Bills */}
      {activeTab === "bills" && (
        <section className="space-y-3">
          {/* Bills arrive from the Telegram bot, outside this browser. */}
          <LiveRefresh intervalMs={30_000} />
          <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Show bills">
            {filters.map((option) => (
              <button
                key={option.key}
                type="button"
                aria-pressed={filter === option.key}
                onClick={() => setFilter(option.key)}
                className={`inline-flex min-h-9 items-center gap-1.5 rounded-full border px-3 text-sm transition-colors focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none ${
                  filter === option.key
                    ? "border-primary bg-primary/10 font-medium text-foreground"
                    : "border-border text-muted-foreground hover:text-foreground"
                }`}
              >
                {option.label}
                <span className="tabular-nums">{option.count}</span>
              </button>
            ))}
          </div>
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <Send aria-hidden className="size-3.5" />
            Send a bill photo or PDF to the Telegram bot and it is read in automatically.
          </p>
          <BillsTable bills={shownBills} allTags={allTags} />
        </section>
      )}

      {/* Tab 2: Vendors Directory */}
      {activeTab === "vendors" && (
        <section>
          <VendorsPanel vendors={vendors} />
        </section>
      )}
    </div>
  );
}
