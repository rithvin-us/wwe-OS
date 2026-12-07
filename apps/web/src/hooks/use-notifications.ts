"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";

import type { NotificationRecord } from "@/lib/notifications-constants";

const NOTIFICATIONS_KEY = ["notifications"] as const;
const POLL_MS = 20_000;

interface NotificationsPayload {
  items: NotificationRecord[];
  unread: number;
}

async function fetchNotifications(): Promise<NotificationsPayload> {
  const response = await fetch("/api/notifications", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Notifications failed to load (${response.status}).`);
  }
  return (await response.json()) as NotificationsPayload;
}

/**
 * The one notifications feed. The bell and the activity ticker both read this
 * query, so they poll together and can never disagree about what's new.
 */
export function useNotifications() {
  return useQuery({
    queryKey: NOTIFICATIONS_KEY,
    queryFn: fetchNotifications,
    refetchInterval: POLL_MS,
  });
}

export function useRefreshNotifications() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: NOTIFICATIONS_KEY });
}
