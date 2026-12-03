"""Property tests for the ledger: whatever balanced entries are posted, the
books stay balanced; no unbalanced entry is ever saved; a reversal undoes its
entry exactly."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from django.db import transaction
from finance.backend.ledger import chart
from finance.backend.ledger.models import Account, JournalEntry, JournalLine
from finance.backend.ledger.services import LedgerService, LineSpec, seed_chart_of_accounts
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from shared.exceptions import ValidationError

pytestmark = pytest.mark.django_db

JULY = date(2026, 7, 20)
CODES = [account.code for account in chart.DEFAULT_CHART]
PAISA = Decimal("0.01")

# Each example runs in a savepoint that is rolled back, so examples don't see
# each other's entries. The tenant fixture is shared across examples on purpose.
PROPERTY = settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
)


@pytest.fixture
def ledger(tenant):
    seed_chart_of_accounts(tenant)
    return LedgerService()


class _Rollback(Exception):
    pass


def _in_savepoint(check):
    try:
        with transaction.atomic():
            check()
            raise _Rollback
    except _Rollback:
        pass


def _split(total: int, cuts: list[int]) -> list[int]:
    """Splits `total` paise into positive parts at the given cut points."""
    points = sorted({c for c in cuts if 0 < c < total})
    bounds = [0, *points, total]
    return [b - a for a, b in zip(bounds, bounds[1:], strict=False)]


@st.composite
def balanced_lines(draw) -> list[LineSpec]:
    amount = st.integers(min_value=1, max_value=10**11)  # up to ₹1,000 crore
    debits = draw(st.lists(amount, min_size=1, max_size=5))
    total = sum(debits)
    cuts = draw(st.lists(st.integers(min_value=1, max_value=max(1, total - 1)), max_size=4))
    credits = _split(total, cuts)
    account = st.sampled_from(CODES)
    lines = [LineSpec(draw(account), debit=Decimal(p) * PAISA) for p in debits]
    lines += [LineSpec(draw(account), credit=Decimal(p) * PAISA) for p in credits]
    return draw(st.permutations(lines))


def _trial_balance(tenant) -> tuple[Decimal, Decimal]:
    debit = credit = Decimal("0")
    for line in JournalLine.all_objects.filter(entry__tenant=tenant):
        debit += line.debit
        credit += line.credit
    return debit, credit


@PROPERTY
@given(entries=st.lists(balanced_lines(), min_size=1, max_size=4))
def test_the_books_always_balance(ledger, tenant, entries):
    def check():
        for lines in entries:
            ledger.post(tenant=tenant, entry_date=JULY, narration="Property", lines=lines)
        debit, credit = _trial_balance(tenant)
        assert debit == credit
        # Balances on each account's normal side net to zero across the chart.
        signed = sum(
            ledger.balance(account=a) * (1 if a.is_debit_normal else -1)
            for a in Account.objects.filter(tenant=tenant)
        )
        assert signed == 0

    _in_savepoint(check)


@PROPERTY
@given(lines=balanced_lines(), skew=st.integers(min_value=1, max_value=10**6))
def test_an_unbalanced_entry_is_never_saved(ledger, tenant, lines, skew):
    first = lines[0]
    tilted = [
        LineSpec(
            first.account,
            debit=Decimal(first.debit) + Decimal(skew) * PAISA if Decimal(first.debit) else 0,
            credit=Decimal(first.credit) + Decimal(skew) * PAISA if Decimal(first.credit) else 0,
        ),
        *lines[1:],
    ]

    def check():
        before = JournalEntry.all_objects.filter(tenant=tenant).count()
        with pytest.raises(ValidationError):
            ledger.post(tenant=tenant, entry_date=JULY, narration="Property", lines=tilted)
        assert JournalEntry.all_objects.filter(tenant=tenant).count() == before

    _in_savepoint(check)


@PROPERTY
@given(lines=balanced_lines())
def test_a_reversal_returns_every_account_to_zero(ledger, tenant, lines):
    def check():
        entry = ledger.post(tenant=tenant, entry_date=JULY, narration="Property", lines=lines)
        ledger.reverse(entry=entry, reason="Property check")
        for account in Account.objects.filter(tenant=tenant):
            assert ledger.balance(account=account) == 0

    _in_savepoint(check)


@PROPERTY
@given(
    value=st.decimals(
        allow_nan=False,
        allow_infinity=False,
        places=3,
        min_value=0,
        max_value=Decimal("999999999999.999"),
    )
)
def test_amounts_with_fractions_of_a_paisa_are_refused(ledger, tenant, value):
    if value == value.quantize(PAISA):
        return  # a whole number of paise is a valid amount

    def check():
        with pytest.raises(ValidationError):
            ledger.post(
                tenant=tenant,
                entry_date=JULY,
                narration="Property",
                lines=[LineSpec(chart.CASH, debit=value), LineSpec(chart.BANK, credit=value)],
            )

    _in_savepoint(check)
