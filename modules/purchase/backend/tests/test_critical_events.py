"""Purchase bill events are published inside the transaction that changed the
bill, so a critical subscriber commits or rolls back with it. See ADR-0003."""

from __future__ import annotations

import datetime

import pytest
from shared.events import subscribe, unsubscribe

from purchase.backend.events.registry import (
    PURCHASE_BILL_CONFIRMED,
    PURCHASE_BILL_DELETED,
    PURCHASE_BILL_PAID,
    PURCHASE_BILL_PROCESSED,
    PURCHASE_BILL_UNPAID,
)
from purchase.backend.models import ApprovalStatus, BillStatus, PaymentStatus, PurchaseBill
from purchase.backend.services.purchase_bill import PurchaseBillService

EVENTS = (PURCHASE_BILL_PROCESSED, PURCHASE_BILL_PAID, PURCHASE_BILL_UNPAID, PURCHASE_BILL_DELETED)


@pytest.fixture
def bill(db, tenant) -> PurchaseBill:
    return PurchaseBill.objects.create(
        tenant=tenant,
        seller_name="Vendor Inc.",
        purchase_date=datetime.date(2026, 7, 20),
        total_rate="150.00",
        currency="INR",
        status=BillStatus.NEEDS_ATTENTION,
        approval_status=ApprovalStatus.APPROVED,
        approved_by_label="Test",
        payment_status="unpaid",
        confidence_score=0.5,
    )


@pytest.fixture
def critical():
    registered = []

    def add(handler):
        for event in EVENTS:
            subscribe(event, handler, critical=True)
        registered.append(handler)

    yield add
    for handler in registered:
        for event in EVENTS:
            unsubscribe(event, handler)


def test_every_bill_event_reaches_critical_subscribers(critical, bill):
    seen = []
    critical(lambda event, **_: seen.append(event))
    service = PurchaseBillService()

    service.update_bill(bill=bill, actor=None, data={"seller_name": "Vendor Ltd."})
    service.mark_paid(bill=bill, actor=None)
    service.unmark_paid(bill=bill, actor=None)
    service.delete_bill(bill=bill, actor=None)

    assert seen == [
        PURCHASE_BILL_PROCESSED,
        PURCHASE_BILL_PAID,
        PURCHASE_BILL_UNPAID,
        PURCHASE_BILL_DELETED,
    ]


def test_a_failed_posting_leaves_the_bill_unpaid(critical, bill):
    def broken(**_):
        raise RuntimeError("ledger refused the payment")

    critical(broken)
    with pytest.raises(RuntimeError):
        PurchaseBillService().mark_paid(bill=bill, actor=None)

    bill.refresh_from_db()
    assert bill.payment_status == PaymentStatus.UNPAID


@pytest.fixture
def confirmed():
    """Records every `purchase.bill.confirmed` payload."""
    seen = []

    def handler(event, instance=None, posting=None, **_):
        seen.append((instance.id, posting))

    subscribe(PURCHASE_BILL_CONFIRMED, handler, critical=True)
    yield seen
    unsubscribe(PURCHASE_BILL_CONFIRMED, handler)


def test_approving_a_bill_confirms_it_with_its_figures(confirmed, bill):
    bill.status = BillStatus.PROCESSED
    bill.approval_status = ApprovalStatus.PENDING
    bill.invoice_number = "INV-9"
    bill.itc_eligible = False
    bill.save()

    PurchaseBillService().approve_bill(bill=bill, actor=None)

    assert len(confirmed) == 1
    bill_id, posting = confirmed[0]
    assert bill_id == bill.id
    assert posting["date"] == datetime.date(2026, 7, 20)
    assert posting["reference"] == "INV-9"
    assert str(posting["total"]) == "150.00"
    assert posting["itc_eligible"] is False


def test_paying_a_bill_confirms_it(confirmed, bill):
    PurchaseBillService().mark_paid(bill=bill, actor=None)
    assert [bill_id for bill_id, _ in confirmed] == [bill.id]


def test_backfill_confirms_approved_and_paid_bills(confirmed, bill, tenant):
    from django.core.management import call_command

    pending = PurchaseBill.objects.create(
        tenant=tenant,
        seller_name="Other",
        purchase_date=datetime.date(2026, 7, 21),
        total_rate="10.00",
        approval_status=ApprovalStatus.PENDING,
    )
    call_command("purchase_ledger_backfill", "--dry-run")
    assert confirmed == []

    call_command("purchase_ledger_backfill")
    assert [bill_id for bill_id, _ in confirmed] == [bill.id]
    assert pending.id not in [bill_id for bill_id, _ in confirmed]
