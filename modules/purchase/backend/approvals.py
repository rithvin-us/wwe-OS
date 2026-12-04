"""Purchase's approval source: processed, unpaid bills awaiting payment approval (W2)."""

from __future__ import annotations

from collections.abc import Iterable

from approvals.registry import Approval, ApprovalSource, register

from purchase.backend.models import ApprovalStatus, BillStatus, PaymentStatus, PurchaseBill


def _bill_pending(tenant) -> Iterable[Approval]:
    qs = PurchaseBill.objects.filter(
        status=BillStatus.PROCESSED,
        payment_status=PaymentStatus.UNPAID,
        approval_status=ApprovalStatus.PENDING,
    ).select_related("vendor")
    if tenant is not None:
        qs = qs.filter(tenant=tenant)
    for bill in qs.order_by("created_at"):
        vendor_name = bill.vendor.name if bill.vendor else bill.seller_name
        yield Approval(
            kind="purchase.bill",
            object_id=str(bill.pk),
            title=f"{vendor_name} · {bill.currency} {bill.total_rate:.2f}",
            requester=vendor_name,
            submitted_at=bill.created_at,
            priority="normal",
            current_step="Awaiting payment approval",
            url=f"/purchase?bill={bill.pk}",
            extra={
                "invoice_number": bill.invoice_number,
                "purchase_date": str(bill.purchase_date),
                "total_rate": str(bill.total_rate),
                "currency": bill.currency,
            },
        )


def _bill_decide(object_id: str, *, approve: bool, actor, note: str = "") -> None:
    from purchase.backend.services.purchase_bill import PurchaseBillService

    bill = PurchaseBill.objects.get(pk=object_id)
    if approve:
        PurchaseBillService().approve_bill(bill=bill, actor=actor, note=note)
    else:
        PurchaseBillService().reject_bill(bill=bill, actor=actor, note=note)


def register_approvals() -> None:
    register(
        ApprovalSource(
            kind="purchase.bill",
            label="Purchase bill",
            view_permission="purchase.bill.read",
            decide_permission="purchase.bill.approve",
            pending=_bill_pending,
            decide=_bill_decide,
        )
    )
