"""Invoices for the sample company (see `tenancy.sample`).

Four customers on monthly AMC contracts plus a couple of sales bills, three
months deep: older ones paid, recent ones out, one overdue. Numbers come from
the real sequence and each invoice posts to the ledger the way a generated
one does, so the books and dashboards agree with the register.
"""

from __future__ import annotations

import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from finance.backend.events.registry import INVOICE_GENERATED
from finance.backend.models.invoice import Customer, Invoice, InvoiceLine
from finance.backend.services.numbering import InvoiceNumberingService, format_invoice_number
from finance.backend.services.words import rupees_in_words
from sequences.services import financial_year_for
from shared.events import Events, publish, subscribe
from tenancy.sample import month_back, record_sample_activity

# name, facility, address, gstin, monthly AMC value
CUSTOMERS = [
    (
        "Chennai Metrowater",
        "Perungudi STP",
        "Perungudi, Chennai 600096",
        "33AAAGC0012D1ZK",
        "185000",
    ),
    (
        "SIPCOT Industrial Park",
        "Irungattukottai CETP",
        "Sriperumbudur 602117",
        "33AAACS4471B1Z0",
        "142000",
    ),
    (
        "Hosur Municipal Corporation",
        "Hosur WTP",
        "Bagalur Road, Hosur 635109",
        "33AAALH2290F1ZT",
        "96500",
    ),
    (
        "Sri Venkateswara Textiles",
        "Effluent treatment plant",
        "Tiruppur 641604",
        "33AAFCS8834L1ZB",
        "58000",
    ),
]

SALES = [
    (1, 18, "Dosing pump with controller, supply and fix", "2", "48500"),
    (3, 9, "Membrane cartridges, RO skid", "12", "6400"),
]


def register() -> None:
    subscribe(Events.SAMPLE_DATA_REQUESTED, seed_sample, critical=True)


def seed_sample(*, tenant, owner, today: datetime.date, **_: Any) -> None:
    customers = [
        Customer.objects.get_or_create(
            tenant=tenant,
            name=name,
            defaults={
                "facility": facility,
                "address": address,
                "gstin": gstin,
                "state": "Tamil Nadu",
            },
        )[0]
        for name, facility, address, gstin, _value in CUSTOMERS
    ]
    for months_ago in (3, 2, 1):
        year, month = month_back(today, months_ago)
        issued = datetime.date(year, month, 28) + datetime.timedelta(days=4)
        for customer, row in zip(customers, CUSTOMERS, strict=True):
            label = datetime.date(year, month, 1).strftime("%B %Y")
            _invoice(
                tenant,
                owner,
                today,
                customer=customer,
                invoice_type="amc",
                issued=issued,
                period=(year, month),
                lines=[(f"Operation and maintenance, {customer.facility}, {label}", "1", row[4])],
                # Older AMC bills are settled; last month's are still out,
                # except the textile mill, which is overdue from two months back.
                paid=months_ago == 3 or (months_ago == 2 and customer.name != CUSTOMERS[3][0]),
            )
    for index, days_ago, description, quantity, rate in SALES:
        _invoice(
            tenant,
            owner,
            today,
            customer=customers[index],
            invoice_type="sales",
            issued=today - datetime.timedelta(days=days_ago),
            period=None,
            lines=[(description, quantity, rate)],
            paid=False,
        )


def _invoice(tenant, owner, today, *, customer, invoice_type, issued, period, lines, paid) -> None:
    existing = Invoice.objects.filter(
        tenant=tenant, customer=customer, invoice_type=invoice_type, invoice_date=issued
    )
    if existing.exists():
        return
    subtotal = sum((Decimal(q) * Decimal(r) for _d, q, r in lines), Decimal(0))
    half = (subtotal * Decimal("0.09")).quantize(Decimal("0.01"), ROUND_HALF_UP)
    exact = subtotal + half * 2
    total = exact.quantize(Decimal(1), ROUND_HALF_UP)
    year = financial_year_for(issued)
    sequence = InvoiceNumberingService().reserve(tenant=tenant, financial_year=year)
    invoice = Invoice.objects.create(
        tenant=tenant,
        invoice_type=invoice_type,
        number=format_invoice_number(sequence, year),
        financial_year=year,
        sequence_number=sequence,
        invoice_date=issued,
        customer=customer,
        consignee_name=customer.name,
        consignee_address=customer.address,
        facility=customer.facility,
        gstin=customer.gstin,
        tax_mode="cgst_sgst",
        gst_rate=Decimal(18),
        period_year=period[0] if period else None,
        period_month=period[1] if period else None,
        period_text=datetime.date(*period, 1).strftime("%B %Y") if period else "",
        subtotal=subtotal,
        cgst_amount=half,
        sgst_amount=half,
        round_off=total - exact,
        total=total,
        amount_in_words=rupees_in_words(total),
        due_date=issued + datetime.timedelta(days=30),
        payment_status="paid" if paid else "unpaid",
        paid_at=(
            datetime.datetime.combine(
                issued + datetime.timedelta(days=21), datetime.time(12), datetime.UTC
            )
            if paid
            else None
        ),
        generated_by=owner,
    )
    for position, (description, quantity, rate) in enumerate(lines, start=1):
        InvoiceLine.objects.create(
            invoice=invoice,
            position=position,
            description=description,
            hsn="998719" if invoice_type == "amc" else "842121",
            quantity=Decimal(quantity),
            uom="Job" if invoice_type == "amc" else "Nos",
            rate=Decimal(rate),
            amount=Decimal(quantity) * Decimal(rate),
        )
    publish(INVOICE_GENERATED, instance=invoice, actor=owner)
    record_sample_activity(
        action="finance.invoice_generated",
        module="finance",
        instance=invoice,
        changes={"number": invoice.number, "customer": customer.name, "total": str(total)},
    )
