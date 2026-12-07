"use client";

import { FileText, History } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { Card, CardContent, CardHeader, CardTitle } from "@bop/ui/components/card";
import { RecordHistory } from "@bop/ui/components/record-history";
import { useState } from "react";

import { formatInvoiceDate, formatRupees, TAX_MODE_LABELS } from "@/config/invoices";
import type { Invoice } from "@/config/invoices";

export function InvoiceDetailTabs({ invoice }: { invoice: Invoice }) {
  const [tab, setTab] = useState<"details" | "history">("details");

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 border-b border-border pb-3">
        <Button
          type="button"
          size="sm"
          variant={tab === "details" ? "secondary" : "ghost"}
          onClick={() => setTab("details")}
        >
          <FileText className="mr-1.5 size-3.5" aria-hidden />
          Details
        </Button>
        <Button
          type="button"
          size="sm"
          variant={tab === "history" ? "secondary" : "ghost"}
          onClick={() => setTab("history")}
        >
          <History className="mr-1.5 size-3.5" aria-hidden />
          History
        </Button>
      </div>

      {tab === "history" ? (
        <RecordHistory objectType="Invoice" objectId={invoice.id} />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Line items</CardTitle>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs text-muted-foreground">
                    <th className="py-2 pr-3 font-medium">Description</th>
                    <th className="py-2 pr-3 font-medium">HSN</th>
                    <th className="py-2 pr-3 text-right font-medium">Qty</th>
                    <th className="py-2 pr-3 text-right font-medium">Rate</th>
                    <th className="py-2 text-right font-medium">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {invoice.lines.map((line) => (
                    <tr key={line.position}>
                      <td className="py-2.5 pr-3 font-medium text-foreground">
                        {line.description}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-xs text-muted-foreground">
                        {line.hsn || "—"}
                      </td>
                      <td className="py-2.5 pr-3 text-right tabular-nums">
                        {line.quantity} {line.uom}
                      </td>
                      <td className="py-2.5 pr-3 text-right tabular-nums">
                        {formatRupees(line.rate)}
                      </td>
                      <td className="py-2.5 text-right font-medium tabular-nums">
                        {formatRupees(line.amount)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Billing summary</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <Row label="Consignee" value={invoice.consignee_name} />
              <Row label="Date" value={formatInvoiceDate(invoice.invoice_date)} />
              <Row label="GSTIN" value={invoice.gstin || "—"} mono />
              <Row label="Tax mode" value={TAX_MODE_LABELS[invoice.tax_mode]} />
              <Row label="Subtotal" value={formatRupees(invoice.subtotal)} mono />
              <Row label="Total" value={formatRupees(invoice.total)} mono strong />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

function Row({
  label,
  value,
  mono = false,
  strong = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
  strong?: boolean;
}) {
  return (
    <div className="flex items-center justify-between gap-4 py-1">
      <span className="text-muted-foreground">{label}</span>
      <span
        className={`text-right ${mono ? "font-mono tabular-nums" : ""} ${strong ? "font-semibold text-foreground" : "text-foreground"}`}
      >
        {value}
      </span>
    </div>
  );
}
