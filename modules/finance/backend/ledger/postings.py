"""Automatic postings: the journal entries business documents raise.

Each source document (an invoice, a purchase bill) has at most one *active*
entry: posted, not a reversal, and not reversed. Every change follows the
same rule, because nothing posted is ever edited:

* issued or confirmed: post the entry, unless one is already active;
* corrected: reverse the active entry and post a fresh one, only if the
  lines or the date changed;
* cancelled, rejected or deleted: reverse the active entry.

The builders return `LineSpec` lists and never touch the database, so the
posting rules can be read and tested on their own.

Posting date. An entry is dated on its document's date. When that month is
locked (figures already submitted), the entry is dated today instead and the
narration says so: a late document is booked in the open period, never
written into a closed one.
"""

from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from django.utils import timezone
from finance.backend.ledger import chart
from finance.backend.ledger.models import ZERO, JournalEntry
from finance.backend.ledger.services import LedgerService, LineSpec, seed_chart_of_accounts
from periods.services import PeriodService

SOURCE_INVOICE = "finance.invoice"
SOURCE_PURCHASE_BILL = "purchase.bill"

INCOME_ACCOUNT_BY_INVOICE_TYPE = {
    "amc": chart.AMC_INCOME,
    "sales": chart.SALES_INCOME,
}


def _dec(value: Any) -> Decimal:
    if value in (None, ""):
        return ZERO
    return Decimal(str(value)).quantize(Decimal("0.01"))


# --------------------------------------------------------------------------- #
# Builders
# --------------------------------------------------------------------------- #
def invoice_lines(invoice) -> list[LineSpec]:
    """Dr Trade receivables (total); Cr income (taxable value); Cr output GST.
    The round-off goes to the Round off account on whichever side balances."""
    income = INCOME_ACCOUNT_BY_INVOICE_TYPE[invoice.invoice_type]
    lines = [
        LineSpec(chart.TRADE_RECEIVABLES, debit=_dec(invoice.total)),
        LineSpec(income, credit=_dec(invoice.subtotal)),
    ]
    for code, amount in (
        (chart.OUTPUT_CGST, invoice.cgst_amount),
        (chart.OUTPUT_SGST, invoice.sgst_amount),
        (chart.OUTPUT_IGST, invoice.igst_amount),
    ):
        if _dec(amount) > 0:
            lines.append(LineSpec(code, credit=_dec(amount)))
    round_off = _dec(invoice.round_off)
    if round_off > 0:
        lines.append(LineSpec(chart.ROUND_OFF, credit=round_off))
    elif round_off < 0:
        lines.append(LineSpec(chart.ROUND_OFF, debit=-round_off))
    return [line for line in lines if _dec(line.debit) > 0 or _dec(line.credit) > 0]


def purchase_bill_lines(posting: Mapping[str, Any]) -> list[LineSpec]:
    """Dr Purchases (cost); Dr Input GST (claimable credit); Cr Trade payables.

    `posting` is the payload purchase publishes with its bill events (see
    `purchase.backend.events.registry`). The tax is claimed as input credit
    only when the bill is ITC-eligible and states its CGST/SGST/IGST split;
    otherwise, and for any rounding left over from the split, it is part of
    the cost of the purchase.
    """
    total = _dec(posting.get("total"))
    split = {
        chart.INPUT_CGST: _dec(posting.get("cgst")),
        chart.INPUT_SGST: _dec(posting.get("sgst")),
        chart.INPUT_IGST: _dec(posting.get("igst")),
    }
    split_sum = sum(split.values(), ZERO)

    claimed = ZERO
    credit_lines: list[LineSpec] = []
    if posting.get("itc_eligible", True) and 0 < split_sum <= total:
        credit_lines = [
            LineSpec(code, debit=amount) for code, amount in split.items() if amount > 0
        ]
        claimed = split_sum
    lines = [
        LineSpec(chart.PURCHASES, debit=total - claimed),
        *credit_lines,
        LineSpec(chart.TRADE_PAYABLES, credit=total),
    ]
    return [line for line in lines if _dec(line.debit) > 0 or _dec(line.credit) > 0]


# --------------------------------------------------------------------------- #
# Posting
# --------------------------------------------------------------------------- #
def active_entry(*, tenant, source_type: str, source_id) -> JournalEntry | None:
    return (
        JournalEntry.all_objects.filter(
            tenant=tenant,
            source_type=source_type,
            source_id=str(source_id),
            reverses__isnull=True,
            reversed_by__isnull=True,
        )
        .order_by("-created_at")
        .first()
    )


def posting_date(*, tenant, preferred: datetime.date) -> tuple[datetime.date, bool]:
    """The document's own date when its month is open, otherwise today.
    Returns the date and whether it was moved."""
    if not PeriodService().is_locked(tenant=tenant, year=preferred.year, month=preferred.month):
        return preferred, False
    return timezone.localdate(), True


def _signature(lines: Sequence[LineSpec]) -> list[tuple[str, Decimal, Decimal]]:
    return sorted(
        (
            line.account if isinstance(line.account, str) else line.account.code,
            _dec(line.debit),
            _dec(line.credit),
        )
        for line in lines
    )


def _entry_signature(entry: JournalEntry) -> list[tuple[str, Decimal, Decimal]]:
    return sorted(
        (line.account.code, line.debit, line.credit)
        for line in entry.lines.select_related("account")
    )


def post_document(
    *,
    tenant,
    source_type: str,
    source_id,
    document_date: datetime.date,
    narration: str,
    lines: Sequence[LineSpec],
    actor=None,
) -> JournalEntry | None:
    """Posts the document's entry unless an active one exists. A document
    with nothing to post (a zero total) posts nothing."""
    if len(lines) < 2:
        return None
    existing = active_entry(tenant=tenant, source_type=source_type, source_id=source_id)
    if existing is not None:
        return existing
    seed_chart_of_accounts(tenant)
    entry_date, moved = posting_date(tenant=tenant, preferred=document_date)
    if moved:
        narration = f"{narration} (dated {document_date:%d-%m-%Y}; that month is locked)"
    return LedgerService().post(
        tenant=tenant,
        entry_date=entry_date,
        narration=narration,
        lines=lines,
        source_type=source_type,
        source_id=str(source_id),
        actor=_user(actor),
    )


def repost_document(
    *,
    tenant,
    source_type: str,
    source_id,
    document_date: datetime.date,
    narration: str,
    lines: Sequence[LineSpec],
    reason: str,
    actor=None,
) -> JournalEntry | None:
    """After a correction: reverses the active entry and posts the new figures,
    only when the lines or the date changed. With no active entry it does
    nothing: the document was never posted (an unconfirmed bill, say)."""
    existing = active_entry(tenant=tenant, source_type=source_type, source_id=source_id)
    if existing is None:
        return None
    unchanged = existing.entry_date == document_date or PeriodService().is_locked(
        tenant=tenant, year=document_date.year, month=document_date.month
    )
    if unchanged and _entry_signature(existing) == _signature(lines):
        return existing
    reverse_document(
        tenant=tenant, source_type=source_type, source_id=source_id, reason=reason, actor=actor
    )
    return post_document(
        tenant=tenant,
        source_type=source_type,
        source_id=source_id,
        document_date=document_date,
        narration=narration,
        lines=lines,
        actor=actor,
    )


def reverse_document(
    *, tenant, source_type: str, source_id, reason: str, actor=None
) -> JournalEntry | None:
    """Reverses the document's active entry, if it has one."""
    existing = active_entry(tenant=tenant, source_type=source_type, source_id=source_id)
    if existing is None:
        return None
    entry_date, _ = posting_date(tenant=tenant, preferred=existing.entry_date)
    return LedgerService().reverse(
        entry=existing, reason=reason, entry_date=entry_date, actor=_user(actor)
    )


def _user(actor):
    """Only a saved user can be recorded as the poster."""
    return actor if getattr(actor, "pk", None) else None
