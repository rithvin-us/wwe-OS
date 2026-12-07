"use client";

import { ScrollArea } from "@bop/ui/components/scroll-area";
import { cn } from "@bop/ui/lib/utils";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight } from "@bop/icons";
import { useEffect, useState } from "react";

import { COMPANY } from "@/config/company";
import { NAVIGATION } from "@/config/navigation";
import type { NavItem } from "@/config/navigation";

interface NavBadges {
  purchase: number;
}

type PlatformState = "operational" | "degraded" | "down";

/** Footer indicator copy + dot colour per real backend state. Never
 * optimistic: until the first probe resolves the state is unknown, and an
 * unreachable kernel reads as "Offline", not "Connected". */
const STATUS_PRESENTATION: Record<PlatformState, { label: string; dot: string }> = {
  operational: { label: "Connected", dot: "bg-success" },
  degraded: { label: "Degraded", dot: "bg-warning" },
  down: { label: "Offline", dot: "bg-destructive" },
};

/** Nav item name -> badge count key. Only areas with a real wired count get
 * one — no guessed numbers for modules without a backend source yet. */
const BADGE_BY_NAME: Record<string, keyof NavBadges> = {
  Purchases: "purchase",
};

function isActive(href: string, pathname: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

const ROW =
  "relative flex h-9 w-full items-center rounded-md pointer-coarse:h-11 text-sm transition-colors duration-(--duration-fast) focus-visible:ring-[3px] focus-visible:ring-sidebar-ring focus-visible:outline-none";

/**
 * One sidebar entry. An entry with sub-pages is a disclosure: the row opens
 * the group (and starts open while you are inside it), children sit indented
 * on a hairline. In the collapsed rail every entry is a plain icon link.
 */
function SidebarItem({
  item,
  pathname,
  collapsed,
  onNavigate,
  badgeCount,
}: {
  item: NavItem;
  pathname: string;
  collapsed: boolean;
  onNavigate?: () => void;
  badgeCount: number;
}) {
  // A group is active when any of its pages is, even one outside its own
  // path (Contracts sits under Documents).
  const active =
    isActive(item.href, pathname) ||
    (item.children?.some((child) => isActive(child.href, pathname)) ?? false);
  const hasChildren = !collapsed && (item.children?.length ?? 0) > 0;
  const [open, setOpen] = useState(active);
  const [lastActive, setLastActive] = useState(active);
  if (active !== lastActive) {
    // Opening the group when you navigate into it; leaving does not close it.
    setLastActive(active);
    if (active) {
      setOpen(true);
    }
  }

  const icon = (
    <item.icon
      aria-hidden
      className={cn(
        "shrink-0",
        collapsed ? "size-5" : "size-4",
        active ? "text-sidebar-primary" : "text-muted-foreground",
      )}
    />
  );
  const tone = active
    ? "bg-sidebar-accent font-medium text-sidebar-accent-foreground"
    : cn(
        "hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
        item.subtle ? "text-muted-foreground" : "text-sidebar-foreground",
      );

  if (hasChildren) {
    const childrenId = `nav-${item.href.replaceAll(/\W/g, "")}`;
    const showActiveRow = active && !open;
    return (
      <div>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={childrenId}
          onClick={() => setOpen((value) => !value)}
          className={cn(
            ROW,
            "gap-3 px-3 text-left",
            showActiveRow
              ? "bg-sidebar-accent font-medium text-sidebar-accent-foreground"
              : "text-sidebar-foreground hover:bg-sidebar-accent/60",
          )}
        >
          {icon}
          <span className="min-w-0 flex-1 truncate">{item.name}</span>
          <ChevronRight
            aria-hidden
            className={cn(
              "size-4 shrink-0 text-muted-foreground transition-transform duration-(--duration-fast)",
              open && "rotate-90",
            )}
          />
        </button>
        {open ? (
          <ul
            id={childrenId}
            className="mt-0.5 mb-1 ml-5 space-y-0.5 border-l border-sidebar-border pl-3"
          >
            {item.children?.map((child) => {
              const childActive =
                child.href === item.href ? pathname === child.href : isActive(child.href, pathname);
              return (
                <li key={child.href}>
                  <Link
                    href={child.href}
                    onClick={onNavigate}
                    aria-current={childActive ? "page" : undefined}
                    className={cn(
                      ROW,
                      "px-2.5",
                      childActive
                        ? "bg-sidebar-accent font-medium text-sidebar-accent-foreground"
                        : "text-muted-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
                    )}
                  >
                    <span className="min-w-0 truncate">{child.name}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        ) : null}
      </div>
    );
  }

  return (
    <Link
      href={item.href}
      onClick={onNavigate}
      title={collapsed ? item.name : undefined}
      aria-label={
        collapsed ? (badgeCount > 0 ? `${item.name}, ${badgeCount} waiting` : item.name) : undefined
      }
      aria-current={active ? "page" : undefined}
      className={cn(ROW, collapsed ? "h-9 justify-center px-0" : "gap-3 px-3", tone)}
    >
      {icon}
      {collapsed ? (
        badgeCount > 0 && (
          <span aria-hidden className="absolute top-1.5 right-1.5 size-1.5 bg-sidebar-primary" />
        )
      ) : (
        <>
          <span className="min-w-0 flex-1 truncate">{item.name}</span>
          {badgeCount > 0 && (
            <span className="shrink-0 font-mono text-xs text-muted-foreground tabular-nums">
              {badgeCount > 99 ? "99+" : badgeCount}
            </span>
          )}
        </>
      )}
    </Link>
  );
}

/**
 * The one sidebar. Rendered once in the desktop rail and once inside the
 * mobile sheet — never duplicated, never restyled per module.
 * Supports a `collapsed` prop for icon-only rail mode.
 */
export function AppSidebar({
  onNavigate,
  collapsed = false,
}: {
  onNavigate?: () => void;
  collapsed?: boolean;
}) {
  const pathname = usePathname();
  const [badges, setBadges] = useState<NavBadges | null>(null);
  const [platformState, setPlatformState] = useState<PlatformState | null>(null);

  useEffect(() => {
    let active = true;
    const probe = async () => {
      try {
        const response = await fetch("/api/platform-status", { cache: "no-store" });
        const data = (await response.json()) as { state: PlatformState };
        if (active) {
          setPlatformState(data.state);
        }
      } catch {
        // The probe itself failing is indistinguishable from the kernel being
        // unreachable, so report it as down rather than leaving a stale dot.
        if (active) {
          setPlatformState("down");
        }
      }
    };
    void probe();
    const timer = setInterval(() => {
      void probe();
    }, 30_000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const response = await fetch("/api/nav-badges", { cache: "no-store" });
        const data = (await response.json()) as NavBadges;
        if (active) {
          setBadges(data);
        }
      } catch {
        // Sidebar renders fine without badges; never block navigation on this.
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex h-full w-full min-w-0 flex-col bg-sidebar text-sidebar-foreground">
      <Link
        href="/"
        onClick={onNavigate}
        style={{
          paddingTop: "env(safe-area-inset-top)",
          height: "calc(var(--layout-header-height) + env(safe-area-inset-top))",
        }}
        className={cn(
          "flex shrink-0 items-center gap-3 border-b border-sidebar-border focus-visible:ring-[3px] focus-visible:ring-sidebar-ring focus-visible:outline-none",
          collapsed ? "justify-center px-2" : "px-4",
        )}
      >
        <span className="flex size-7 shrink-0 items-center justify-center rounded-md bg-sidebar-primary font-display text-xs font-semibold text-sidebar-primary-foreground">
          {COMPANY.mark}
        </span>
        {!collapsed && (
          <span className="block min-w-0 truncate font-display text-sm font-semibold tracking-tight text-foreground">
            {COMPANY.name}
          </span>
        )}
      </Link>

      <ScrollArea className="min-h-0 flex-1">
        <nav
          aria-label="Platform"
          className={cn("flex flex-col gap-6 py-4", collapsed ? "px-2" : "px-3")}
        >
          {NAVIGATION.map((group, index) => (
            <div key={group.label ?? `group-${index}`} className="flex flex-col gap-0.5">
              {group.label && !collapsed ? (
                <p className="px-3 pb-1.5 text-xs text-muted-foreground">{group.label}</p>
              ) : null}
              {group.items.map((item) => (
                <SidebarItem
                  key={item.href}
                  item={item}
                  pathname={pathname}
                  collapsed={collapsed}
                  onNavigate={onNavigate}
                  badgeCount={
                    BADGE_BY_NAME[item.name] ? (badges?.[BADGE_BY_NAME[item.name]] ?? 0) : 0
                  }
                />
              ))}
            </div>
          ))}
        </nav>
      </ScrollArea>

      {/* Platform status footer. Reflects a real probe of the kernel — while
          the first probe is in flight nothing is asserted. */}
      <div className={cn("border-t border-sidebar-border", collapsed ? "p-3" : "px-4 py-3")}>
        {(() => {
          const presentation = platformState ? STATUS_PRESENTATION[platformState] : null;
          const dot = (
            <span
              aria-hidden
              className={cn(
                "size-1.5 shrink-0",
                presentation ? presentation.dot : "bg-muted-foreground/40",
              )}
            />
          );

          if (collapsed) {
            return (
              <div className="flex justify-center" title={presentation?.label ?? "Checking"}>
                {dot}
                <span className="sr-only">{presentation?.label ?? "Checking connection"}</span>
              </div>
            );
          }

          return (
            <div className="flex items-center justify-between gap-3 font-mono text-xs">
              <span className="flex min-w-0 items-center gap-2 text-muted-foreground">
                {dot}
                <span className="truncate">{COMPANY.name}</span>
              </span>
              <span className="shrink-0 text-muted-foreground-subtle">
                {presentation?.label ?? "Checking"}
              </span>
            </div>
          );
        })()}
      </div>
    </div>
  );
}
