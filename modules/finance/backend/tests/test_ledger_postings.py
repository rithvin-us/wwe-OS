"""Automatic ledger postings for invoices and purchase bills (Phase 2 step 3).

Purchase bills are exercised through their event contract (`posting=` mapping),
so this suite never imports the purchase module's models."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.db import transaction
from django.utils import timezone
from finance.backend.ledger import chart
from finance.backend.ledger.models import Account, JournalEntry
from finance.backend.ledger.postings import (
    SOURCE_INVOICE,
    SOURCE_PURCHASE_BILL,
    active_entry,
    invoice_lines,
    purchase_bill_lines,
)
from finance.backend.ledger.services import LedgerService, seed_chart_of_accounts
from finance.backend.models.invoice import InvoiceType
from finance.backend.services.invoice import InvoiceService
from periods.services import PeriodService
from purchase.backend.events.registry import (
    PURCHASE_BILL_CONFIRMED,
    PURCHASE_BILL_DELETED,
    PURCHASE_BILL_PROCESSED,
    PURCHASE_BILL_REJECTED,
)
from shared.events import publish
from shared.exceptions import ConflictError

pytestmark = pytest.mark.django_db

JULY = date(2026, 7, 26)


def _entries(tenant, source_type, source_id):
    return JournalEntry.objects.filter(
        tenant=tenant, source_type=source_type, source_id=str(source_id)
    )


def _balance(tenant, code):
    return LedgerService().balance(account=Account.objects.get(tenant=tenant, code=code))


def _lines(entry):
    return {
        (line.account.code, line.debit, line.credit)
        for line in entry.lines.select_related("account")
    }


@pytest.fixture
def invoice(tenant, customer, line_items):
    return InvoiceService().generate(
        tenant=tenant,
        invoice_type=InvoiceType.AMC,
        invoice_date=JULY,
        customer=customer,
        lines=line_items(),
    )


# --------------------------------------------------------------------------- #
# Builders
# --------------------------------------------------------------------------- #
def test_invoice_lines_balance_with_round_off_on_either_side():
    base = {
        "invoice_type": "sales",
        "subtotal": Decimal("1000.40"),
        "cgst_amount": Decimal("90.04"),
        "sgst_amount": Decimal("90.04"),
        "igst_amount": Decimal("0"),
    }
    up = SimpleNamespace(**base, round_off=Decimal("0.52"), total=Decimal("1181.00"))
    down = SimpleNamespace(**base, round_off=Decimal("-0.48"), total=Decimal("1180.00"))
    for invoice in (up, down):
        lines = invoice_lines(invoice)
        debit = sum(Decimal(str(line.debit)) for line in lines)
        credit = sum(Decimal(str(line.credit)) for line in lines)
        assert debit == credit
    assert any(line.account == chart.SALES_INCOME for line in invoice_lines(up))


def test_bill_lines_claim_input_gst_only_when_eligible():
    posting = {"total": "1180.00", "tax": "180.00", "cgst": "90.00", "sgst": "90.00", "igst": "0"}
    eligible = {(line.account, line.debit, line.credit) for line in purchase_bill_lines(posting)}
    assert (chart.PURCHASES, Decimal("1000.00"), 0) in eligible
    assert (chart.INPUT_CGST, Decimal("90.00"), 0) in eligible
    assert (chart.TRADE_PAYABLES, 0, Decimal("1180.00")) in eligible

    blocked = purchase_bill_lines({**posting, "itc_eligible": False})
    assert [(line.account, line.debit) for line in blocked if line.debit] == [
        (chart.PURCHASES, Decimal("1180.00"))
    ]


def test_bill_without_a_gst_split_books_the_tax_as_cost():
    lines = purchase_bill_lines({"total": "500.00", "tax": "76.27"})
    assert [(line.account, line.debit) for line in lines if line.debit] == [
        (chart.PURCHASES, Decimal("500.00"))
    ]


# --------------------------------------------------------------------------- #
# Invoices
# --------------------------------------------------------------------------- #
def test_generating_an_invoice_posts_receivable_income_and_output_gst(tenant, invoice):
    entry = active_entry(tenant=tenant, source_type=SOURCE_INVOICE, source_id=invoice.id)
    assert entry is not None
    assert entry.entry_date == JULY
    assert entry.total == invoice.total
    assert invoice.number in entry.narration
    assert _balance(tenant, chart.TRADE_RECEIVABLES) == invoice.total
    assert _balance(tenant, chart.AMC_INCOME) == invoice.subtotal
    output_gst = sum(
        _balance(tenant, code) for code in (chart.OUTPUT_CGST, chart.OUTPUT_SGST, chart.OUTPUT_IGST)
    )
    assert output_gst == invoice.cgst_amount + invoice.sgst_amount + invoice.igst_amount


def test_cancelling_an_invoice_reverses_its_entry(tenant, invoice):
    InvoiceService().cancel(invoice=invoice, reason="Raised twice")
    entries = _entries(tenant, SOURCE_INVOICE, invoice.id)
    assert entries.count() == 2
    assert active_entry(tenant=tenant, source_type=SOURCE_INVOICE, source_id=invoice.id) is None
    assert _balance(tenant, chart.TRADE_RECEIVABLES) == 0
    assert _balance(tenant, chart.AMC_INCOME) == 0


def test_deleting_an_invoice_reverses_its_entry(tenant, invoice):
    InvoiceService().delete(invoice=invoice)
    assert _entries(tenant, SOURCE_INVOICE, invoice.id).count() == 2
    assert _balance(tenant, chart.TRADE_RECEIVABLES) == 0


def _correction(customer, lines):
    return {
        "invoice_type": InvoiceType.AMC,
        "invoice_date": JULY,
        "customer": customer,
        "lines": lines,
    }


def test_correcting_an_invoice_without_changing_figures_keeps_its_entry(tenant, invoice, customer):
    lines = [{"description": "Water treatment service 1", "quantity": 1, "rate": 10000}]
    InvoiceService().update(invoice=invoice, **_correction(customer, lines))
    assert _entries(tenant, SOURCE_INVOICE, invoice.id).count() == 1


def test_correcting_an_invoice_reverses_and_reposts_it(tenant, invoice, customer):
    lines = [{"description": "Bigger job", "quantity": 2, "rate": 10000}]
    invoice = InvoiceService().update(invoice=invoice, **_correction(customer, lines))
    assert _entries(tenant, SOURCE_INVOICE, invoice.id).count() == 3
    assert _balance(tenant, chart.TRADE_RECEIVABLES) == invoice.total
    assert _balance(tenant, chart.AMC_INCOME) == Decimal("20000.00")


def test_a_failed_posting_rolls_back_the_invoice(tenant, customer, line_items):
    seed_chart_of_accounts(tenant)
    Account.objects.filter(tenant=tenant, code=chart.AMC_INCOME).update(is_active=False)
    with pytest.raises(Exception):  # noqa: B017 - the ledger's validation error
        InvoiceService().generate(
            tenant=tenant,
            invoice_type=InvoiceType.AMC,
            invoice_date=JULY,
            customer=customer,
            lines=line_items(),
        )
    from finance.backend.models.invoice import Invoice

    assert not Invoice.objects.filter(tenant=tenant).exists()
    assert not JournalEntry.objects.filter(tenant=tenant).exists()


def test_cancelling_in_a_locked_month_is_still_refused(tenant, invoice):
    PeriodService().lock(tenant=tenant, year=JULY.year, month=JULY.month)
    with pytest.raises(ConflictError):
        InvoiceService().cancel(invoice=invoice, reason="Too late")
    assert _entries(tenant, SOURCE_INVOICE, invoice.id).count() == 1


# --------------------------------------------------------------------------- #
# Purchase bills, through the event contract
# --------------------------------------------------------------------------- #
@pytest.fixture
def bill(tenant):
    return SimpleNamespace(tenant=tenant, id=uuid.uuid4())


def _posting(**overrides):
    return {
        "date": JULY,
        "reference": "INV-77",
        "vendor": "Pipes & Co",
        "total": Decimal("1180.00"),
        "tax": Decimal("180.00"),
        "cgst": Decimal("90.00"),
        "sgst": Decimal("90.00"),
        "igst": Decimal("0.00"),
        "itc_eligible": True,
        "currency": "INR",
        **overrides,
    }


def _publish(event, bill, **payload):
    with transaction.atomic():
        publish(event, instance=bill, **payload)


def test_confirming_a_bill_posts_it_once(tenant, bill):
    _publish(PURCHASE_BILL_CONFIRMED, bill, posting=_posting())
    _publish(PURCHASE_BILL_CONFIRMED, bill, posting=_posting())
    entry = active_entry(tenant=tenant, source_type=SOURCE_PURCHASE_BILL, source_id=bill.id)
    assert _entries(tenant, SOURCE_PURCHASE_BILL, bill.id).count() == 1
    assert _lines(entry) == {
        (chart.PURCHASES, Decimal("1000.00"), Decimal("0.00")),
        (chart.INPUT_CGST, Decimal("90.00"), Decimal("0.00")),
        (chart.INPUT_SGST, Decimal("90.00"), Decimal("0.00")),
        (chart.TRADE_PAYABLES, Decimal("0.00"), Decimal("1180.00")),
    }
    assert "INV-77" in entry.narration


def test_correcting_an_unconfirmed_bill_posts_nothing(tenant, bill):
    _publish(PURCHASE_BILL_PROCESSED, bill, posting=_posting())
    assert not _entries(tenant, SOURCE_PURCHASE_BILL, bill.id).exists()


def test_correcting_a_confirmed_bill_reposts_it(tenant, bill):
    _publish(PURCHASE_BILL_CONFIRMED, bill, posting=_posting())
    _publish(PURCHASE_BILL_PROCESSED, bill, posting=_posting(itc_eligible=False))
    assert _entries(tenant, SOURCE_PURCHASE_BILL, bill.id).count() == 3
    assert _balance(tenant, chart.INPUT_CGST) == 0
    assert _balance(tenant, chart.PURCHASES) == Decimal("1180.00")
    assert _balance(tenant, chart.TRADE_PAYABLES) == Decimal("1180.00")


@pytest.mark.parametrize("event", [PURCHASE_BILL_REJECTED, PURCHASE_BILL_DELETED])
def test_rejecting_or_deleting_a_bill_reverses_it(tenant, bill, event):
    _publish(PURCHASE_BILL_CONFIRMED, bill, posting=_posting())
    _publish(event, bill)
    assert active_entry(tenant=tenant, source_type=SOURCE_PURCHASE_BILL, source_id=bill.id) is None
    assert _balance(tenant, chart.TRADE_PAYABLES) == 0


def test_a_bill_in_a_locked_month_is_booked_today(tenant, bill):
    PeriodService().lock(tenant=tenant, year=JULY.year, month=JULY.month)
    _publish(PURCHASE_BILL_CONFIRMED, bill, posting=_posting())
    entry = active_entry(tenant=tenant, source_type=SOURCE_PURCHASE_BILL, source_id=bill.id)
    assert entry.entry_date == timezone.localdate()
    assert "26-07-2026" in entry.narration


# --------------------------------------------------------------------------- #
# Backfill
# --------------------------------------------------------------------------- #
def test_backfill_posts_unposted_invoices_once(tenant, customer, line_items, monkeypatch):
    from django.core.management import call_command
    from shared import events

    with monkeypatch.context() as patched:
        patched.setattr(events, "_critical_subscribers", {})
        issued = InvoiceService().generate(
            tenant=tenant,
            invoice_type=InvoiceType.SALES,
            invoice_date=JULY,
            customer=customer,
            lines=line_items(),
        )
    assert not _entries(tenant, SOURCE_INVOICE, issued.id).exists()

    call_command("ledger_backfill_invoices", "--dry-run")
    assert not _entries(tenant, SOURCE_INVOICE, issued.id).exists()

    call_command("ledger_backfill_invoices")
    call_command("ledger_backfill_invoices")
    assert _entries(tenant, SOURCE_INVOICE, issued.id).count() == 1
    assert _balance(tenant, chart.TRADE_RECEIVABLES) == issued.total
