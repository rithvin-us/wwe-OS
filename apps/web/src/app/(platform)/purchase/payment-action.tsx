"use client";

import { Badge } from "@bop/ui/components/badge";
import { Button } from "@bop/ui/components/button";
import { Input } from "@bop/ui/components/input";
import { Popover, PopoverContent, PopoverTrigger } from "@bop/ui/components/popover";
import { useState, useTransition } from "react";
import { toast } from "sonner";

import { markBillPaidAction, unmarkBillPaidAction } from "@/app/(platform)/purchase/actions";

export function PaymentAction({
  billId,
  isPaid,
  isApproved = true,
}: {
  billId: string;
  isPaid: boolean;
  isApproved?: boolean;
}) {
  const [pending, startTransition] = useTransition();
  const [open, setOpen] = useState(false);
  const [paymentRef, setPaymentRef] = useState("");

  function run() {
    startTransition(async () => {
      const result = isPaid
        ? await unmarkBillPaidAction(billId)
        : await markBillPaidAction(billId, paymentRef);
      if (result.ok) {
        toast.success(result.message);
        setOpen(false);
        setPaymentRef("");
      } else {
        toast.error(result.message);
      }
    });
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          className="cursor-pointer transition-transform active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded"
        >
          {isPaid ? (
            <Badge variant="success" className="cursor-pointer hover:opacity-85">
              Paid
            </Badge>
          ) : (
            <Badge variant="secondary" className="cursor-pointer hover:opacity-85">
              Unpaid
            </Badge>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-72 space-y-3">
        <p className="text-xs text-muted-foreground">
          {isPaid
            ? "Mark this purchase bill as unpaid again?"
            : isApproved
              ? "Record payment reference (optional) and confirm paid."
              : "Approve this bill before marking it paid."}
        </p>
        {!isPaid && isApproved ? (
          <div>
            <label className="mb-1 block text-xs font-medium text-muted-foreground">
              Payment reference
            </label>
            <Input
              placeholder="UTR / Cheque / Ref"
              value={paymentRef}
              onChange={(e) => setPaymentRef(e.target.value)}
            />
          </div>
        ) : null}
        <div className="flex items-center justify-end gap-2">
          <Button size="sm" variant="outline" onClick={() => setOpen(false)}>
            Cancel
          </Button>
          <Button size="sm" onClick={run} disabled={pending || (!isPaid && !isApproved)}>
            {isPaid ? "Unmark paid" : "Confirm paid"}
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}
