"use client";

import { RefreshCw, Search } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { useRouter } from "next/navigation";
import { useSyncExternalStore, useTransition } from "react";

import { OPEN_PALETTE_EVENT } from "@/components/command-palette";

function Keycap({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded-sm border border-border bg-card px-1.5 font-mono text-xs text-muted-foreground">
      {children}
    </kbd>
  );
}

/**
 * The dashboard's hero search. It looks like a field but opens the one
 * command palette, so there is never a second search surface.
 */
const noopSubscribe = () => () => {};

export function HomeSearch() {
  // Server renders "Ctrl"; Apple devices switch to ⌘ after hydration.
  const modifier = useSyncExternalStore(
    noopSubscribe,
    () => (/Mac|iPhone|iPad/.test(navigator.userAgent) ? "⌘" : "Ctrl"),
    () => "Ctrl",
  );
  return (
    <div className="rounded-xl border border-border bg-muted/60 p-1">
      <button
        type="button"
        onClick={() => window.dispatchEvent(new Event(OPEN_PALETTE_EVENT))}
        className="flex h-11 w-full items-center gap-3 rounded-lg border border-border bg-card px-3 text-left text-sm text-muted-foreground transition-colors duration-(--duration-fast) hover:border-ring/40 focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none"
      >
        <Search aria-hidden className="size-4 shrink-0" />
        <span className="flex-1">Search</span>
        <span className="hidden items-center gap-1 sm:flex">
          <Keycap>{modifier}</Keycap>
          <Keycap>K</Keycap>
        </span>
      </button>
    </div>
  );
}

/** Re-fetches the dashboard's server data in place. */
export function RefreshButton() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label="Refresh figures"
      title="Refresh figures"
      disabled={pending}
      onClick={() => startTransition(() => router.refresh())}
    >
      <RefreshCw aria-hidden className={pending ? "size-4 animate-spin" : "size-4"} />
    </Button>
  );
}
