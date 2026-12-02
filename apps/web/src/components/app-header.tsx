"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { PanelLeft, PanelLeftClose, Search } from "@bop/icons";
import { Button } from "@bop/ui/components/button";

import { ActivityTicker } from "@/components/activity-ticker";
import { NotificationCenter } from "@/components/notification-center";
import { QuickActionsMenu } from "@/components/quick-actions-menu";
import { SignOutButton } from "@/components/sign-out-button";
import { ThemeToggle } from "@/components/theme-toggle";

const noopSubscribe = () => () => {};

/**
 * The one header. Fixed height from the design system; hosts search,
 * notifications, live time, user status, and the theme switch.
 */
export function AppHeader({
  onOpenPalette,
  onOpenMobileNav,
  onToggleSidebar,
  sidebarCollapsed,
  accountName,
}: {
  onOpenPalette: () => void;
  onOpenMobileNav: () => void;
  onToggleSidebar?: () => void;
  sidebarCollapsed?: boolean;
  accountName: string | null;
}) {
  const [timeString, setTimeString] = useState<string>("");
  // The platform never changes during a session: no subscription needed. The
  // server snapshot is "Ctrl K"; Apple devices switch to ⌘K after hydration.
  const paletteKey = useSyncExternalStore(
    noopSubscribe,
    () => (/Mac|iPhone|iPad/.test(navigator.userAgent) ? "⌘K" : "Ctrl K"),
    () => "Ctrl K",
  );

  useEffect(() => {
    function updateClock() {
      const d = new Date();
      const datePart = d.toLocaleDateString("en-US", {
        weekday: "short",
        day: "2-digit",
        month: "short",
        year: "numeric",
      });
      const timePart = d.toLocaleTimeString("en-US", {
        hour: "2-digit",
        minute: "2-digit",
        hour12: true,
      });
      setTimeString(`${datePart}, ${timePart}`);
    }
    updateClock();
    // Minute precision, so a 15s tick is enough to stay on time.
    const interval = setInterval(updateClock, 15_000);
    return () => clearInterval(interval);
  }, []);

  return (
    <header
      className="sticky top-0 z-20 flex h-(--layout-header-height) shrink-0 items-center gap-3 border-b border-border bg-background/95 px-4 backdrop-blur supports-[backdrop-filter]:bg-background/80 max-md:backdrop-blur-none max-md:bg-background md:px-6"
      style={{
        height: "calc(var(--layout-header-height) + env(safe-area-inset-top))",
        paddingTop: "env(safe-area-inset-top)",
      }}
    >
      {/* Mobile nav toggle */}
      <Button
        variant="ghost"
        size="icon-sm"
        className="lg:hidden"
        aria-label="Open navigation"
        onClick={onOpenMobileNav}
      >
        <PanelLeft aria-hidden className="size-4" />
      </Button>

      {/* Desktop sidebar toggle */}
      {onToggleSidebar && (
        <Button
          variant="ghost"
          size="icon-sm"
          className="hidden lg:inline-flex"
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          onClick={onToggleSidebar}
        >
          {sidebarCollapsed ? (
            <PanelLeft aria-hidden className="size-4" />
          ) : (
            <PanelLeftClose aria-hidden className="size-4" />
          )}
        </Button>
      )}

      <button
        type="button"
        onClick={onOpenPalette}
        className="flex h-8 w-full max-w-xs items-center gap-2 rounded-md border border-input bg-card px-3 text-xs text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        <Search aria-hidden className="size-3.5" />
        <span className="flex-1 text-left">Search</span>
        <kbd className="pointer-events-none hidden rounded-sm border border-border bg-muted px-1.5 font-mono text-[10px] text-muted-foreground sm:inline-block">
          {paletteKey}
        </kbd>
      </button>

      <span
        className="hidden items-center gap-2 font-mono text-xs text-muted-foreground sm:flex"
        title="Data on every page refreshes every 5 seconds"
      >
        <span aria-hidden className="size-1.5 bg-success" />
        Live
      </span>

      <div className="ml-auto flex items-center gap-2">
        <ActivityTicker />

        {timeString && (
          <time className="hidden px-2 font-mono text-xs text-muted-foreground tabular-nums lg:block">
            {timeString}
          </time>
        )}

        {accountName && (
          <span
            className="hidden max-w-40 truncate px-2 text-sm text-foreground sm:block"
            title={`Signed in as ${accountName}`}
          >
            {accountName}
          </span>
        )}

        <QuickActionsMenu />
        <NotificationCenter />
        <ThemeToggle />
        <SignOutButton />
      </div>
    </header>
  );
}
