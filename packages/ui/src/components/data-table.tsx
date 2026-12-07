"use client";

import {
  createSortedRowModel,
  flexRender,
  rowSortingFeature,
  sortFn_alphanumeric,
  sortFn_basic,
  sortFn_datetime,
  sortFn_text,
  tableFeatures,
  useTable,
} from "@tanstack/react-table";
import type { ColumnDef, SortingState } from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ChevronsUpDown } from "@bop/icons";
import type { LucideIcon } from "@bop/icons";
import { useState } from "react";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@bop/ui/components/table";
import { cn } from "@bop/ui/lib/utils";

/**
 * The one table component. Sticky header, sortable columns, a real empty
 * state (not a spinner, not "no data") — every table in the platform uses
 * this instead of hand-rolling `<table>` markup per screen. Column
 * resize/pin and multi-row bulk actions are deliberately not in v1 — add
 * them when a real screen needs them, not speculatively.
 */
// Sorting is the only table feature in use. The sort functions are the ones a
// column's default `"auto"` sort picks from by inspecting its values.
const features = tableFeatures({
  rowSortingFeature,
  sortedRowModel: createSortedRowModel(),
  sortFns: {
    alphanumeric: sortFn_alphanumeric,
    basic: sortFn_basic,
    datetime: sortFn_datetime,
    text: sortFn_text,
  },
});

/** A column for {@link DataTable}. */
export type DataTableColumn<TData extends object> = ColumnDef<typeof features, TData, unknown>;

export interface DataTableProps<TData extends object> {
  columns: DataTableColumn<TData>[];
  data: TData[];
  /** Shown when `data` is empty — see @bop/ui/components/empty-state. */
  empty: {
    icon?: LucideIcon;
    title: string;
    description?: string;
    action?: React.ReactNode;
  };
  /** Row identity for TanStack Table; defaults to array index. */
  getRowId?: (row: TData) => string;
  className?: string;
}

export function DataTable<TData extends object>({
  columns,
  data,
  empty,
  getRowId,
  className,
}: DataTableProps<TData>) {
  const [sorting, setSorting] = useState<SortingState>([]);

  const table = useTable({
    features,
    data,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getRowId,
  });

  if (data.length === 0) {
    const Icon = empty.icon;
    return (
      <div className="flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border px-6 py-14 text-center">
        {Icon ? <Icon aria-hidden className="mb-1 size-5 text-muted-foreground" /> : null}
        <p className="text-sm font-medium text-foreground">{empty.title}</p>
        {empty.description ? (
          <p className="max-w-sm text-sm text-muted-foreground">{empty.description}</p>
        ) : null}
        {empty.action ? <div className="mt-2">{empty.action}</div> : null}
      </div>
    );
  }

  return (
    // On phones the page scrolls, not the table: a second vertical scroll
    // area inside the page traps thumbs. Wide tables still scroll sideways.
    <div
      className={cn(
        "overflow-x-auto rounded-lg border border-border md:max-h-[70vh] md:overflow-auto",
        className,
      )}
    >
      <Table>
        <TableHeader className="sticky top-0 z-10 bg-card shadow-[0_1px_0_var(--border)]">
          {table.getHeaderGroups().map((headerGroup) => (
            <TableRow key={headerGroup.id} className="hover:bg-transparent">
              {headerGroup.headers.map((header) => {
                const sortable = header.column.getCanSort();
                const sortState = header.column.getIsSorted();
                return (
                  <TableHead
                    key={header.id}
                    className="h-10 bg-card text-xs font-medium text-muted-foreground"
                  >
                    {header.isPlaceholder ? null : sortable ? (
                      <button
                        type="button"
                        onClick={header.column.getToggleSortingHandler()}
                        className="inline-flex items-center gap-1 rounded-sm transition-colors hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none"
                      >
                        {flexRender(header.column.columnDef.header, header.getContext())}
                        {sortState === "asc" ? (
                          <ArrowUp aria-hidden className="size-3" />
                        ) : sortState === "desc" ? (
                          <ArrowDown aria-hidden className="size-3" />
                        ) : (
                          <ChevronsUpDown aria-hidden className="size-3 opacity-40" />
                        )}
                      </button>
                    ) : (
                      flexRender(header.column.columnDef.header, header.getContext())
                    )}
                  </TableHead>
                );
              })}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {table.getRowModel().rows.map((row) => (
            <TableRow key={row.id}>
              {row.getAllCells().map((cell) => (
                <TableCell key={cell.id} className="text-sm">
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
