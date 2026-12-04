"""Purchase bill events are published inside the transaction that changed the
bill, so a critical subscriber commits or rolls back with it. See ADR-0003."""

from __future__ import annotations

import datetime

import pytest
from shared.events import subscribe, unsubscribe

from purchase.backend.events.registry import (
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
