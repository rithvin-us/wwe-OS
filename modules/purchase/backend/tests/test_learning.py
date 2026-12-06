"""Tests for Purchase W4 per-vendor OCR & correction learning loop."""

from __future__ import annotations

import datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from tenancy.models import Tenant

from purchase.backend.models import Vendor, VendorProfile
from purchase.backend.services.learning import (
    hints_for_vendor,
    update_vendor_profile_from_bill,
)
from purchase.backend.services.purchase_bill import PurchaseBillService


@pytest.mark.django_db
def test_vendor_profile_learns_from_ingest_and_correction():
    tenant = Tenant.objects.create(name="Learn Co", slug="learn-co")
    svc = PurchaseBillService()

    bill = svc.ingest(
        data={
            "seller_name": "Acme Supplies Pvt",
            "invoice_number": "INV-100",
            "purchase_date": datetime.date(2026, 5, 1),
            "total_rate": Decimal("1180.00"),
            "tax_amount": Decimal("180.00"),
            "cgst": Decimal("90.00"),
            "sgst": Decimal("90.00"),
            "gst_number": "27AABCU9603R1ZM",
            "items": [{"description": "Paper", "qty": 10, "rate": 100, "amount": 1000}],
        },
        raw_extraction={
            "vendor": "Acme Supplies Pvt",
            "invoice_number": "INV-100",
            "grand_total": "1180.00",
            "cgst": 90,
            "sgst": 90,
            "tax_amount": 180,
            "gst_number": "27AABCU9603R1ZM",
            "confidence_score": 0.72,
        },
        tenant=tenant,
    )

    profile = VendorProfile.objects.get(tenant=tenant, vendor=bill.vendor)
    assert profile.bill_count == 1
    assert profile.usual_gst_type == "cgst_sgst"
    assert "amount" in profile.usual_line_item_layout

    # Simulate operator fixing seller_name typo and invoice_number
    canon_vendor = Vendor.objects.create(
        tenant=tenant,
        name="Acme Supplies Pvt Ltd",
        gst_number="27AABCU9603R1ZM",
    )
    svc.update_bill(
        bill=bill,
        actor=None,
        data={
            "vendor": canon_vendor,
            "seller_name": "Acme Supplies Pvt Ltd",
            "invoice_number": "INV-100A",
        },
    )

    profile = VendorProfile.objects.get(tenant=tenant, vendor=canon_vendor)
    update_vendor_profile_from_bill(bill)
    profile.refresh_from_db()
    assert profile.correction_count >= 2
    assert "invoice_number" in profile.field_corrections
    assert "Acme Supplies Pvt" in profile.alias_names

    hints = hints_for_vendor(
        tenant=tenant,
        seller_hint="Acme Supplies Pvt",
    )
    assert "Acme Supplies Pvt Ltd" in hints
    assert "27AABCU9603R1ZM" in hints
    assert "cgst_sgst" in hints


@pytest.mark.django_db
def test_ingest_passes_vendor_hints_into_ocr():
    tenant = Tenant.objects.create(name="Hint Co", slug="hint-co")
    vendor = Vendor.objects.create(
        tenant=tenant,
        name="Sigma Hardware",
        gst_number="29AABCU9603R1ZI",
    )
    VendorProfile.objects.create(
        tenant=tenant,
        vendor=vendor,
        bill_count=3,
        usual_gst_type="igst",
        usual_line_item_layout="amount,description,rate",
    )

    captured: dict = {}

    def fake_extract(self, document_text="", tenant=None, *, vendor_hints=""):
        captured["vendor_hints"] = vendor_hints
        return {
            "vendor": "Sigma Hardware",
            "invoice_number": "SIG-1",
            "invoice_date": "2026-05-02",
            "gst_number": "29AABCU9603R1ZI",
            "items": [],
            "total_quantity": 1.0,
            "tax_amount": 180.0,
            "cgst": 0.0,
            "sgst": 0.0,
            "igst": 180.0,
            "grand_total": "1180.00",
            "currency": "INR",
            "payment_method": "NEFT",
            "confidence_score": 0.95,
        }

    with patch(
        "purchase.backend.services.purchase_ocr.PurchaseOCRService.extract_from_text",
        new=fake_extract,
    ):
        PurchaseBillService().ingest(
            data={
                "seller_name": "Sigma Hardware",
                "gst_number": "29AABCU9603R1ZI",
                "purchase_date": datetime.date(2026, 5, 2),
                "total_rate": Decimal("1180.00"),
            },
            document_text="Sigma Hardware INV SIG-1 Total 1180",
            tenant=tenant,
        )

    assert "Sigma Hardware" in captured.get("vendor_hints", "")
    assert "igst" in captured.get("vendor_hints", "")
