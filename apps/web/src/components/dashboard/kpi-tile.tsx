import { ArrowDownRight, ArrowUpRight } from "@bop/icons";
import { cn } from "@bop/ui/lib/utils";
import Link from "next/link";

import { formatValue } from "@/config/dashboard";
import type { Kpi } from "@/config/dashboard";

/**
 * A single company KPI rendered as a crisp cell inside the overview strip:
 * label, live figure, month-over-month delta, and source. Flat control-plane
 * styling with zero stagger animation so telemetry scans immediately.
 */
export function KpiTile({ kpi }: { kpi: Kpi; index?: number }) {
  const display = formatValue(kpi.value, kpi.format);
  const hasValue = kpi.value !== null;
  const isError = kpi.status === "error";
  const change = kpi.deltaPct;
  const rose = change !== null && change >= 0;
  // Direction is read against what the metric means: expenses climbing is
  // not a win, so the colour follows `goodWhen`, not the sign.
  const isGood = rose === (kpi.goodWhen !== "down");

  const content = (
    <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-muted-foreground">{kpi.label}</span>
        {change !== null ? (
          <span
            className={cn(
              "inline-flex items-center gap-0.5 font-mono text-xs tabular-nums",
              isGood ? "text-success" : "text-destructive",
            )}
          >
            {rose ? (
              <ArrowUpRight aria-hidden className="size-3.5 shrink-0" />
            ) : (
              <ArrowDownRight aria-hidden className="size-3.5 shrink-0" />
            )}
            {Math.abs(change)}%
          </span>
        ) : null}
      </div>

      <span
        className={cn(
          "font-display text-2xl font-semibold tracking-tight tabular-nums",
          hasValue ? "text-foreground" : isError ? "text-warning" : "text-muted-foreground-subtle",
        )}
      >
        {display}
      </span>

      <span className={cn("text-xs", isError ? "text-warning" : "text-muted-foreground")}>
        {hasValue
          ? change !== null
            ? `${kpi.source} · vs last month`
            : kpi.source
          : isError
            ? `Couldn't load just now · ${kpi.source}`
            : `Awaiting first data · ${kpi.source}`}
      </span>
    </>
  );

  const cellClasses =
    "flex flex-col justify-between gap-1.5 px-4 py-3.5 transition-colors duration-(--duration-fast) ease-out-quart";

  if (kpi.href) {
    return (
      <Link
        href={kpi.href}
        className={cn(
          cellClasses,
          "hover:bg-accent/60 focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none",
        )}
      >
        {content}
      </Link>
    );
  }

  return <div className={cellClasses}>{content}</div>;
}
