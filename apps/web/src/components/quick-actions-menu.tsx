"use client";

import Link from "next/link";
import { PlusCircle } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@bop/ui/components/dropdown-menu";

import { ACTIONS } from "@/config/actions";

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
          Start something
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        {ACTIONS.map((action) => (
          <DropdownMenuItem key={action.key} asChild>
            <Link
              href={action.href}
              className="flex cursor-pointer items-center justify-between text-sm"
            >
              <div className="flex items-center gap-2">
                <action.icon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                <span>{action.label}</span>
              </div>
              <span className="text-xs text-muted-foreground">{action.area}</span>
            </Link>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
