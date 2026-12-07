"""Purchase records for the sample company (see `tenancy.sample`).

Five regular suppliers and three months of bills: most approved and paid,
some still to pay, two waiting for approval and one that needs a look.
"""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Any

from shared.events import Events, publish, subscribe
from tenancy.sample import record_sample_activity

from purchase.backend.events.registry import PURCHASE_BILL_CONFIRMED
from purchase.backend.models import (
    ApprovalStatus,
    BillStatus,
    PaymentStatus,
    PurchaseBill,
    Vendor,
)

VENDORS = [
    ("Kaveri Pipes & Fittings", "33AAKFK2231M1Z5"),
    ("Sri Lakshmi Electricals", "33ABCPL4410Q1Z2"),
    ("Chemtreat Water Solutions", "33AAECC7781R1ZX"),
    ("Tamil Nadu Pump House", "33AACFT5562N1Z9"),
    ("Annai Hardware Stores", "33BDOPA6612K1ZQ"),
]

# vendor index, invoice no., days ago, taxable value, item, approval, paid
BILLS = [
    (0, "KPF/2411", 82, "46200", "HDPE pipe 110 mm, 6 kg/cm2", "approved", True),
    (2, "CTW-0918", 76, "38400", "Alum and polyelectrolyte, 500 kg", "approved", True),
    (1, "SLE/1187", 70, "12850", "MCB panel and cabling", "approved", True),
    (3, "TNPH-552", 63, "118000", "Submersible pump 7.5 HP", "approved", True),
    (4, "AHS-3301", 55, "6420", "Fasteners and gaskets", "approved", True),
    (2, "CTW-0961", 47, "41200", "Chlorine tonner refill", "approved", True),
    (0, "KPF/2486", 39, "28750", "Gate valves 100 mm", "approved", True),
    (1, "SLE/1240", 30, "9860", "Starter contactor set", "approved", False),
    (3, "TNPH-581", 21, "64500", "Pump overhaul, Perungudi STP", "approved", False),
    (2, "CTW-1003", 12, "39800", "Alum and polyelectrolyte, 500 kg", "approved", False),
    (4, "AHS-3388", 6, "4870", "PVC fittings, site stock", "pending", False),
    (0, "KPF/2533", 3, "52300", "DI pipe 150 mm and bends", "pending", False),
    (1, "SLE/1262", 1, "15600", "Cable drum 4 core 16 sq mm", "attention", False),
]


def register() -> None:
    subscribe(Events.SAMPLE_DATA_REQUESTED, seed_sample, critical=True)


def seed_sample(*, tenant, owner, today: datetime.date, **_: Any) -> None:
    vendors = [
        Vendor.objects.get_or_create(tenant=tenant, name=name, defaults={"gst_number": gstin})[0]
        for name, gstin in VENDORS
    ]
    for index, number, days_ago, taxable, item, approval, paid in BILLS:
        vendor = vendors[index]
        value = Decimal(taxable)
        half_tax = (value * Decimal("0.09")).quantize(Decimal("0.01"))
        bought = today - datetime.timedelta(days=days_ago)
        attention = approval == "attention"
        bill, created = PurchaseBill.objects.get_or_create(
            tenant=tenant,
            seller_name=vendor.name,
            invoice_number=number,
            defaults={
                "vendor": vendor,
                "purchase_date": bought,
                "invoice_date": bought,
                "due_date": bought + datetime.timedelta(days=30),
                "gst_number": vendor.gst_number,
                "items": [{"description": item, "quantity": 1, "amount": str(value)}],
                "total_quantity": Decimal(1),
                "tax_amount": half_tax * 2,
                "cgst": half_tax,
                "sgst": half_tax,
                "total_rate": value + half_tax * 2,
                "source_channel": "telegram" if days_ago % 2 else "email",
                "status": BillStatus.NEEDS_ATTENTION if attention else BillStatus.PROCESSED,
                "approval_status": (
                    ApprovalStatus.APPROVED if approval == "approved" else ApprovalStatus.PENDING
                ),
                "approved_by_label": "Owner" if approval == "approved" else "",
                "payment_status": PaymentStatus.PAID if paid else PaymentStatus.UNPAID,
                "paid_at": (
                    datetime.datetime.combine(
                        bought + datetime.timedelta(days=12), datetime.time(11), datetime.UTC
                    )
                    if paid
                    else None
                ),
                "confidence_score": Decimal("0.71") if attention else Decimal("0.96"),
                "verification": (
                    [
                        {
                            "code": "total_mismatch",
                            "passed": False,
                            "message": "Line items add up to less than the bill total.",
                            "field": "total_rate",
                        }
                    ]
                    if attention
                    else []
                ),
            },
        )
        if created:
            record_sample_activity(
                action="purchase.bill.ingested",
                module="purchase",
                instance=bill,
                changes={"vendor": vendor.name, "amount": str(bill.total_rate)},
            )
            if approval == "approved":
                from purchase.backend.services.purchase_bill import bill_posting

                # Into the books, as an approval does it.
                publish(
                    PURCHASE_BILL_CONFIRMED, instance=bill, actor=owner, posting=bill_posting(bill)
                )
                record_sample_activity(
                    action="purchase.bill.approved",
                    module="purchase",
                    instance=bill,
                    changes={"vendor": vendor.name, "amount": str(bill.total_rate)},
                )
