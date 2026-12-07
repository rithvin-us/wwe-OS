"use client";

import { Button } from "@bop/ui/components/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@bop/ui/components/card";
import { Input } from "@bop/ui/components/input";
import { Label } from "@bop/ui/components/label";
import { useState, useTransition } from "react";

import { updateImpactBaselineAction } from "@/app/(platform)/settings/actions";
import type { ImpactBaseline } from "@/lib/impact";

function toNumericOrNull(raw: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) {
    return null;
  }
  const n = Number(trimmed);
  return Number.isFinite(n) && n >= 0 ? n : null;
}

export function ImpactBaselineCard({ baseline }: { baseline: ImpactBaseline | null }) {
  const [billMinutes, setBillMinutes] = useState(baseline?.bill_minutes ?? "");
  const [invoiceMinutes, setInvoiceMinutes] = useState(baseline?.invoice_minutes ?? "");
  const [attendanceMinutes, setAttendanceMinutes] = useState(baseline?.attendance_minutes ?? "");
  const [payrollMinutes, setPayrollMinutes] = useState(baseline?.payroll_minutes ?? "");
  const [status, setStatus] = useState<{ ok: boolean; message: string } | null>(null);
  const [pending, startTransition] = useTransition();

  function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setStatus(null);
    startTransition(async () => {
      const res = await updateImpactBaselineAction({
        bill_minutes: toNumericOrNull(String(billMinutes)),
        invoice_minutes: toNumericOrNull(String(invoiceMinutes)),
        attendance_minutes: toNumericOrNull(String(attendanceMinutes)),
        payroll_minutes: toNumericOrNull(String(payrollMinutes)),
      });
      setStatus(res);
    });
  }

  return (
    <Card>
      <CardHeader className="border-b border-border/40 pb-4">
        <CardTitle className="text-base font-semibold">How long these take by hand</CardTitle>
        <CardDescription>
          Record how long a task takes when entered by hand so Home analytics can calculate
          baseline-backed time saved. Guide: time 10 manual entries on a stopwatch and enter the
          average minutes per item — leave fields blank until measured.
        </CardDescription>
      </CardHeader>
      <CardContent className="pt-6">
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="baseline-bill">Purchase bill (min / bill)</Label>
              <Input
                id="baseline-bill"
                type="number"
                step="0.1"
                min="0"
                placeholder="Not measured"
                value={billMinutes}
                onChange={(e) => setBillMinutes(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="baseline-invoice">Sales invoice import (min / invoice)</Label>
              <Input
                id="baseline-invoice"
                type="number"
                step="0.1"
                min="0"
                placeholder="Not measured"
                value={invoiceMinutes}
                onChange={(e) => setInvoiceMinutes(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="baseline-attendance">Daily attendance mark (min / check-in)</Label>
              <Input
                id="baseline-attendance"
                type="number"
                step="0.1"
                min="0"
                placeholder="Not measured"
                value={attendanceMinutes}
                onChange={(e) => setAttendanceMinutes(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="baseline-payroll">Monthly payroll run (min / run)</Label>
              <Input
                id="baseline-payroll"
                type="number"
                step="0.1"
                min="0"
                placeholder="Not measured"
                value={payrollMinutes}
                onChange={(e) => setPayrollMinutes(e.target.value)}
              />
            </div>
          </div>

          <div className="flex items-center justify-between gap-3 pt-2">
            {status ? (
              <p className={status.ok ? "text-xs text-success" : "text-xs text-destructive"}>
                {status.message}
              </p>
            ) : (
              <span className="text-xs text-muted-foreground">
                Empty fields never display guessed numbers.
              </span>
            )}
            <Button type="submit" disabled={pending} size="sm">
              {pending ? "Saving…" : "Save baseline"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
