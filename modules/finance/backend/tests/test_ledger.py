"""The double-entry ledger: balanced, immutable, period-checked."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from finance.backend.ledger import chart
from finance.backend.ledger.models import (
    Account,
    ImmutableLedgerError,
    JournalEntry,
    JournalLine,
)
from finance.backend.ledger.services import LedgerService, LineSpec, seed_chart_of_accounts
from periods.services import PeriodService
from shared.exceptions import ConflictError, ValidationError
from tenancy.models import Tenant
from tenancy.services import TenancyService

pytestmark = pytest.mark.django_db

JULY = date(2026, 7, 20)


@pytest.fixture
def ledger(tenant):
    seed_chart_of_accounts(tenant)
    return LedgerService()


def _sale(ledger, tenant, amount="1180.00", **kwargs):
    """Invoice for 1000 + 18% GST, intra-state."""
    return ledger.post(
        tenant=tenant,
        entry_date=kwargs.pop("entry_date", JULY),
        narration="Invoice G/M/1/2026-27",
        lines=[
            LineSpec(chart.TRADE_RECEIVABLES, debit=amount),
            LineSpec(chart.SALES_INCOME, credit="1000.00"),
            LineSpec(chart.OUTPUT_CGST, credit="90.00"),
            LineSpec(chart.OUTPUT_SGST, credit="90.00"),
        ],
        **kwargs,
    )


def _account(tenant, code):
    return Account.objects.get(tenant=tenant, code=code)


# --------------------------------------------------------------------------- #
# Chart of accounts
# --------------------------------------------------------------------------- #
def test_seeding_creates_the_default_chart_once(tenant):
    assert seed_chart_of_accounts(tenant) == len(chart.DEFAULT_CHART)
    assert seed_chart_of_accounts(tenant) == 0
    assert Account.objects.filter(tenant=tenant, is_system=True).count() == len(chart.DEFAULT_CHART)


def test_seeding_keeps_a_renamed_account(tenant):
    seed_chart_of_accounts(tenant)
    Account.objects.filter(tenant=tenant, code=chart.BANK).update(name="HDFC current account")
    seed_chart_of_accounts(tenant)
    assert _account(tenant, chart.BANK).name == "HDFC current account"


def test_chart_codes_are_unique():
    codes = [item.code for item in chart.DEFAULT_CHART]
    assert len(codes) == len(set(codes))


def test_a_new_company_gets_the_chart(db):
    tenant = TenancyService().get_or_bootstrap_default_tenant(company_name="Fresh Co")
    assert Account.objects.filter(tenant=tenant).count() == len(chart.DEFAULT_CHART)


# --------------------------------------------------------------------------- #
# Posting
# --------------------------------------------------------------------------- #
def test_a_balanced_entry_posts_with_a_number(ledger, tenant):
    entry = _sale(ledger, tenant, source_type="finance.invoice", source_id="abc")

    assert entry.number == "JV/1/2026-27"
    assert entry.total == Decimal("1180.00")
    assert entry.lines.count() == 4
    assert [line.line_no for line in entry.lines.all()] == [1, 2, 3, 4]
    assert (entry.source_type, entry.source_id) == ("finance.invoice", "abc")


def test_numbers_are_consecutive_per_financial_year(ledger, tenant):
    first = _sale(ledger, tenant)
    second = _sale(ledger, tenant)
    previous_year = _sale(ledger, tenant, entry_date=date(2026, 3, 31))
    assert [first.number, second.number, previous_year.number] == [
        "JV/1/2026-27",
        "JV/2/2026-27",
        "JV/1/2025-26",
    ]


def test_debits_must_equal_credits(ledger, tenant):
    with pytest.raises(ValidationError, match="must be equal"):
        _sale(ledger, tenant, amount="1179.99")
    assert not JournalEntry.objects.exists()


@pytest.mark.parametrize(
    ("debit", "credit", "message"),
    [
        ("100", "100", "not both"),
        ("0", "0", "not both"),
        ("-100", "0", "negative"),
        ("10.005", "0", "two decimals"),
        ("ten", "0", "not an amount"),
    ],
)
def test_each_line_is_one_positive_amount(ledger, tenant, debit, credit, message):
    with pytest.raises(ValidationError, match=message):
        ledger.post(
            tenant=tenant,
            entry_date=JULY,
            narration="Bad line",
            lines=[
                LineSpec(chart.CASH, debit=debit, credit=credit),
                LineSpec(chart.BANK, credit="100"),
            ],
        )


def test_an_entry_needs_two_lines_and_a_narration(ledger, tenant):
    with pytest.raises(ValidationError, match="two lines"):
        ledger.post(
            tenant=tenant,
            entry_date=JULY,
            narration="One line",
            lines=[LineSpec(chart.CASH, debit="1")],
        )
    with pytest.raises(ValidationError, match="narration"):
        ledger.post(
            tenant=tenant,
            entry_date=JULY,
            narration="  ",
            lines=[LineSpec(chart.CASH, debit="1"), LineSpec(chart.BANK, credit="1")],
        )


def test_unknown_inactive_and_foreign_accounts_are_refused(ledger, tenant, db):
    def post(account):
        return ledger.post(
            tenant=tenant,
            entry_date=JULY,
            narration="Transfer",
            lines=[LineSpec(account, debit="5"), LineSpec(chart.BANK, credit="5")],
        )

    with pytest.raises(ValidationError, match="no account"):
        post("9999")

    Account.objects.filter(tenant=tenant, code=chart.CASH).update(is_active=False)
    with pytest.raises(ValidationError, match="not active"):
        post(chart.CASH)

    other = Tenant.objects.create(name="Other", slug="other")
    seed_chart_of_accounts(other)
    with pytest.raises(ValidationError, match="another company"):
        post(_account(other, chart.CASH))


def test_a_locked_period_refuses_postings(ledger, tenant):
    PeriodService().lock(tenant=tenant, year=2026, month=7)
    with pytest.raises(ConflictError, match="locked"):
        _sale(ledger, tenant)
    # The refused posting did not burn a number.
    assert _sale(ledger, tenant, entry_date=date(2026, 8, 1)).number == "JV/1/2026-27"


def test_an_entry_rolls_back_with_its_caller(ledger, tenant):
    with pytest.raises(RuntimeError), transaction.atomic():
        _sale(ledger, tenant)
        raise RuntimeError("invoice failed to save")
    assert not JournalEntry.all_objects.exists()
    assert _sale(ledger, tenant).number == "JV/1/2026-27"


# --------------------------------------------------------------------------- #
# Immutability and reversal
# --------------------------------------------------------------------------- #
def test_posted_rows_cannot_be_edited_or_deleted(ledger, tenant):
    entry = _sale(ledger, tenant)
    line = entry.lines.first()

    entry.narration = "Edited"
    with pytest.raises(ImmutableLedgerError):
        entry.save()
    with pytest.raises(ImmutableLedgerError):
        entry.delete()
    with pytest.raises(ImmutableLedgerError):
        line.save()
    with pytest.raises(ImmutableLedgerError):
        JournalLine.objects.filter(entry=entry).update(debit=1)
    with pytest.raises(ImmutableLedgerError):
        JournalEntry.objects.filter(pk=entry.pk).delete()


def test_the_database_refuses_a_two_sided_line(ledger, tenant):
    entry = _sale(ledger, tenant)
    with pytest.raises(IntegrityError), transaction.atomic():
        JournalLine.objects.create(
            tenant=tenant,
            entry=entry,
            account=_account(tenant, chart.CASH),
            line_no=9,
            debit=Decimal("1"),
            credit=Decimal("1"),
        )


def test_a_reversal_mirrors_the_entry_and_zeroes_balances(ledger, tenant):
    entry = _sale(ledger, tenant)
    reversal = ledger.reverse(entry=entry, reason="Raised twice")

    assert reversal.reverses == entry
    assert reversal.number == "JV/2/2026-27"
    assert reversal.narration == "Reversal of JV/1/2026-27: Raised twice"
    assert [(line.account.code, line.debit, line.credit) for line in reversal.lines.all()] == [
        (line.account.code, line.credit, line.debit) for line in entry.lines.all()
    ]
    for code in (chart.TRADE_RECEIVABLES, chart.SALES_INCOME, chart.OUTPUT_CGST):
        assert ledger.balance(account=_account(tenant, code)) == 0


def test_an_entry_is_reversed_once_and_a_reversal_never(ledger, tenant):
    entry = _sale(ledger, tenant)
    reversal = ledger.reverse(entry=entry, reason="Wrong customer")
    with pytest.raises(ConflictError, match="already been reversed"):
        ledger.reverse(entry=entry, reason="Again")
    with pytest.raises(ConflictError, match="itself a reversal"):
        ledger.reverse(entry=reversal, reason="Undo")


def test_a_reversal_needs_a_reason_and_an_open_period(ledger, tenant):
    entry = _sale(ledger, tenant)
    with pytest.raises(ValidationError):
        ledger.reverse(entry=entry, reason=" ")
    PeriodService().lock(tenant=tenant, year=2026, month=7)
    with pytest.raises(ConflictError, match="locked"):
        ledger.reverse(entry=entry, reason="Late correction")
    # A locked month is corrected by a reversal dated in an open one.
    reversal = ledger.reverse(entry=entry, reason="Late correction", entry_date=date(2026, 8, 3))
    assert reversal.entry_date == date(2026, 8, 3)


# --------------------------------------------------------------------------- #
# Balances
# --------------------------------------------------------------------------- #
def test_balances_are_on_the_normal_side(ledger, tenant):
    _sale(ledger, tenant)
    ledger.post(
        tenant=tenant,
        entry_date=date(2026, 7, 25),
        narration="Receipt against G/M/1, GST TDS deducted",
        lines=[
            LineSpec(chart.BANK, debit="1160.00"),
            LineSpec(chart.GST_TDS_RECEIVABLE, debit="20.00"),
            LineSpec(chart.TRADE_RECEIVABLES, credit="1180.00"),
        ],
    )

    assert ledger.balance(account=_account(tenant, chart.SALES_INCOME)) == Decimal("1000.00")
    assert ledger.balance(account=_account(tenant, chart.BANK)) == Decimal("1160.00")
    assert ledger.balance(account=_account(tenant, chart.TRADE_RECEIVABLES)) == 0
    assert ledger.balance(account=_account(tenant, chart.TRADE_RECEIVABLES), as_of=JULY) == Decimal(
        "1180.00"
    )
