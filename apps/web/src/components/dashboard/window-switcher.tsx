import { CalendarDays } from "@bop/icons";
import { cn } from "@bop/ui/lib/utils";
import Link from "next/link";

import { DASHBOARD_WINDOWS } from "@/config/dashboard";
import type { DashboardWindow } from "@/config/dashboard";

/**
 * Compact segmented time-range selector for the overview control plane.
 * Uses URL search params so Server Components re-query with zero client
 * waterfall.
 */
export function WindowSwitcher({ current }: { current: DashboardWindow }) {
  return (
    <div
      role="group"
      aria-label="Time range"
      className="inline-flex h-9 items-center gap-0.5 rounded-lg border border-border bg-card p-1"
    >
      <CalendarDays aria-hidden className="mx-1.5 size-4 text-muted-foreground" />
      {DASHBOARD_WINDOWS.map((item) => {
        const active = item.value === current;
        return (
          <Link
            key={item.value}
            href={item.value === "6m" ? "/" : `/?window=${item.value}`}
            aria-current={active ? "true" : undefined}
            title={item.description}
            className={cn(
              "rounded-md px-2.5 py-1 text-xs tabular-nums transition-colors duration-(--duration-fast) focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none",
              active
                ? "bg-accent font-medium text-foreground"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {item.description}
          </Link>
        );
      })}
    </div>
  );
}
