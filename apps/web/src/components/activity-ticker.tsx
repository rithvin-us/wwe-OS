"use client";

import Link from "next/link";
import { Radio } from "@bop/icons";

import { useNotifications } from "@/hooks/use-notifications";
import { formatRelative, notificationHref } from "@/lib/notifications-constants";

/**
 * Ambient "the company is alive" pointer — the freshest event, always
 * linking into an existing surface (its own href, or the Business Timeline).
 * Read-only: no unread count, no mark-as-read, no popover — that state lives
 * in NotificationCenter alone, so this never becomes a second bell.
 */
export function ActivityTicker() {
  const { data } = useNotifications();
  const latest = data?.items[0] ?? null;

  if (!latest) {
    return null;
  }

  return (
    <Link
      href={notificationHref(latest) ?? "/timeline"}
      className="hidden min-w-0 max-w-[15rem] items-center gap-2 rounded-md border border-border bg-card px-2.5 py-1 text-xs transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none xl:flex"
    >
      <span aria-hidden className="size-1.5 shrink-0 rounded-full bg-primary" />
      <span className="truncate text-muted-foreground">
        <span className="font-medium text-foreground">{latest.title}</span>
        {" · "}
        {formatRelative(latest.created_at)}
      </span>
      <Radio aria-hidden className="size-3 shrink-0 text-muted-foreground" />
    </Link>
  );
}
