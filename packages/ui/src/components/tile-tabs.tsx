import type { LucideIcon } from "@bop/icons";
import * as React from "react";

import { cn } from "../lib/utils";

/**
 * A row of large tabs: icon, label and a one-line description. Used where a
 * page switches between a few sections (Settings, Maintenance, the Focus /
 * Approvals / Deadlines / Assistant pages). The active tab is a card surface
 * on a hairline; nothing glows.
 */
function TileTabs({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="tile-tabs"
      className={cn("grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5", className)}
      {...props}
    />
  );
}

interface TileTabProps extends Omit<React.ComponentProps<"button">, "children"> {
  active: boolean;
  icon: LucideIcon;
  label: string;
  description?: string;
  /** Render the tab inside the single child (for example a `Link`) instead of a button. */
  asChild?: boolean;
  children?: React.ReactElement;
}

function TileTab({
  active,
  icon: Icon,
  label,
  description,
  asChild = false,
  children,
  className,
  ...props
}: TileTabProps) {
  const body = (
    <>
      <Icon className={cn("mt-0.5 size-4 shrink-0", active && "text-primary")} />
      <span className="min-w-0">
        <span className="block truncate text-sm font-medium">{label}</span>
        {description ? (
          <span className="block truncate text-xs text-muted-foreground">{description}</span>
        ) : null}
      </span>
    </>
  );
  const classes = cn(
    "flex items-start gap-3 rounded-lg border p-3 text-left transition-colors duration-(--duration-fast) ease-out-quart focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
    active
      ? "border-border bg-card text-foreground"
      : "border-transparent text-muted-foreground hover:bg-muted/60 hover:text-foreground",
    className,
  );

  if (
    asChild &&
    React.isValidElement<{ className?: string; children?: React.ReactNode }>(children)
  ) {
    return React.cloneElement(children, { className: classes, children: body });
  }
  return (
    <button
      type="button"
      data-slot="tile-tab"
      data-active={active}
      aria-pressed={active}
      className={classes}
      {...props}
    >
      {body}
    </button>
  );
}

export { TileTab, TileTabs };
