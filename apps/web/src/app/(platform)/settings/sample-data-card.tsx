"use client";

import { useState, useTransition } from "react";
import { Label } from "@bop/ui/components/label";
import { Switch } from "@bop/ui/components/switch";
import { toast } from "sonner";

import { setSampleDataAction } from "@/app/(platform)/settings/actions";
import { SettingsSection } from "@/app/(platform)/settings/settings-section";

const CONTENTS = [
  ["People", "12 employees, two months of attendance and last month's payroll"],
  ["Purchases", "13 bills from 5 suppliers, two waiting for approval"],
  ["Invoices", "14 invoices to 4 customers, one overdue"],
  ["Delivery challans", "5 challans across 3 sites"],
  ["Documents and contracts", "5 documents and 5 contracts, one due for renewal"],
] as const;

/**
 * The switch behind `lib/auth/sample-session.ts`: shows the platform as a
 * working company, in a separate sample company that never touches the
 * operator's records.
 */
export function SampleDataCard({ on }: { on: boolean }) {
  const [checked, setChecked] = useState(on);
  const [pending, startTransition] = useTransition();

  function toggle(next: boolean) {
    setChecked(next);
    startTransition(async () => {
      const result = await setSampleDataAction(next);
      if (!result.ok) {
        setChecked(!next);
        toast.error(result.message);
        return;
      }
      // A full load on purpose: the session changed company, so every screen
      // and client cache starts over.
      window.location.assign(next ? "/" : "/settings?tab=sample");
    });
  }

  return (
    <SettingsSection
      title="Sample data"
      description="See how the platform looks once a company is running in it."
    >
      <div className="flex items-start justify-between gap-4 py-3">
        <div className="space-y-1">
          <Label htmlFor="sample-switch">Show sample data</Label>
          <p className="text-xs text-muted-foreground" aria-live="polite">
            {pending
              ? checked
                ? "Opening the sample company. The first time takes a few seconds."
                : "Going back to your company."
              : checked
                ? "On. Every page is showing the sample company."
                : "Off. You are looking at your own records."}
          </p>
        </div>
        <Switch id="sample-switch" checked={checked} disabled={pending} onCheckedChange={toggle} />
      </div>
      <div className="border-t border-border py-3">
        <p className="mb-2 text-xs text-muted-foreground">What the sample company holds</p>
        <ul className="divide-y divide-border text-sm">
          {CONTENTS.map(([area, detail]) => (
            <li
              key={area}
              className="grid gap-1 py-2.5 sm:grid-cols-[minmax(0,14rem)_1fr] sm:gap-6"
            >
              <span className="text-foreground">{area}</span>
              <span className="text-muted-foreground">{detail}</span>
            </li>
          ))}
        </ul>
      </div>
      <p className="border-t border-border py-3 text-xs text-muted-foreground">
        It is a separate company. Nothing you open, change or delete while it is on reaches your
        records, and switching it off takes you straight back.
      </p>
    </SettingsSection>
  );
}
