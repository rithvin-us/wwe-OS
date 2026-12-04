"""W1, W2, W5, W6: Verification engine, approval workflow, deadlines, and 10 golden bills."""

from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from approvals.services import ApprovalService
from audit.models import AuditLog
from deadlines.services import DeadlineService
from django.utils import timezone
from rules.validators import compute_gst_check_digit, validate_gst_checksum

from purchase.backend.models import ApprovalStatus, BillStatus, PaymentStatus, PurchaseBill, Vendor
from purchase.backend.services.purchase_bill import PurchaseBillService
from purchase.backend.services.verification import verify_purchase_bill

pytestmark = pytest.mark.django_db


def _valid_gstin(prefix14: str) -> str:
    return prefix14 + compute_gst_check_digit(prefix14)


VALID_TN_GSTIN = _valid_gstin("33ABCDE1234F1Z")
VALID_KA_GSTIN = _valid_gstin("29ABCDE1234F1Z")


def test_gstin_checksum_validator():
    assert validate_gst_checksum(VALID_TN_GSTIN) is True
    assert validate_gst_checksum(VALID_KA_GSTIN) is True
    bad = VALID_TN_GSTIN[:-1] + ("0" if VALID_TN_GSTIN[-1] != "0" else "1")
    assert validate_gst_checksum(bad) is False


@pytest.mark.parametrize(
    ("case_name", "overrides", "expected_status", "expected_failed_codes"),
    [
        # 1. Clean intra-state GST bill
        (
            "clean_intra_state",
            {
                "gst_number": VALID_TN_GSTIN,
                "items": [
                    {
                        "item_name": "Valves",
                        "quantity": 10,
                        "unit_price": 100,
                        "tax": 180,
                        "total": 1000,
                    }
                ],
                "tax_amount": Decimal("180.00"),
                "cgst": Decimal("90.00"),
                "sgst": Decimal("90.00"),
                "igst": Decimal("0.00"),
                "total_rate": Decimal("1180.00"),
                "confidence_score": Decimal("0.94"),
            },
            BillStatus.PROCESSED,
            set(),
        ),
        # 2. Clean inter-state IGST bill
        (
            "clean_inter_state_igst",
            {
                "gst_number": VALID_KA_GSTIN,
                "items": [
                    {
                        "item_name": "Pipes",
                        "quantity": 5,
                        "unit_price": 200,
                        "tax": 180,
                        "total": 1000,
                    }
                ],
                "tax_amount": Decimal("180.00"),
                "cgst": Decimal("0.00"),
                "sgst": Decimal("0.00"),
                "igst": Decimal("180.00"),
                "total_rate": Decimal("1180.00"),
                "confidence_score": Decimal("0.91"),
            },
            BillStatus.PROCESSED,
            set(),
        ),
        # 3. Line items math mismatch
        (
            "line_items_mismatch",
            {
                "gst_number": VALID_TN_GSTIN,
                "items": [
                    {
                        "item_name": "Motor",
                        "quantity": 2,
                        "unit_price": 500,
                        "tax": 180,
                        "total": 1000,
                    }
                ],
                "tax_amount": Decimal("180.00"),
                "cgst": Decimal("90.00"),
                "sgst": Decimal("90.00"),
                "total_rate": Decimal("2500.00"),
                "confidence_score": Decimal("0.92"),
            },
            BillStatus.NEEDS_ATTENTION,
            {"line_items_math"},
        ),
        # 4. Mixed CGST+SGST and IGST
        (
            "mixed_cgst_igst",
            {
                "gst_number": VALID_TN_GSTIN,
                "tax_amount": Decimal("180.00"),
                "cgst": Decimal("90.00"),
                "sgst": Decimal("0.00"),
                "igst": Decimal("90.00"),
                "total_rate": Decimal("1180.00"),
                "confidence_score": Decimal("0.90"),
            },
            BillStatus.NEEDS_ATTENTION,
            {"gst_split"},
        ),
        # 5. Intra-state supplier charging IGST instead of CGST+SGST
        (
            "place_of_supply_mismatch",
            {
                "gst_number": VALID_TN_GSTIN,
                "tax_amount": Decimal("180.00"),
                "cgst": Decimal("0.00"),
                "sgst": Decimal("0.00"),
                "igst": Decimal("180.00"),
                "total_rate": Decimal("1180.00"),
                "confidence_score": Decimal("0.90"),
            },
            BillStatus.NEEDS_ATTENTION,
            {"gst_split"},
        ),
        # 6. Bad GSTIN checksum
        (
            "bad_gstin_checksum",
            {
                "gst_number": VALID_TN_GSTIN[:-1] + ("0" if VALID_TN_GSTIN[-1] != "0" else "1"),
                "total_rate": Decimal("500.00"),
                "confidence_score": Decimal("0.93"),
            },
            BillStatus.NEEDS_ATTENTION,
            {"gstin_checksum"},
        ),
        # 7. Duplicate bill flag
        (
            "duplicate_bill",
            {
                "gst_number": VALID_TN_GSTIN,
                "is_duplicate": True,
                "total_rate": Decimal("500.00"),
                "confidence_score": Decimal("0.93"),
            },
            BillStatus.NEEDS_ATTENTION,
            {"duplicate"},
        ),
        # 8. New vendor above threshold (₹25,000)
        (
            "new_vendor_high_amount",
            {
                "gst_number": VALID_TN_GSTIN,
                "total_rate": Decimal("40000.00"),
                "confidence_score": Decimal("0.95"),
            },
            BillStatus.NEEDS_ATTENTION,
            {"amount_anomaly"},
        ),
        # 9. Low overall extraction confidence
        (
            "low_confidence",
            {
                "gst_number": VALID_TN_GSTIN,
                "total_rate": Decimal("800.00"),
                "confidence_score": Decimal("0.55"),
            },
            BillStatus.NEEDS_ATTENTION,
            {"extraction_confidence"},
        ),
        # 10. Low per-field extraction confidence
        (
            "low_field_confidence",
            {
                "gst_number": VALID_TN_GSTIN,
                "total_rate": Decimal("800.00"),
                "confidence_score": Decimal("0.88"),
                "raw_extraction": {"field_confidence": {"grand_total": 0.45}},
            },
            BillStatus.NEEDS_ATTENTION,
            {"extraction_confidence"},
        ),
    ],
)
def test_golden_bill_verification_cases(
    tenant, case_name, overrides, expected_status, expected_failed_codes
):
    tenant.config = {**tenant.config, "gstin": VALID_TN_GSTIN}
    tenant.save(update_fields=["config"])

    bill = PurchaseBill.objects.create(
        tenant=tenant,
        seller_name="Golden Supplies",
        purchase_date=datetime.date(2026, 8, 1),
        total_rate=overrides.get("total_rate", Decimal("1000.00")),
        currency="INR",
        document_url="https://storage.internal/golden.pdf",
        gst_number=overrides.get("gst_number", ""),
        items=overrides.get("items", []),
        tax_amount=overrides.get("tax_amount", Decimal("0.00")),
        cgst=overrides.get("cgst", Decimal("0.00")),
        sgst=overrides.get("sgst", Decimal("0.00")),
        igst=overrides.get("igst", Decimal("0.00")),
        is_duplicate=overrides.get("is_duplicate", False),
        confidence_score=overrides.get("confidence_score", Decimal("0.90")),
        raw_extraction=overrides.get("raw_extraction", {}),
    )
    checks = verify_purchase_bill(bill, tenant=tenant)
    failed = {c.code for c in checks if not c.passed}
    assert failed == expected_failed_codes, f"{case_name}: got {failed}"
    status = BillStatus.NEEDS_ATTENTION if failed else BillStatus.PROCESSED
    assert status == expected_status


def test_amount_anomaly_triggers_above_3x_six_month_median(tenant):
    vendor = Vendor.objects.create(
        tenant=tenant, name="Regular Supplier", gst_number=VALID_TN_GSTIN
    )
    for i, amt in enumerate(("1000.00", "1100.00", "900.00")):
        PurchaseBill.objects.create(
            tenant=tenant,
            vendor=vendor,
            seller_name=vendor.name,
            purchase_date=datetime.date(2026, 7, 1 + i),
            total_rate=Decimal(amt),
            currency="INR",
            document_url="https://storage.internal/hist.pdf",
            confidence_score=Decimal("0.95"),
        )
    spike = PurchaseBill.objects.create(
        tenant=tenant,
        vendor=vendor,
        seller_name=vendor.name,
        purchase_date=datetime.date(2026, 8, 5),
        total_rate=Decimal("4500.00"),
        currency="INR",
        document_url="https://storage.internal/spike.pdf",
        confidence_score=Decimal("0.95"),
    )
    checks = verify_purchase_bill(spike, tenant=tenant)
    failed = {c.code: c for c in checks if not c.passed}
    assert "amount_anomaly" in failed
    assert "3×" in failed["amount_anomaly"].message


def test_approval_required_before_mark_paid_and_deadline_integration(
    auth_client, owner, tenant
):
    due = timezone.now().date() + datetime.timedelta(days=5)
    bill = PurchaseBill.objects.create(
        tenant=tenant,
        seller_name="Kaveri Pumps",
        purchase_date=timezone.now().date(),
        due_date=due,
        total_rate=Decimal("2500.00"),
        currency="INR",
        document_url="https://storage.internal/b.pdf",
        status=BillStatus.PROCESSED,
        confidence_score=Decimal("0.95"),
    )
    client = auth_client(owner)

    # Cannot mark paid before approval
    blocked = client.post(f"/api/v1/purchase/bills/{bill.id}/mark-paid/", {}, format="json")
    assert blocked.status_code == 409

    # Appears in platform Approval Center
    pending = ApprovalService().pending(user=owner)
    assert any(p["kind"] == "purchase.bill" and p["object_id"] == str(bill.id) for p in pending)

    # Approve via Approval Center
    ApprovalService().decide(
        user=owner, kind="purchase.bill", object_id=str(bill.id), approve=True, note="Verified"
    )
    bill.refresh_from_db()
    assert bill.approval_status == ApprovalStatus.APPROVED
    assert bill.approved_by_id == owner.id

    # Approved unpaid bill with due date appears in Deadlines
    deadlines = DeadlineService().upcoming(user=owner, within_days=30)
    assert any(
        d["kind"] == "purchase.bill_due" and d["object_id"] == str(bill.id) for d in deadlines
    )

    # Now mark_paid succeeds and records payment_reference
    paid = client.post(
        f"/api/v1/purchase/bills/{bill.id}/mark-paid/",
        {"payment_reference": "UTR-998877"},
        format="json",
    )
    assert paid.status_code == 200
    bill.refresh_from_db()
    assert bill.payment_status == PaymentStatus.PAID
    assert bill.payment_reference == "UTR-998877"

    # Reconciliation report shows approved awaiting payment count
    spec = PurchaseBillService().build_reconciliation_spec(
        bills=PurchaseBill.objects.filter(tenant=tenant)
    )
    assert "Approved, awaiting payment:" in spec.subtitle


def test_automatic_approval_when_enabled_for_known_vendor_under_threshold(tenant):
    vendor = Vendor.objects.create(
        tenant=tenant, name="Trusted Hardware", gst_number=VALID_TN_GSTIN
    )
    PurchaseBill.objects.create(
        tenant=tenant,
        vendor=vendor,
        seller_name=vendor.name,
        purchase_date=datetime.date(2026, 7, 1),
        total_rate=Decimal("1200.00"),
        currency="INR",
        document_url="https://storage.internal/prev.pdf",
        status=BillStatus.PROCESSED,
        confidence_score=Decimal("0.95"),
    )

    tenant.config = {
        **tenant.config,
        "purchase_auto_approve_enabled": True,
        "purchase_auto_approve_max_amount": "5000.00",
    }
    tenant.save(update_fields=["config"])

    bill = PurchaseBillService().ingest(
        data={
            "seller_name": "Trusted Hardware",
            "purchase_date": datetime.date(2026, 8, 2),
            "total_rate": Decimal("1500.00"),
            "currency": "INR",
            "gst_number": VALID_TN_GSTIN,
        },
        raw_extraction={
            "vendor": "Trusted Hardware",
            "grand_total": "1500.00",
            "gst_number": VALID_TN_GSTIN,
            "confidence_score": 0.96,
        },
        tenant=tenant,
    )
    assert bill.status == BillStatus.PROCESSED
    assert bill.approval_status == ApprovalStatus.APPROVED
    assert bill.approved_by_label == "Automatic"
    assert AuditLog.objects.filter(
        tenant=tenant, action="purchase.bill.approved", object_id=str(bill.id)
    ).exists()
