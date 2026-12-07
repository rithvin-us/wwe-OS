import { Bot, DatabaseBackup, LayoutDashboard, Settings, Wrench } from "@bop/icons";
import type { LucideIcon } from "@bop/icons";

import { APPS } from "@/config/modules";

/**
 * The one sidebar. Deliberately simple for a single-operator company: Home,
 * the apps, and System (Settings). Focus, Approvals, Deadlines and Assistant
 * are not listed here: they open from the dashboard, the command palette and
 * the tab row on each of those pages (`WorkspaceHeaderTabs`). App entries resolve from the registry so
 * name and icon never drift between nav, launcher, pages.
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
    { name: "Import", href: "/invoices/import" },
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
    label: "Core modules",
    items: [
      { name: "Dashboard", href: "/", icon: LayoutDashboard },
      ...APPS.map((app) => ({
        name: app.name,
        href: `/${app.slug}`,
        icon: app.icon,
        children: APP_CHILDREN[app.slug],
      })),
    ],
  },
  {
    label: "System",
    items: [
      { name: "Assistant settings", href: "/chatbot", icon: Bot, subtle: true },
      { name: "Backups", href: "/backups", icon: DatabaseBackup, subtle: true },
      { name: "Maintenance", href: "/maintenance", icon: Wrench, subtle: true },
      { name: "Settings", href: "/settings", icon: Settings, subtle: true },
    ],
  },
];
