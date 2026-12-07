"use client";

import { AlertTriangle, Bell } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { Separator } from "@bop/ui/components/separator";
import { Popover, PopoverContent, PopoverTrigger } from "@bop/ui/components/popover";
import Link from "next/link";
import { toast } from "sonner";

import { useNotifications, useRefreshNotifications } from "@/hooks/use-notifications";
import { formatRelative, notificationHref } from "@/lib/notifications-constants";

/**
 * The one notification center. Every app publishes into this surface — no app
 * ships its own bell. The dedicated /notifications page is the fuller view of
 * this same system, not a second center.
 */
export function NotificationCenter() {
  const { data, isError, refetch } = useNotifications();
  const refresh = useRefreshNotifications();
  const items = data?.items ?? [];
  const unread = data?.unread ?? 0;

  async function mark(url: string) {
    try {
      const response = await fetch(url, { method: "POST" });
      if (!response.ok) {
        throw new Error(String(response.status));
      }
    } catch {
      toast.error("Couldn't mark as read. Try again in a moment.");
    }
    void refresh();
  }

  const markAll = () => mark("/api/notifications/read-all");
  const markOne = (id: string) => mark(`/api/notifications/${id}/read`);

  return (
    <Popover
      onOpenChange={(open) => {
        if (open) {
          void refetch();
        }
      }}
    >
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={unread > 0 ? `Notifications, ${unread} unread` : "Notifications"}
          className="relative"
        >
          <Bell aria-hidden className="size-4" />
          {unread > 0 ? (
            <span
              aria-hidden
              className="absolute -top-0.5 -right-0.5 flex size-4 items-center justify-center rounded-full bg-destructive text-[10px] font-medium text-destructive-foreground tabular-nums"
            >
              {unread > 9 ? "9+" : unread}
            </span>
          ) : null}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 p-0">
        <div className="flex items-center justify-between px-4 py-3">
          <p className="text-sm font-medium">Notifications</p>
          {unread > 0 ? (
            <Button variant="ghost" size="xs" onClick={() => void markAll()}>
              Mark all read
            </Button>
          ) : null}
        </div>
        <Separator />
        {isError && items.length === 0 ? (
          <div className="flex flex-col items-center gap-1.5 px-6 py-8 text-center">
            <AlertTriangle aria-hidden className="mb-1 size-5 text-warning" />
            <p className="text-sm font-medium">Couldn&apos;t load notifications</p>
            <p className="text-xs text-muted-foreground">Check your connection, then try again.</p>
            <Button variant="outline" size="sm" className="mt-2" onClick={() => void refetch()}>
              Try again
            </Button>
          </div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center gap-1.5 px-6 py-8 text-center">
            <Bell aria-hidden className="mb-1 size-5 text-muted-foreground" />
            <p className="text-sm font-medium">You&apos;re all caught up</p>
            <p className="text-xs text-muted-foreground">Updates from your apps appear here.</p>
          </div>
        ) : (
          <div className="max-h-80 divide-y divide-border overflow-y-auto">
            {items.map((item) => {
              const href = notificationHref(item);
              const body = (
                <div className="flex items-start gap-2.5 px-4 py-3 text-left">
                  <span
                    aria-hidden
                    className={`mt-1.5 size-1.5 shrink-0 rounded-full ${
                      item.status === "unread" ? "bg-primary" : "bg-transparent"
                    }`}
                  />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-foreground">{item.title}</p>
                    {item.body ? (
                      <p className="line-clamp-2 text-xs text-muted-foreground">{item.body}</p>
                    ) : null}
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      {formatRelative(item.created_at)}
                    </p>
                  </div>
                </div>
              );
              return href ? (
                <Link
                  key={item.id}
                  href={href}
                  onClick={() => void markOne(item.id)}
                  className="block transition-colors hover:bg-accent"
                >
                  {body}
                </Link>
              ) : (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => void markOne(item.id)}
                  className="block w-full transition-colors hover:bg-accent"
                >
                  {body}
                </button>
              );
            })}
          </div>
        )}
        <Separator />
        <div className="p-2">
          <Button variant="ghost" size="sm" asChild className="w-full">
            <Link href="/notifications">View all notifications</Link>
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}
