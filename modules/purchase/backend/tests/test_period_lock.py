"""Purchase bills follow the platform period lock: once a month is locked,
bills dated in it stop changing, and no bill can be moved into it."""

from __future__ import annotations

import pytest
from periods.services import PeriodService

from purchase.backend.models import ApprovalStatus, BillStatus, PurchaseBill

BASE = "/api/v1/purchase/bills"


@pytest.fixture
def july_bill(db, tenant) -> PurchaseBill:
    return PurchaseBill.objects.create(
        tenant=tenant,
        seller_name="Vendor Inc.",
        purchase_date="2026-07-20",
        total_rate="150.00",
        currency="INR",
        document_url="https://storage.internal/a.pdf",
        status=BillStatus.PROCESSED,
        approval_status=ApprovalStatus.APPROVED,
        approved_by_label="Test",
        payment_status="unpaid",
        confidence_score=0.95,
    )


@pytest.fixture
def july_locked(tenant):
    PeriodService().lock(tenant=tenant, year=2026, month=7)


def test_a_bill_in_a_locked_month_cannot_be_edited(auth_client, owner, july_bill, july_locked):
    resp = auth_client(owner).patch(
        f"{BASE}/{july_bill.id}/update-bill/", {"seller_name": "Changed"}, format="json"
    )
    assert resp.status_code == 409
    july_bill.refresh_from_db()
    assert july_bill.seller_name == "Vendor Inc."


def test_a_bill_in_a_locked_month_cannot_be_marked_paid(auth_client, owner, july_bill, july_locked):
    resp = auth_client(owner).post(f"{BASE}/{july_bill.id}/mark-paid/")
    assert resp.status_code == 409
    july_bill.refresh_from_db()
    assert july_bill.payment_status == "unpaid"


def test_a_bill_in_a_locked_month_cannot_be_deleted(auth_client, owner, july_bill, july_locked):
    resp = auth_client(owner).delete(f"{BASE}/{july_bill.id}/")
    assert resp.status_code == 409
    assert PurchaseBill.objects.filter(id=july_bill.id).exists()


def test_a_bill_cannot_be_moved_into_a_locked_month(auth_client, owner, tenant, july_bill):
    PeriodService().lock(tenant=tenant, year=2026, month=6)
    resp = auth_client(owner).patch(
        f"{BASE}/{july_bill.id}/update-bill/", {"purchase_date": "2026-06-30"}, format="json"
    )
    assert resp.status_code == 409


def test_bills_in_open_months_still_change(auth_client, owner, july_bill):
    resp = auth_client(owner).post(f"{BASE}/{july_bill.id}/mark-paid/")
    assert resp.status_code == 200
