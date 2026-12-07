"use client";

import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Download,
  Edit,
  ExternalLink,
  FileText,
  History,
  Trash,
  User,
  XCircle,
} from "@bop/icons";
import { Badge } from "@bop/ui/components/badge";
import { Button } from "@bop/ui/components/button";
import { Input } from "@bop/ui/components/input";
import { RecordHistory } from "@bop/ui/components/record-history";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@bop/ui/components/sheet";
import { TagPicker } from "@bop/ui/components/tag-picker";
import type { TagPickerChange } from "@bop/ui/components/tag-picker";
import type { TagLike } from "@bop/ui/components/tag-pill";
import { useEffect, useRef, useState, useTransition } from "react";
import { toast } from "sonner";

import {
  approveBillAction,
  deleteBillAction,
  rejectBillAction,
  updateBillAction,
} from "@/app/(platform)/purchase/actions";
import { DeleteBillWarning } from "@/app/(platform)/purchase/delete-bill-warning";
import { formatDate, formatMoney } from "@/app/(platform)/purchase/format";
import { PaymentAction } from "@/app/(platform)/purchase/payment-action";
import type { PurchaseBill } from "@/lib/purchase";
import type { Tag } from "@/lib/tags";
import { getObjectTagsAction, setObjectTagsAction } from "@/lib/tags-actions";

const TAG_MODULE = "purchase";
const TAG_OBJECT_TYPE = "PurchaseBill";

interface BillDetailsDialogProps {
  bill: PurchaseBill | null;
  allTags: Tag[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/**
 * Review drawer for a single purchase bill — source-grounded field review,
 * explainable verification checks, payment approval, and per-record History.
 */
export function BillDetailsDialog({ bill, allTags, open, onOpenChange }: BillDetailsDialogProps) {
  const [pending, startTransition] = useTransition();
  const [activeTab, setActiveTab] = useState<"details" | "history">("details");
  const [isEditing, setIsEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [selectedField, setSelectedField] = useState<string | null>(null);
  const [tags, setTags] = useState<TagLike[]>([]);
  const [tagsPending, startTagsTransition] = useTransition();
  const docPreviewRef = useRef<HTMLDivElement>(null);

  // Editable fields
  const [vendorName, setVendorName] = useState(bill?.seller_name || "");
  const [invoiceNumber, setInvoiceNumber] = useState(bill?.invoice_number || "");
  const [totalRate, setTotalRate] = useState(bill?.total_rate || "0.00");
  const [gstNumber, setGstNumber] = useState(bill?.gst_number || "");
  const [dueDate, setDueDate] = useState(bill?.due_date || "");

  useEffect(() => {
    if (!open || !bill) {
      return;
    }
    void getObjectTagsAction(TAG_MODULE, TAG_OBJECT_TYPE, bill.id).then(setTags);
  }, [open, bill]);

  useEffect(() => {
    if (!open || !bill) {
      return;
    }
    // eslint-disable-next-line react-hooks/set-state-in-effect -- syncs form state to the selected bill
    setVendorName(bill.seller_name);
    setInvoiceNumber(bill.invoice_number);
    setTotalRate(bill.total_rate);
    setGstNumber(bill.gst_number);
    setDueDate(bill.due_date || "");
    setIsEditing(false);
    setConfirmDelete(false);
    setSelectedField(null);
    setActiveTab("details");
  }, [open, bill]);

  function handleTagsChange(next: TagPickerChange) {
    if (!bill) {
      return;
    }
    startTagsTransition(async () => {
      const result = await setObjectTagsAction(
        TAG_MODULE,
        TAG_OBJECT_TYPE,
        bill.id,
        next.tagIds,
        next.tagNames,
        "/purchase",
      );
      if (result.ok) {
        setTags(result.tags);
      } else {
        toast.error(result.message);
      }
    });
  }

  if (!bill) {
    return null;
  }

  const confPercent = Math.round(Number(bill.confidence_score) * 100);
  const senderDisplay = bill.telegram_username
    ? `@${bill.telegram_username}`
    : bill.telegram_user_id
      ? `Telegram User (ID: ${bill.telegram_user_id})`
      : "Direct Ingestion / Upload";

  const isImage =
    bill.document_url?.match(/\.(jpeg|jpg|gif|png|webp)$/i) ||
    (bill.raw_extraction && bill.raw_extraction.is_image);

  const checks = Array.isArray(bill.verification) ? bill.verification : [];
  const failedChecks = checks.filter((c) => !c.passed);
  const fieldConfMap =
    (bill.raw_extraction?.field_confidence as Record<string, number> | undefined) ?? {};
  const regions = bill.field_regions ?? {};
  const activeRegion = selectedField ? regions[selectedField] : undefined;

  function checksForField(fieldKeys: string[]) {
    return failedChecks.filter((c) => fieldKeys.includes(c.field));
  }

  function isLowConfidence(fieldKey: string) {
    if (typeof fieldConfMap[fieldKey] === "number") {
      return fieldConfMap[fieldKey] < 0.8;
    }
    return Number(bill?.confidence_score ?? 1) < 0.8;
  }

  function focusFieldOnDocument(fieldKey: string) {
    setSelectedField((prev) => (prev === fieldKey ? null : fieldKey));
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      docPreviewRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  function handleSaveEdit() {
    if (!bill) {
      return;
    }
    const billId = bill.id;
    startTransition(async () => {
      const result = await updateBillAction(billId, {
        seller_name: vendorName,
        invoice_number: invoiceNumber,
        total_rate: totalRate,
        gst_number: gstNumber,
        due_date: dueDate || null,
      });
      if (result.ok) {
        toast.success(result.message);
        setIsEditing(false);
      } else {
        toast.error(result.message);
      }
    });
  }

  function handleApprove() {
    if (!bill) {
      return;
    }
    const billId = bill.id;
    startTransition(async () => {
      const result = await approveBillAction(billId);
      if (result.ok) {
        toast.success(result.message);
      } else {
        toast.error(result.message);
      }
    });
  }

  function handleReject() {
    if (!bill) {
      return;
    }
    const billId = bill.id;
    startTransition(async () => {
      const result = await rejectBillAction(billId, "Returned for review");
      if (result.ok) {
        toast.success(result.message);
      } else {
        toast.error(result.message);
      }
    });
  }

  function handleDelete() {
    if (!bill) {
      return;
    }
    const billId = bill.id;
    startTransition(async () => {
      const result = await deleteBillAction(billId);
      if (result.ok) {
        toast.success(result.message);
        setConfirmDelete(false);
        onOpenChange(false);
      } else {
        toast.error(result.message);
      }
    });
  }

  const approvalBadgeVariant =
    bill.approval_status === "approved"
      ? "success"
      : bill.approval_status === "rejected"
        ? "destructive"
        : "secondary";

  const approvalLabel =
    bill.approval_status === "approved"
      ? bill.approved_by_label === "Automatic"
        ? "Auto-approved"
        : "Approved"
      : bill.approval_status === "rejected"
        ? "Rejected"
        : "Pending approval";

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="flex w-full flex-col gap-0 sm:max-w-3xl lg:max-w-5xl">
        <SheetHeader className="gap-2 border-b border-border pb-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={bill.status === "processed" ? "success" : "warning"}>
                {bill.status === "processed" ? "Processed" : "Needs Attention"} ({confPercent}%)
              </Badge>
              {bill.approval_status && (
                <Badge variant={approvalBadgeVariant}>{approvalLabel}</Badge>
              )}
              {bill.is_duplicate && <Badge variant="destructive">Duplicate Flagged</Badge>}
              <Badge variant="outline" className="text-xs capitalize">
                Source: {bill.source_channel}
              </Badge>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {bill.status === "processed" && bill.approval_status === "pending" && (
                <>
                  <Button size="sm" onClick={handleApprove} disabled={pending}>
                    <CheckCircle2 className="mr-1.5 size-3.5" aria-hidden />
                    Approve
                  </Button>
                  <Button size="sm" variant="outline" onClick={handleReject} disabled={pending}>
                    <XCircle className="mr-1.5 size-3.5" aria-hidden />
                    Reject
                  </Button>
                </>
              )}
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setActiveTab("details");
                  setIsEditing(!isEditing);
                }}
                disabled={pending}
              >
                <Edit className="mr-1.5 size-3.5" aria-hidden />
                {isEditing ? "Cancel Edit" : "Edit Record"}
              </Button>

              <Button
                size="sm"
                variant="destructive"
                onClick={() => setConfirmDelete(!confirmDelete)}
                disabled={pending}
              >
                <Trash className="mr-1.5 size-3.5" aria-hidden />
                Delete
              </Button>
            </div>
          </div>

          <SheetTitle className="pt-1 font-display text-2xl font-semibold tracking-tight text-foreground">
            {bill.seller_name || "Purchase Record"}
          </SheetTitle>
          <SheetDescription className="text-xs text-muted-foreground">
            Digitized purchase details, verification checks, and change history.
          </SheetDescription>

          <div className="flex items-center gap-2 pt-2">
            <Button
              type="button"
              size="sm"
              variant={activeTab === "details" ? "secondary" : "ghost"}
              onClick={() => setActiveTab("details")}
            >
              <FileText className="mr-1.5 size-3.5" aria-hidden />
              Details
            </Button>
            <Button
              type="button"
              size="sm"
              variant={activeTab === "history" ? "secondary" : "ghost"}
              onClick={() => setActiveTab("history")}
            >
              <History className="mr-1.5 size-3.5" aria-hidden />
              History
            </Button>
          </div>
        </SheetHeader>

        <div className="min-h-0 flex-1 overflow-y-auto">
          {activeTab === "history" ? (
            <div className="p-4 sm:p-6">
              <RecordHistory objectType="PurchaseBill" objectId={bill.id} />
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-6 p-4 sm:p-6 lg:grid-cols-2 lg:items-start">
              {/* Receipt column — above fields on mobile, sticky left on desktop */}
              <div ref={docPreviewRef} className="space-y-3 lg:sticky lg:top-0">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-semibold text-foreground">
                    <FileText className="size-4 text-primary" aria-hidden />
                    Original Document Copy
                    {selectedField && (
                      <span className="font-mono text-[11px] text-primary">
                        · {selectedField.replaceAll("_", " ")}
                      </span>
                    )}
                  </div>

                  {bill.document_url && (
                    <div className="flex items-center gap-2">
                      <Button size="sm" variant="outline" asChild>
                        <a
                          href={`/api/purchase/bills/${bill.id}/file`}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          <ExternalLink className="size-3.5" aria-hidden />
                          Open
                        </a>
                      </Button>
                      <Button size="sm" asChild>
                        <a href={`/api/purchase/bills/${bill.id}/file`} download>
                          <Download className="size-3.5" aria-hidden />
                          Download
                        </a>
                      </Button>
                    </div>
                  )}
                </div>

                <div className="relative flex min-h-[220px] flex-col items-center justify-center overflow-hidden rounded-xl border border-border bg-card/40 p-2">
                  {bill.document_url ? (
                    isImage ? (
                      <div className="relative inline-block">
                        {/* eslint-disable-next-line @next/next/no-img-element -- private, cookie-authenticated file the Next image optimizer cannot fetch */}
                        <img
                          src={`/api/purchase/bills/${bill.id}/file`}
                          alt="Receipt Copy"
                          className="max-h-[70vh] w-auto rounded-lg border border-border object-contain"
                        />
                        {activeRegion && (
                          <div
                            aria-label={`Highlighted region for ${selectedField}`}
                            className="pointer-events-none absolute rounded border-2 border-primary bg-primary/15 transition-all"
                            style={{
                              left: `${Math.max(0, Math.min(1, activeRegion.x)) * 100}%`,
                              top: `${Math.max(0, Math.min(1, activeRegion.y)) * 100}%`,
                              width: `${Math.max(0.05, Math.min(1, activeRegion.width)) * 100}%`,
                              height: `${Math.max(0.03, Math.min(1, activeRegion.height)) * 100}%`,
                            }}
                          />
                        )}
                      </div>
                    ) : (
                      <iframe
                        src={`/api/purchase/bills/${bill.id}/file`}
                        title="Document Preview"
                        className="h-[70vh] w-full rounded-lg border border-border bg-background"
                      />
                    )
                  ) : (
                    <div className="py-8 text-center text-xs text-muted-foreground">
                      No document URL attached to this purchase record.
                    </div>
                  )}
                </div>
              </div>

              {/* Extracted data column */}
              <div className="space-y-6">
                <TagPicker
                  tags={tags}
                  allTags={allTags}
                  onChange={handleTagsChange}
                  disabled={tagsPending}
                />

                {confirmDelete && (
                  <div className="rounded-lg border border-destructive/50 bg-destructive/10 p-4">
                    <DeleteBillWarning
                      bill={bill}
                      pending={pending}
                      onConfirm={handleDelete}
                      onCancel={() => setConfirmDelete(false)}
                    />
                  </div>
                )}

                {/* Explainable Verification Checks */}
                {failedChecks.length > 0 && (
                  <div className="space-y-2 rounded-xl border border-warning/50 bg-warning/10 p-4">
                    <div className="flex items-center gap-2 text-xs font-semibold text-warning">
                      <AlertTriangle className="size-4 shrink-0" aria-hidden />
                      Verification issues ({failedChecks.length})
                    </div>
                    <ul className="space-y-1.5 text-xs text-foreground">
                      {failedChecks.map((chk) => (
                        <li key={chk.code} className="flex items-start gap-2">
                          <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-warning" />
                          <span>{chk.message}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Edit Form Mode */}
                {isEditing && (
                  <div className="space-y-4 rounded-lg border border-border bg-card p-4">
                    <h4 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                      <Edit className="size-4 text-primary" aria-hidden /> Edit Extracted Details
                    </h4>
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                      <div>
                        <label className="mb-1 block text-xs font-medium text-muted-foreground">
                          Vendor Name
                        </label>
                        <Input value={vendorName} onChange={(e) => setVendorName(e.target.value)} />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-medium text-muted-foreground">
                          Invoice Number
                        </label>
                        <Input
                          value={invoiceNumber}
                          onChange={(e) => setInvoiceNumber(e.target.value)}
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-medium text-muted-foreground">
                          Total Amount (₹)
                        </label>
                        <Input value={totalRate} onChange={(e) => setTotalRate(e.target.value)} />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-medium text-muted-foreground">
                          GST Number
                        </label>
                        <Input value={gstNumber} onChange={(e) => setGstNumber(e.target.value)} />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-medium text-muted-foreground">
                          Payment Due Date
                        </label>
                        <Input
                          type="date"
                          value={dueDate}
                          onChange={(e) => setDueDate(e.target.value)}
                        />
                      </div>
                    </div>
                    <div className="flex gap-2 pt-1">
                      <Button size="sm" onClick={handleSaveEdit} disabled={pending}>
                        <Check className="mr-1.5 size-3.5" aria-hidden /> Save & Mark Processed
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setIsEditing(false)}>
                        Cancel
                      </Button>
                    </div>
                  </div>
                )}

                {/* Key Financial & Metadata Tiles — click/tap to highlight source region */}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <GroundedFieldTile
                    label="Grand Total"
                    value={formatMoney(bill.total_rate, bill.currency)}
                    selected={selectedField === "grand_total"}
                    lowConfidence={isLowConfidence("grand_total")}
                    hasRegion={Boolean(regions.grand_total)}
                    issues={checksForField(["total_rate", "line_items_math"])}
                    onSelect={() => focusFieldOnDocument("grand_total")}
                    valueClassName="font-display text-xl font-semibold tabular-nums"
                  />
                  <GroundedFieldTile
                    label="Invoice Date"
                    value={formatDate(bill.invoice_date || bill.purchase_date)}
                    selected={selectedField === "invoice_date"}
                    lowConfidence={isLowConfidence("invoice_date")}
                    hasRegion={Boolean(regions.invoice_date)}
                    issues={checksForField(["purchase_date"])}
                    onSelect={() => focusFieldOnDocument("invoice_date")}
                  />
                  <GroundedFieldTile
                    label="Invoice Number"
                    value={bill.invoice_number || "—"}
                    selected={selectedField === "invoice_number"}
                    lowConfidence={isLowConfidence("invoice_number")}
                    hasRegion={Boolean(regions.invoice_number)}
                    issues={checksForField(["invoice_number"])}
                    onSelect={() => focusFieldOnDocument("invoice_number")}
                    valueClassName="font-mono text-sm font-semibold"
                  />
                  <GroundedFieldTile
                    label="GST Number"
                    value={bill.gst_number || "—"}
                    selected={selectedField === "gst_number"}
                    lowConfidence={isLowConfidence("gst_number")}
                    hasRegion={Boolean(regions.gst_number)}
                    issues={checksForField(["gst_number", "tax_amount"])}
                    onSelect={() => focusFieldOnDocument("gst_number")}
                    valueClassName="font-mono text-sm font-semibold"
                  />
                </div>

                {/* Sender & Payment */}
                <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2">
                  <div className="flex items-center gap-3 rounded-lg border border-border bg-card p-3.5">
                    <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
                      <User className="size-4" aria-hidden />
                    </div>
                    <div className="min-w-0">
                      <span className="block font-mono text-[10px] tracking-wider text-muted-foreground uppercase">
                        Document Sender
                      </span>
                      <span className="block truncate text-sm font-semibold text-foreground">
                        {senderDisplay}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-2 rounded-lg border border-border bg-card p-3.5">
                    <div>
                      <span className="block font-mono text-[10px] tracking-wider text-muted-foreground uppercase">
                        Payment Status
                      </span>
                      <div className="mt-1 flex flex-wrap items-center gap-2">
                        <Badge variant={bill.payment_status === "paid" ? "success" : "secondary"}>
                          {bill.payment_status === "paid" ? "Paid" : "Unpaid"}
                        </Badge>
                        {bill.paid_at && (
                          <span className="text-[11px] text-muted-foreground">
                            {formatDate(bill.paid_at)}
                          </span>
                        )}
                        {bill.payment_reference && (
                          <span className="font-mono text-[11px] text-muted-foreground">
                            Ref: {bill.payment_reference}
                          </span>
                        )}
                      </div>
                    </div>

                    <PaymentAction
                      billId={bill.id}
                      isPaid={bill.payment_status === "paid"}
                      isApproved={
                        bill.approval_status !== "pending" && bill.approval_status !== "rejected"
                      }
                    />
                  </div>
                </div>

                {/* Extracted Line Items */}
                {bill.items && bill.items.length > 0 ? (
                  <div className="space-y-2">
                    <h4 className="font-mono text-xs tracking-wider text-muted-foreground uppercase">
                      Extracted Line Items ({bill.items.length})
                    </h4>
                    <div className="overflow-x-auto rounded-lg border border-border">
                      <table className="w-full text-xs">
                        <thead className="border-b border-border bg-muted/50">
                          <tr>
                            <th className="p-2.5 text-left font-medium text-muted-foreground">
                              Item Description
                            </th>
                            <th className="p-2.5 text-right font-medium text-muted-foreground">
                              Qty
                            </th>
                            <th className="p-2.5 text-right font-medium text-muted-foreground">
                              Unit Price
                            </th>
                            <th className="p-2.5 text-right font-medium text-muted-foreground">
                              Tax
                            </th>
                            <th className="p-2.5 text-right font-medium text-muted-foreground">
                              Total
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border">
                          {bill.items.map((item, idx) => (
                            <tr key={idx} className="hover:bg-muted/20">
                              <td className="p-2.5 font-medium text-foreground">
                                {item.item_name}
                              </td>
                              <td className="p-2.5 text-right tabular-nums">{item.quantity}</td>
                              <td className="p-2.5 text-right tabular-nums">
                                {formatMoney(item.unit_price, bill.currency)}
                              </td>
                              <td className="p-2.5 text-right tabular-nums">
                                {formatMoney(item.tax, bill.currency)}
                              </td>
                              <td className="p-2.5 text-right font-semibold tabular-nums text-foreground">
                                {formatMoney(item.total, bill.currency)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          )}
        </div>

        <SheetFooter className="flex-row items-center justify-between border-t border-border">
          <Button
            size="sm"
            variant="ghost"
            className="text-destructive hover:bg-destructive/10"
            onClick={() => setConfirmDelete(true)}
          >
            <Trash className="mr-1.5 size-3.5" aria-hidden /> Delete Bill
          </Button>

          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  );
}

function GroundedFieldTile({
  label,
  value,
  selected,
  lowConfidence,
  hasRegion,
  issues,
  onSelect,
  valueClassName = "text-sm font-semibold",
}: {
  label: string;
  value: string;
  selected: boolean;
  lowConfidence: boolean;
  hasRegion: boolean;
  issues: { code: string; message: string }[];
  onSelect: () => void;
  valueClassName?: string;
}) {
  return (
    <div
      onClick={hasRegion ? onSelect : undefined}
      role={hasRegion ? "button" : undefined}
      tabIndex={hasRegion ? 0 : undefined}
      onKeyDown={
        hasRegion
          ? (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onSelect();
              }
            }
          : undefined
      }
      className={`rounded-xl border p-3.5 transition-colors ${
        selected
          ? "border-primary bg-primary/5"
          : lowConfidence || issues.length > 0
            ? "border-warning/60 bg-warning/5"
            : "border-border bg-card/60"
      } ${hasRegion ? "cursor-pointer hover:border-primary/70" : ""}`}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="font-mono text-[10px] tracking-wider text-muted-foreground uppercase">
          {label}
        </p>
        {hasRegion && (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onSelect();
            }}
            className="text-[11px] font-medium text-primary underline-offset-2 hover:underline lg:hidden"
          >
            {selected ? "Hide region" : "Show on document"}
          </button>
        )}
      </div>
      <p
        className={`mt-1 break-all ${lowConfidence ? "text-warning" : "text-foreground"} ${valueClassName}`}
      >
        {value}
      </p>
      {issues.map((issue) => (
        <p key={issue.code} className="mt-1 text-[11px] text-warning">
          {issue.message}
        </p>
      ))}
    </div>
  );
}
