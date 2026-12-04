"use client";

import { CalendarClock, Inbox, Sparkles, Target } from "@bop/icons";
import { TileTab, TileTabs } from "@bop/ui/components/tile-tabs";
import Link from "next/link";
import { usePathname } from "next/navigation";

const TABS = [
  { label: "Focus", description: "Your ranked worklist", icon: Target, href: "/briefing" },
  {
    label: "Approvals",
    description: "Leave and expense decisions",
    icon: Inbox,
    href: "/approvals",
  },
  {
    label: "Deadlines",
    description: "Due dates and renewals",
    icon: CalendarClock,
    href: "/deadlines",
  },
  { label: "Assistant", description: "Ask about company data", icon: Sparkles, href: "/assistant" },
] as const;

/** The tab row shared by Focus, Approvals, Deadlines and Assistant. */
export function WorkspaceHeaderTabs() {
  const pathname = usePathname();

  return (
    <TileTabs className="mb-6 sm:grid-cols-4 lg:grid-cols-4">
      {TABS.map((tab) => {
        const active = pathname.startsWith(tab.href);
        return (
          <TileTab
            key={tab.href}
            asChild
            active={active}
            icon={tab.icon}
            label={tab.label}
            description={tab.description}
          >
            <Link href={tab.href} aria-current={active ? "page" : undefined} />
          </TileTab>
        );
      })}
    </TileTabs>
  );
}
