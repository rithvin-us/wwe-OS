"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** Never refresh more often than this, whatever triggers it. */
const MIN_GAP_MS = 30_000;

function isInputActive(): boolean {
  const active = document.activeElement;
  if (!active) {
    return false;
  }
  const tag = active.tagName.toUpperCase();
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
    return true;
  }
  return "isContentEditable" in active && (active as HTMLElement).isContentEditable;
}

function isDialogOpen(): boolean {
  return document.querySelector('[role="dialog"], [role="alertdialog"]') !== null;
}

/**
 * Re-renders the current page's server components so data that changed
 * elsewhere (a bill sent to the Telegram bot, an approval decided on the phone)
 * shows up without a manual reload.
 *
 * - Always: once when the tab becomes visible again after being hidden.
 * - With `intervalMs`: also on that interval while the tab is visible. Only
 *   pages that receive data from outside the browser should pass one.
 *
 * Refreshes are skipped while the operator is typing or a dialog is open, and
 * are never closer together than 30 seconds. Each refresh re-runs every
 * server fetch on the page, so this is deliberately slow; it replaces a
 * 5-second loop that cost about 100 backend calls a minute per open tab.
 */
export function LiveRefresh({ intervalMs }: { intervalMs?: number }) {
  const router = useRouter();

  useEffect(() => {
    let last = Date.now();

    function refresh() {
      if (document.visibilityState !== "visible") {
        return;
      }
      if (isInputActive() || isDialogOpen()) {
        return;
      }
      if (Date.now() - last < MIN_GAP_MS) {
        return;
      }
      last = Date.now();
      router.refresh();
    }

    document.addEventListener("visibilitychange", refresh);
    const timer = intervalMs ? setInterval(refresh, Math.max(intervalMs, MIN_GAP_MS)) : undefined;

    return () => {
      document.removeEventListener("visibilitychange", refresh);
      if (timer) {
        clearInterval(timer);
      }
    };
  }, [router, intervalMs]);

  return null;
}
