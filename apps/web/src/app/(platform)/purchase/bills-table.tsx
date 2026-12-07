"use client";

import { Check, Edit, Eye, FileText, Trash } from "@bop/icons";
import { Badge } from "@bop/ui/components/badge";
import { Button } from "@bop/ui/components/button";
import { DataTable } from "@bop/ui/components/data-table";
import type { DataTableColumn } from "@bop/ui/components/data-table";
import { Dialog, DialogContent, DialogTitle } from "@bop/ui/components/dialog";
import { Popover, PopoverContent, PopoverTrigger } from "@bop/ui/components/popover";
import { Input } from "@bop/ui/components/input";
import { useState, useTransition } from "react";
import { toast } from "sonner";

import { deleteBillAction, updateBillAction } from "@/app/(platform)/purchase/actions";
import { BillDetailsDialog } from "@/app/(platform)/purchase/bill-details-dialog";
import { DeleteBillWarning } from "@/app/(platform)/purchase/delete-bill-warning";
import { formatDate, formatMoney } from "@/app/(platform)/purchase/format";
import { PaymentAction } from "@/app/(platform)/purchase/payment-action";
import type { PurchaseBill } from "@/lib/purchase";
import type { Tag } from "@/lib/tags";

const STATUS_LABEL: Record<PurchaseBill["status"], string> = {
  processed: "Processed",
  needs_attention: "Needs attention",
};

function StatusBadge({ bill }: { bill: PurchaseBill }) {
  const confPercent = Math.round(Number(bill.confidence_score) * 100);
  if (bill.status === "processed") {
    return (
      <div className="flex items-center gap-1.5">
        <Badge variant="success">{STATUS_LABEL[bill.status]}</Badge>
        <span className="font-mono text-xs text-muted-foreground">{confPercent}%</span>
      </div>
    );
  }
  return (
    <div className="flex items-center gap-1.5">
      <Badge variant="warning">{STATUS_LABEL[bill.status]}</Badge>
      <span className="font-mono text-xs text-muted-foreground">{confPercent}%</span>
    </div>
  );
}

function PaymentCell({ bill }: { bill: PurchaseBill }) {
  const isPaid = bill.payment_status === "paid";
  return (
    <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
      <PaymentAction
        billId={bill.id}
        isPaid={isPaid}
        isApproved={bill.approval_status !== "pending" && bill.approval_status !== "rejected"}
      />
    </div>
  );
}

function RowActions({
  bill,
  onViewDetails,
  onConfirmDelete,
}: {
  bill: PurchaseBill;
  onViewDetails: (bill: PurchaseBill) => void;
  onConfirmDelete: (bill: PurchaseBill) => void;
}) {
  const [pending, startTransition] = useTransition();
  const [editOpen, setEditOpen] = useState(false);
  const [vendorName, setVendorName] = useState(bill.seller_name);
  const [invoiceNumber, setInvoiceNumber] = useState(bill.invoice_number);
  const [totalRate, setTotalRate] = useState(bill.total_rate);

  function handleSave(e: React.MouseEvent) {
    e.stopPropagation();
    startTransition(async () => {
      const result = await updateBillAction(bill.id, {
        seller_name: vendorName,
        invoice_number: invoiceNumber,
        total_rate: totalRate,
      });
      if (result.ok) {
        toast.success(result.message);
        setEditOpen(false);
      } else {
        toast.error(result.message);
      }
    });
  }

  return (
    <div className="flex items-center justify-end gap-1.5" onClick={(e) => e.stopPropagation()}>
      <Button size="sm" variant="secondary" onClick={() => onViewDetails(bill)}>
        <Eye aria-hidden className="size-3.5 mr-1.5" />
        Preview
      </Button>

      {bill.status === "needs_attention" && (
        <Popover open={editOpen} onOpenChange={setEditOpen}>
          <PopoverTrigger asChild>
            <Button size="sm" variant="outline">
              <Edit aria-hidden className="size-3.5 mr-1" />
              Quick edit
            </Button>
          </PopoverTrigger>
          <PopoverContent align="end" className="w-80 space-y-3">
            <div className="space-y-1">
              <p className="text-sm font-medium">Review purchase record</p>
              <p className="text-xs text-muted-foreground">
                Fix anything that was read wrongly, then save.
              </p>
            </div>
            <div className="space-y-2">
              <div>
                <label
                  htmlFor={`vendor-${bill.id}`}
                  className="text-xs font-medium text-muted-foreground"
                >
                  Vendor name
                </label>
                <Input
                  id={`vendor-${bill.id}`}
                  value={vendorName}
                  onChange={(e) => setVendorName(e.target.value)}
                />
              </div>
              <div>
                <label
                  htmlFor={`invoice-${bill.id}`}
                  className="text-xs font-medium text-muted-foreground"
                >
                  Invoice number
                </label>
                <Input
                  id={`invoice-${bill.id}`}
                  value={invoiceNumber}
                  onChange={(e) => setInvoiceNumber(e.target.value)}
                />
              </div>
              <div>
                <label
                  htmlFor={`total-${bill.id}`}
                  className="text-xs font-medium text-muted-foreground"
                >
                  Total amount (₹)
                </label>
                <Input
                  id={`total-${bill.id}`}
                  inputMode="decimal"
                  value={totalRate}
                  onChange={(e) => setTotalRate(e.target.value)}
                />
              </div>
            </div>
            <Button size="sm" className="w-full" onClick={handleSave} disabled={pending}>
              <Check aria-hidden className="size-3.5 mr-1" /> Save and mark as checked
            </Button>
          </PopoverContent>
        </Popover>
      )}

      <Button
        size="icon-sm"
        variant="ghost"
        className="ml-2 text-destructive hover:bg-destructive/10 hover:text-destructive"
        onClick={() => onConfirmDelete(bill)}
        aria-label={`Delete bill from ${bill.seller_name || "this vendor"}`}
        title="Delete bill"
      >
        <Trash aria-hidden className="size-3.5" />
      </Button>
    </div>
  );
}

export function BillsTable({ bills, allTags }: { bills: PurchaseBill[]; allTags: Tag[] }) {
  // Track the id, not the bill object — a captured object goes stale the
  // instant a server action revalidates and `bills` refreshes with an
  // updated record for the same id. Deriving by id every render means the
  // dialog always reflects the latest data instead of a frozen snapshot.
  const [selectedBillId, setSelectedBillId] = useState<string | null>(null);
  const selectedBill = selectedBillId ? (bills.find((b) => b.id === selectedBillId) ?? null) : null;
  const [detailsOpen, setDetailsOpen] = useState(false);

  const [billToDelete, setBillToDelete] = useState<PurchaseBill | null>(null);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [pending, startTransition] = useTransition();

  function handleViewDetails(bill: PurchaseBill) {
    setSelectedBillId(bill.id);
    setDetailsOpen(true);
  }

  function handlePromptDelete(bill: PurchaseBill) {
    setBillToDelete(bill);
    setDeleteModalOpen(true);
  }

  function handleExecuteDelete() {
    if (!billToDelete) {
      return;
    }
    startTransition(async () => {
      const result = await deleteBillAction(billToDelete.id);
      if (result.ok) {
        toast.success(result.message);
        setDeleteModalOpen(false);
        setBillToDelete(null);
      } else {
        toast.error(result.message);
      }
    });
  }

  const columns: DataTableColumn<PurchaseBill>[] = [
    {
      accessorKey: "seller_name",
      header: "Vendor",
      cell: ({ row }) => (
        <button
          type="button"
          className="rounded-sm py-1 text-left hover:underline focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none"
          onClick={() => handleViewDetails(row.original)}
        >
          <span className="flex items-center gap-1.5">
            <span className="font-medium text-foreground text-sm">{row.original.seller_name}</span>
            {row.original.is_duplicate && <Badge variant="destructive">Duplicate</Badge>}
          </span>
          {row.original.invoice_number && (
            <span className="block font-mono text-xs text-muted-foreground">
              Invoice #{row.original.invoice_number}
            </span>
          )}
        </button>
      ),
    },
    {
      accessorKey: "purchase_date",
      header: "Date",
      cell: ({ row }) => formatDate(row.original.purchase_date),
    },
    {
      accessorKey: "total_rate",
      header: "Grand total",
      cell: ({ row }) => (
        <span className="font-semibold tabular-nums text-foreground text-sm">
          {formatMoney(row.original.total_rate, row.original.currency)}
        </span>
      ),
    },
    {
      accessorKey: "source_channel",
      header: "Source & sender",
      cell: ({ row }) => (
        <div>
          <span className="capitalize text-muted-foreground font-medium block">
            {row.original.source_channel}
          </span>
          <span className="text-xs font-mono text-muted-foreground">
            {row.original.telegram_username
              ? `@${row.original.telegram_username}`
              : row.original.telegram_user_id
                ? `ID: ${row.original.telegram_user_id}`
                : "Direct upload"}
          </span>
        </div>
      ),
    },
    {
      accessorKey: "status",
      header: "Status & confidence",
      cell: ({ row }) => <StatusBadge bill={row.original} />,
    },
    {
      accessorKey: "payment_status",
      header: "Payment",
      enableSorting: false,
      cell: ({ row }) => <PaymentCell bill={row.original} />,
    },
    {
      id: "actions",
      header: "",
      enableSorting: false,
      cell: ({ row }) => (
        <RowActions
          bill={row.original}
          onViewDetails={handleViewDetails}
          onConfirmDelete={handlePromptDelete}
        />
      ),
    },
  ];

  return (
    <>
      <DataTable
        columns={columns}
        data={bills}
        getRowId={(bill) => bill.id}
        empty={{
          icon: FileText,
          title: "No purchase records yet",
          description:
            "Send a receipt photo or PDF to the Telegram bot — it will be digitized and analyzed automatically.",
        }}
      />

      <BillDetailsDialog
        bill={selectedBill}
        allTags={allTags}
        open={detailsOpen}
        onOpenChange={setDetailsOpen}
      />

      <Dialog open={deleteModalOpen} onOpenChange={setDeleteModalOpen}>
        <DialogContent className="max-w-md p-6">
          <DialogTitle className="sr-only">Delete purchase record</DialogTitle>
          {billToDelete && (
            <DeleteBillWarning
              bill={billToDelete}
              pending={pending}
              onConfirm={handleExecuteDelete}
              onCancel={() => setDeleteModalOpen(false)}
            />
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
