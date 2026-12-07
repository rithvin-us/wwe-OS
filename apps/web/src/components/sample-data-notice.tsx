"use client";

import { useTransition } from "react";
import { FlaskConical } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { toast } from "sonner";

import { setSampleDataAction } from "@/app/(platform)/settings/actions";

/**
 * Shown on every page while the Settings "Sample data" switch is on, so a
 * made-up figure is never mistaken for a real one. One tap turns it off.
 */
export function SampleDataNotice() {
  const [pending, startTransition] = useTransition();

  function turnOff() {
    startTransition(async () => {
      const result = await setSampleDataAction(false);
      if (!result.ok) {
        toast.error(result.message);
        return;
      }
      // A full load, so no screen keeps sample figures in its client cache.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- a full load on purpose: the session changed company, and no client cache may keep the other company's figures
      window.location.assign("/settings?tab=sample");
    });
  }

  return (
    <div
      role="status"
      className="mb-6 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-warning/40 bg-warning/10 px-4 py-3 text-sm"
    >
      <FlaskConical aria-hidden className="size-4 shrink-0 text-warning" />
      <p className="min-w-0 flex-1">
        <span className="font-medium text-foreground">Sample data.</span>{" "}
        <span className="text-muted-foreground">
          Every record you see is made up. Your company&apos;s records are untouched.
        </span>
      </p>
      <Button size="sm" variant="secondary" onClick={turnOff} disabled={pending}>
        {pending ? "Switching back…" : "Back to my company"}
      </Button>
    </div>
  );
}
