"""Purchase's deadline source: approved, unpaid bills with a due date (W5)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

from deadlines.registry import Deadline, DeadlineSource, register

from purchase.backend.models import ApprovalStatus, PaymentStatus, PurchaseBill


def _upcoming_bill_dues(tenant, within_days: int) -> Iterable[Deadline]:
    today = date.today()
    horizon = today + timedelta(days=within_days)
    qs = (
        PurchaseBill.objects.filter(
            approval_status=ApprovalStatus.APPROVED,
            payment_status=PaymentStatus.UNPAID,
            due_date__isnull=False,
            due_date__lte=horizon,
        )
        .select_related("vendor")
        .order_by("due_date")
    )
    if tenant is not None:
        qs = qs.filter(tenant=tenant)

    for bill in qs:
        vendor_name = bill.vendor.name if bill.vendor else bill.seller_name
        days_remaining = (bill.due_date - today).days
        yield Deadline(
            kind="purchase.bill_due",
            label=f"Pay {vendor_name} · {bill.currency} {bill.total_rate:.2f}",
            due_date=bill.due_date,
            days_remaining=days_remaining,
            is_overdue=days_remaining < 0,
            url=f"/purchase?bill={bill.pk}",
            object_id=str(bill.pk),
            extra={
                "invoice_number": bill.invoice_number,
                "total_rate": str(bill.total_rate),
                "currency": bill.currency,
            },
        )


def register_deadlines() -> None:
    register(
        DeadlineSource(
            kind="purchase.bill_due",
            label="Purchase bill due",
            permission="purchase.bill.read",
            upcoming=_upcoming_bill_dues,
        )
    )
