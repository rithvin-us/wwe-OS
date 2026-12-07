import * as React from "react";

import { cn } from "@bop/ui/lib/utils";

/**
 * Read view of a record: label on the left, value on the right, hairline
 * between rows; stacks on a phone. A setting reads here and is changed only
 * after the section's Edit button, so a stray tap never edits it.
 */
function DetailList({ className, ...props }: React.ComponentProps<"dl">) {
  return (
    <dl
      data-slot="detail-list"
      className={cn("divide-y divide-border text-sm", className)}
      {...props}
    />
  );
}

function DetailItem({
  label,
  children,
  mono = false,
  className,
}: {
  label: string;
  children?: React.ReactNode;
  /** IDs, codes and numbers (GSTIN, time zone) read in the mono face. */
  mono?: boolean;
  className?: string;
}) {
  const empty = children === undefined || children === null || children === "";
  return (
    <div
      data-slot="detail-item"
      className={cn("grid gap-1 py-3 sm:grid-cols-[minmax(0,14rem)_1fr] sm:gap-6", className)}
    >
      <dt className="text-muted-foreground">{label}</dt>
      <dd
        className={cn(
          "min-w-0 break-words",
          empty ? "text-muted-foreground" : "text-foreground",
          mono && !empty && "font-mono text-[13px] tabular-nums",
        )}
      >
        {empty ? "Not set" : children}
      </dd>
    </div>
  );
}

export { DetailItem, DetailList };
