"use client";

import Link from "next/link";
import { ExternalLink } from "@bop/icons";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@bop/ui/components/dialog";
import { Button } from "@bop/ui/components/button";
import { describeEntry, timelineHref } from "@/lib/audit-helpers";
import type { TimelineEntry } from "@/lib/audit-helpers";

interface CommitDiffDialogProps {
  entry: TimelineEntry | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const AREA_LABEL: Record<string, string> = {
  purchase: "Purchases",
  hr: "HR",
  documents: "Documents",
  assets: "Delivery challans",
  contracts: "Contracts",
  inventory: "Inventory",
  automation: "Automation",
};

/** "payment_status" → "Payment status". */
function fieldLabel(key: string): string {
  const words = key.replaceAll(/[_.]/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function fieldValue(value: unknown): string {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  return String(value);
}

/** One event from the Business timeline: what happened, when, and what
 * changed, in plain words, with a way into the record itself. */
export function CommitDiffDialog({ entry, open, onOpenChange }: CommitDiffDialogProps) {
  if (!entry) {
    return null;
  }

  const href = timelineHref(entry);
  const changes = Object.entries(entry.changes ?? {});
  const when = new Date(entry.created_at).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader className="space-y-1 border-b border-border pb-4">
          <p className="text-xs text-muted-foreground">
            {AREA_LABEL[entry.module] ?? fieldLabel(entry.module)} · {when}
            {entry.actor ? ` · ${entry.actor}` : ""}
          </p>
          <DialogTitle className="text-base font-semibold">{describeEntry(entry)}</DialogTitle>
          <DialogDescription className="sr-only">What changed in this event</DialogDescription>
        </DialogHeader>

        <section aria-labelledby="changes-heading" className="space-y-2">
          <h3 id="changes-heading" className="text-sm font-medium text-foreground">
            What changed
          </h3>
          {changes.length > 0 ? (
            <dl className="divide-y divide-border rounded-lg border border-border">
              {changes.map(([key, value]) => (
                <div
                  key={key}
                  className="grid grid-cols-[minmax(0,10rem)_1fr] gap-3 px-3 py-2 text-sm"
                >
                  <dt className="text-muted-foreground">{fieldLabel(key)}</dt>
                  <dd className="min-w-0 break-words text-foreground">{fieldValue(value)}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="text-sm text-muted-foreground">
              No details were recorded for this event.
            </p>
          )}
        </section>

        <div className="flex items-center justify-end gap-3 pt-2">
          <Button variant="outline" size="sm" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          {href ? (
            <Button size="sm" asChild>
              <Link href={href} className="inline-flex items-center gap-1.5">
                <span>Open record</span>
                <ExternalLink aria-hidden className="size-3.5" />
              </Link>
            </Button>
          ) : null}
        </div>
      </DialogContent>
    </Dialog>
  );
}
