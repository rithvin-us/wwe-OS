"use client";

import Link from "next/link";
import { FileSpreadsheet, FileText, PlusCircle, Receipt, Truck, UserPlus, Zap } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@bop/ui/components/dropdown-menu";

const QUICK_ACTIONS = [
  { name: "Upload bill", href: "/purchase?action=upload", icon: Receipt, module: "Purchases" },
  { name: "Generate invoice", href: "/invoices?action=new", icon: FileText, module: "Invoices" },
  { name: "Add employee", href: "/hr/employees?action=new", icon: UserPlus, module: "HR" },
  {
    name: "Generate report",
    href: "/reports?action=new",
    icon: FileSpreadsheet,
    module: "Reports",
  },
  { name: "Create delivery challan", href: "/assets?action=new", icon: Truck, module: "Logistics" },
  { name: "Run automation", href: "/automation?action=new", icon: Zap, module: "Automation" },
];

export function QuickActionsMenu() {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button size="sm" className="gap-1.5" aria-label="New">
          <PlusCircle aria-hidden className="size-4" />
          <span className="hidden sm:inline">New</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel className="text-xs font-normal text-muted-foreground">
          Create or run
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        {QUICK_ACTIONS.map((action) => (
          <DropdownMenuItem key={action.name} asChild>
            <Link
              href={action.href}
              className="flex items-center justify-between cursor-pointer text-xs"
            >
              <div className="flex items-center gap-2">
                <action.icon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                <span>{action.name}</span>
              </div>
              <span className="text-xs text-muted-foreground">{action.module}</span>
            </Link>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
