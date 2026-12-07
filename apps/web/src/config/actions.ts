import { CalendarCheck, FilePlus2, FileText, Receipt, Truck, UserPlus, Wallet } from "@bop/icons";
import type { LucideIcon } from "@bop/icons";

/**
 * The one list of things the operator starts. The header "New" menu, the
 * home page and the command palette all read it, so an action has one name
 * and one destination everywhere.
 */
export interface Action {
  key: string;
  label: string;
  href: string;
  icon: LucideIcon;
  /** The app it belongs to, as named in the sidebar. */
  area: string;
  /** Part of the operator's daily routine: shown on the home page. */
  daily?: boolean;
}

export const ACTIONS: Action[] = [
  {
    key: "upload-bill",
    label: "Upload a bill",
    href: "/purchase",
    icon: Receipt,
    area: "Purchases",
    daily: true,
  },
  {
    key: "generate-invoice",
    label: "Generate an invoice",
    href: "/invoices?action=new",
    icon: FileText,
    area: "Invoices",
    daily: true,
  },
  {
    key: "mark-attendance",
    label: "Mark attendance",
    href: "/hr/attendance",
    icon: CalendarCheck,
    area: "HR",
    daily: true,
  },
  {
    key: "run-payroll",
    label: "Run payroll",
    href: "/hr/payroll",
    icon: Wallet,
    area: "HR",
    daily: true,
  },
  {
    key: "add-employee",
    label: "Add an employee",
    href: "/hr/employees?action=new",
    icon: UserPlus,
    area: "HR",
  },
  {
    key: "upload-document",
    label: "Upload a document",
    href: "/dms",
    icon: FilePlus2,
    area: "Documents",
  },
  {
    key: "new-challan",
    label: "New delivery challan",
    href: "/assets",
    icon: Truck,
    area: "Delivery challans",
  },
];

export const DAILY_ACTIONS = ACTIONS.filter((action) => action.daily);
