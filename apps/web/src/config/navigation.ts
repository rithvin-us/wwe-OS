import { LayoutDashboard, Settings, Target } from "@bop/icons";
import type { LucideIcon } from "@bop/icons";

import { APPS } from "@/config/modules";

/**
 * The one sidebar. Deliberately simple for a single-operator company: Home,
 * Focus (the daily worklist; Approvals, Deadlines and Assistant sit in its
 * tab row, `WorkspaceHeaderTabs`), the apps, and one Settings group that
 * holds the rarely used system pages. App entries resolve from the registry
 * so name and icon never drift between nav, launcher, pages.
 *
 * Multi-user administration (Users, Roles, Permissions, Audit) is intentionally
 * hidden — one operator does everything, so there are no access gates to manage.
 * The backend plumbing stays in place; re-enable the screens by restoring the
 * commented entries in ADMIN_PAGES the day a second person joins.
 */
export interface NavItem {
  name: string;
  href: string;
  icon: LucideIcon;
  /** Rendered quieter than regular items (for non-essential entries). */
  subtle?: boolean;
  /** Sub-pages, shown as a collapsible group (only real routes). */
  children?: NavChild[];
}

export interface NavChild {
  name: string;
  href: string;
}

/** Real sub-routes per app slug. An app without an entry is a plain link. */
const APP_CHILDREN: Record<string, NavChild[]> = {
  hr: [
    { name: "Overview", href: "/hr" },
    { name: "Employees", href: "/hr/employees" },
    { name: "Attendance", href: "/hr/attendance" },
    { name: "Payroll", href: "/hr/payroll" },
    { name: "Deductions", href: "/hr/deductions" },
    { name: "Expenses", href: "/hr/expenses" },
    { name: "Statutory registers", href: "/hr/registers" },
  ],
  invoices: [
    { name: "All invoices", href: "/invoices" },
    { name: "Customers", href: "/customers" },
    { name: "Sites", href: "/sites" },
    { name: "Import", href: "/invoices/import" },
  ],
  dms: [
    { name: "All documents", href: "/dms" },
    { name: "Contracts", href: "/contracts" },
  ],
};

export interface NavGroup {
  label: string | null;
  items: NavItem[];
}

/**
 * Platform surfaces (not apps). They render through the same page template.
 * Kept minimal by design — see the note above for the dormant admin screens.
 */
export interface AdminPage {
  slug: string;
  name: string;
  icon: LucideIcon;
  purpose: string;
}

export const ADMIN_PAGES: AdminPage[] = [
  {
    slug: "settings",
    name: "Settings",
    icon: Settings,
    purpose: "Company details, sign-in, appearance, and preferences.",
  },
  // --- Dormant until the company adds a second person (multi-user mode) ---
  // { slug: "admin/users",       name: "Users",       icon: Users,     purpose: "Manage who has an account." },
  // { slug: "admin/roles",       name: "Roles",       icon: Shield,    purpose: "Group permissions into roles." },
  // { slug: "admin/permissions", name: "Permissions", icon: KeyRound,  purpose: "See what each role allows." },
  // { slug: "admin/audit",       name: "Audit",       icon: ScrollText, purpose: "A record of who did what, and when." },
];

export function getAdminPage(slug: string): AdminPage | undefined {
  return ADMIN_PAGES.find((p) => p.slug === slug);
}

export const NAVIGATION: NavGroup[] = [
  {
    label: null,
    items: [
      { name: "Dashboard", href: "/", icon: LayoutDashboard },
      { name: "Focus", href: "/briefing", icon: Target },
    ],
  },
  {
    label: "Business",
    items: [
      ...APPS.map((app) => ({
        name: app.name,
        href: `/${app.slug}`,
        icon: app.icon,
        children: APP_CHILDREN[app.slug],
      })),
    ],
  },
  {
    label: null,
    items: [
      {
        name: "Settings",
        href: "/settings",
        icon: Settings,
        subtle: true,
        children: [
          { name: "Company & preferences", href: "/settings" },
          { name: "Assistant", href: "/chatbot" },
          { name: "Backups", href: "/backups" },
          { name: "Maintenance", href: "/maintenance" },
        ],
      },
    ],
  },
];
