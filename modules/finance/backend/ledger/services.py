"""`LedgerService`: the only way journal entries are created.

`post()` checks, before anything is written:

* at least two lines, each with a positive debit or a positive credit;
* total debits equal total credits, to the paisa;
* every account belongs to the entry's company and is active;
* the period of the entry date is open (`periods`).

It then reserves the next `JV/<n>/<financial year>` number from the platform
`sequences` capability and writes the entry and its lines in one transaction.
Call it inside the caller's transaction (an event's critical subscriber, for
example) and the entry commits or rolls back with the caller's write.

`reverse()` corrects a posted entry with a mirror-image entry; nothing posted
is ever edited.
"""

from __future__ import annotations

import datetime
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum
from finance.backend.ledger.chart import DEFAULT_CHART
from finance.backend.ledger.models import ZERO, Account, JournalEntry, JournalLine
from periods.services import PeriodService
from sequences.services import SequenceService, financial_year_for
from shared.exceptions import ConflictError, ValidationError
from shared.services import BaseService

PAISA = Decimal("0.01")


@dataclass(frozen=True)
class LineSpec:
    """One line to post. `account` is an `Account` or its code."""

    account: Account | str
    debit: Decimal | int | str = ZERO
    credit: Decimal | int | str = ZERO
    memo: str = ""


def sequence_key(financial_year: str) -> str:
    return f"finance.journal/{financial_year}"


def _money(value, *, field: str, line_no: int) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValidationError(
            detail={"lines": [f"Line {line_no}: {field} '{value}' is not an amount."]}
        ) from None
    if not amount.is_finite():
        raise ValidationError(detail={"lines": [f"Line {line_no}: {field} is not an amount."]})
    if amount != amount.quantize(PAISA, rounding=ROUND_HALF_UP):
        raise ValidationError(
            detail={"lines": [f"Line {line_no}: {field} {amount} has more than two decimals."]}
        )
    return amount.quantize(PAISA)


def seed_chart_of_accounts(tenant) -> int:
    """Creates any default account the company does not have yet. Returns how
    many were created. Never renames or removes an existing account."""
    existing = set(Account.all_objects.filter(tenant=tenant).values_list("code", flat=True))
    missing = [
        Account(
            tenant=tenant,
            code=item.code,
            name=item.name,
            account_type=item.account_type,
            is_system=True,
        )
        for item in DEFAULT_CHART
        if item.code not in existing
    ]
    Account.objects.bulk_create(missing)
    return len(missing)


class LedgerService(BaseService):
    def post(
        self,
        *,
        tenant,
        entry_date: datetime.date,
        narration: str,
        lines: Sequence[LineSpec],
        source_type: str = "",
        source_id: str = "",
        actor=None,
        reverses: JournalEntry | None = None,
    ) -> JournalEntry:
        if tenant is None:
            raise ValidationError(detail={"tenant": ["A journal entry needs a company."]})
        narration = (narration or "").strip()
        if not narration:
            raise ValidationError(detail={"narration": ["A narration is required."]})

        resolved = self._resolve_lines(tenant=tenant, lines=lines)
        total_debit = sum((debit for _, debit, _, _ in resolved), ZERO)
        total_credit = sum((credit for _, _, credit, _ in resolved), ZERO)
        if total_debit != total_credit:
            raise ValidationError(
                detail={
                    "lines": [f"Debits ({total_debit}) and credits ({total_credit}) must be equal."]
                }
            )

        PeriodService().assert_open(tenant=tenant, year=entry_date.year, month=entry_date.month)

        financial_year = financial_year_for(entry_date)
        with transaction.atomic():
            sequence_number = SequenceService().reserve(
                tenant=tenant,
                key=sequence_key(financial_year),
                floor=self._highest_saved(tenant, financial_year),
            )
            entry = JournalEntry.objects.create(
                tenant=tenant,
                number=f"JV/{sequence_number}/{financial_year}",
                financial_year=financial_year,
                sequence_number=sequence_number,
                entry_date=entry_date,
                narration=narration,
                source_type=source_type,
                source_id=str(source_id or ""),
                reverses=reverses,
                total=total_debit,
                posted_by=actor,
            )
            JournalLine.objects.bulk_create(
                JournalLine(
                    tenant=tenant,
                    entry=entry,
                    account=account,
                    line_no=index,
                    debit=debit,
                    credit=credit,
                    memo=memo,
                )
                for index, (account, debit, credit, memo) in enumerate(resolved, start=1)
            )
        return entry

    def reverse(
        self,
        *,
        entry: JournalEntry,
        reason: str,
        entry_date: datetime.date | None = None,
        actor=None,
    ) -> JournalEntry:
        """Posts the mirror image of `entry`: every debit becomes a credit and
        the other way round. Dated `entry_date` (default: the original date),
        which must fall in an open period."""
        reason = (reason or "").strip()
        if not reason:
            raise ValidationError(detail={"reason": ["A reason for the reversal is required."]})
        if entry.reverses_id is not None:
            raise ConflictError(
                f"{entry.number} is itself a reversal. Post a new entry instead of reversing it."
            )
        if JournalEntry.all_objects.filter(reverses=entry).exists():
            raise ConflictError(f"{entry.number} has already been reversed.")

        lines = [
            LineSpec(account=line.account, debit=line.credit, credit=line.debit, memo=line.memo)
            for line in entry.lines.select_related("account")
        ]
        return self.post(
            tenant=entry.tenant,
            entry_date=entry_date or entry.entry_date,
            narration=f"Reversal of {entry.number}: {reason}",
            lines=lines,
            source_type=entry.source_type,
            source_id=entry.source_id,
            actor=actor,
            reverses=entry,
        )

    def balance(self, *, account: Account, as_of: datetime.date | None = None) -> Decimal:
        """The account's balance on its normal side: debit minus credit for
        assets and expenses, credit minus debit for the rest."""
        lines = JournalLine.all_objects.filter(account=account)
        if as_of is not None:
            lines = lines.filter(entry__entry_date__lte=as_of)
        totals = lines.aggregate(debit=Sum("debit"), credit=Sum("credit"))
        debit = totals["debit"] or ZERO
        credit = totals["credit"] or ZERO
        return debit - credit if account.is_debit_normal else credit - debit

    # ------------------------------------------------------------------ #
    @staticmethod
    def _highest_saved(tenant, financial_year: str) -> int:
        highest = (
            JournalEntry.all_objects.filter(tenant=tenant, financial_year=financial_year)
            .order_by("-sequence_number")
            .values_list("sequence_number", flat=True)
            .first()
        )
        return highest or 0

    @staticmethod
    def _resolve_lines(
        *, tenant, lines: Iterable[LineSpec]
    ) -> list[tuple[Account, Decimal, Decimal, str]]:
        lines = list(lines)
        if len(lines) < 2:
            raise ValidationError(detail={"lines": ["A journal entry needs at least two lines."]})

        codes = {line.account for line in lines if isinstance(line.account, str)}
        by_code = {
            account.code: account
            for account in Account.objects.filter(tenant=tenant, code__in=codes)
        }

        resolved = []
        for line_no, line in enumerate(lines, start=1):
            if isinstance(line.account, Account):
                account = line.account
            else:
                account = by_code.get(line.account)
                if account is None:
                    raise ValidationError(
                        detail={"lines": [f"Line {line_no}: no account with code {line.account}."]}
                    )
            if account.tenant_id != tenant.id:
                raise ValidationError(
                    detail={"lines": [f"Line {line_no}: {account} belongs to another company."]}
                )
            if not account.is_active or account.is_deleted:
                raise ValidationError(
                    detail={"lines": [f"Line {line_no}: {account} is not active."]}
                )
            debit = _money(line.debit, field="debit", line_no=line_no)
            credit = _money(line.credit, field="credit", line_no=line_no)
            if debit < 0 or credit < 0:
                raise ValidationError(
                    detail={"lines": [f"Line {line_no}: amounts cannot be negative."]}
                )
            if (debit > 0) == (credit > 0):
                raise ValidationError(
                    detail={
                        "lines": [f"Line {line_no}: enter either a debit or a credit, not both."]
                    }
                )
            resolved.append((account, debit, credit, (line.memo or "").strip()[:255]))
        return resolved
