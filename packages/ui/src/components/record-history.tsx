"use client";

import { History } from "@bop/icons";
import * as React from "react";

import { cn } from "../lib/utils";

export interface RecordHistoryEntry {
  id: string;
  actor_name?: string;
  action: string;
  module: string;
  object_type: string;
  object_id: string;
  changes: Record<string, unknown>;
  created_at: string;
}

interface DiffChange {
  from?: unknown;
  to?: unknown;
  redacted?: boolean;
}

const FIELD_LABELS: Record<string, string> = {
  seller_name: "Vendor",
  vendor: "Vendor",
  total_rate: "Amount",
  total: "Amount",
  subtotal: "Subtotal",
  tax_amount: "Tax",
  invoice_number: "Invoice number",
  invoice_date: "Invoice date",
  purchase_date: "Purchase date",
  due_date: "Due date",
  gst_number: "GSTIN",
  gstin: "GSTIN",
  payment_status: "Payment status",
  payment_reference: "Payment reference",
  approval_status: "Approval status",
  approved_by: "Approved by",
  status: "Status",
  salary: "Salary",
  bank_account: "Bank account",
  ifsc_code: "IFSC code",
  pf_number: "PF number",
  uan: "UAN",
  esic_number: "ESIC number",
  designation: "Designation",
  department: "Department",
  consignee_name: "Consignee",
  cancellation_reason: "Cancellation reason",
};

const MONEY_FIELDS = new Set([
  "total_rate",
  "total",
  "subtotal",
  "tax_amount",
  "cgst",
  "sgst",
  "igst",
]);

function fieldLabel(key: string): string {
  if (FIELD_LABELS[key]) {
    return FIELD_LABELS[key];
  }
  return key.replaceAll("_", " ").replace(/^\w/, (c) => c.toUpperCase());
}

function formatDiffValue(key: string, val: unknown): string {
  if (val === null || val === undefined || val === "") {
    return "empty";
  }
  if (MONEY_FIELDS.has(key) && !Number.isNaN(Number(val))) {
    return `₹${Number(val).toLocaleString("en-IN")}`;
  }
  if (typeof val === "object") {
    return JSON.stringify(val);
  }
  return String(val);
}

function formatTimestamp(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) {
    return iso;
  }
  return dt.toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function humanizeAction(action: string): string {
  const parts = action.split(".");
  return (parts[parts.length - 1] || action).replaceAll("_", " ");
}

function isDiffChange(val: unknown): val is DiffChange {
  return (
    typeof val === "object" && val !== null && ("from" in val || "to" in val || "redacted" in val)
  );
}

export function formatHistoryLines(entry: RecordHistoryEntry): string[] {
  const actor = entry.actor_name || "System";
  const stamp = formatTimestamp(entry.created_at);
  const changes = entry.changes || {};
  const lines: string[] = [];

  for (const [key, raw] of Object.entries(changes)) {
    if (key === "corrected_fields" || key === "correction_count" || key === "revision") {
      continue;
    }
    if (!isDiffChange(raw)) {
      continue;
    }

    const label = fieldLabel(key);
    if (raw.redacted) {
      lines.push(`${label} was updated · ${stamp}`);
    } else {
      const fromText = formatDiffValue(key, raw.from);
      const toText = formatDiffValue(key, raw.to);
      lines.push(`${actor} changed ${label} from ${fromText} to ${toText} · ${stamp}`);
    }
  }

  if (lines.length === 0) {
    lines.push(`${actor} ${humanizeAction(entry.action)} · ${stamp}`);
  }
  return lines;
}

export interface RecordHistoryProps {
  objectType: string;
  objectId: string;
  endpoint?: string;
  className?: string;
}

export function RecordHistory({
  objectType,
  objectId,
  endpoint = "/api/audit",
  className,
}: RecordHistoryProps) {
  const [entries, setEntries] = React.useState<RecordHistoryEntry[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!objectType || !objectId) {
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    const params = new URLSearchParams({ object_type: objectType, object_id: objectId });
    fetch(`${endpoint}?${params.toString()}`)
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return res.json();
      })
      .then((json) => {
        if (cancelled) {
          return;
        }
        const rows = Array.isArray(json?.data) ? json.data : [];
        setEntries(rows);
      })
      .catch(() => {
        if (!cancelled) {
          setError("Could not load history.");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [objectType, objectId, endpoint]);

  if (loading) {
    return (
      <div className={cn("space-y-2 py-4", className)}>
        <div className="h-10 animate-pulse rounded-md bg-muted/50" />
        <div className="h-10 animate-pulse rounded-md bg-muted/50" />
      </div>
    );
  }

  if (error) {
    return (
      <div
        className={cn(
          "rounded-lg border border-border bg-card p-4 text-xs text-muted-foreground",
          className,
        )}
      >
        {error}
      </div>
    );
  }

  if (entries.length === 0) {
    return (
      <div
        className={cn(
          "flex flex-col items-center justify-center rounded-lg border border-border bg-card p-6 text-center",
          className,
        )}
      >
        <History className="mb-2 size-5 text-muted-foreground" aria-hidden />
        <p className="text-sm font-medium text-foreground">No changes recorded yet</p>
        <p className="mt-1 text-xs text-muted-foreground">
          Edits, approvals, and status updates for this record appear here.
        </p>
      </div>
    );
  }

  return (
    <ul className={cn("divide-y divide-border rounded-lg border border-border bg-card", className)}>
      {entries.map((entry) => {
        const lines = formatHistoryLines(entry);
        return (
          <li key={entry.id} className="space-y-1 p-3 text-xs">
            {lines.map((line, idx) => (
              <p key={idx} className="break-words text-foreground leading-relaxed">
                {line}
              </p>
            ))}
          </li>
        );
      })}
    </ul>
  );
}
