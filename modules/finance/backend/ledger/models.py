"""Ledger models: `Account`, `JournalEntry`, `JournalLine`.

Rules the models enforce on their own:

* a journal line is one-sided: a positive debit or a positive credit, never
  both and never neither (database check constraint);
* a posted entry and its lines are immutable: `save()` on an existing row,
  `delete()` and queryset `update()`/`delete()` raise. Corrections are
  reversal entries (`LedgerService.reverse`);
* an entry is reversed at most once (`reverses` is one-to-one).

Debits equal credits and the period is open are checked by `LedgerService`,
the only code that creates entries.
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models
from shared.models import TenantOwnedModel

ZERO = Decimal("0.00")


class ImmutableLedgerError(RuntimeError):
    """Raised on any attempt to edit or delete a posted ledger row."""


class AccountType(models.TextChoices):
    ASSET = "asset", "Asset"
    LIABILITY = "liability", "Liability"
    EQUITY = "equity", "Equity"
    INCOME = "income", "Income"
    EXPENSE = "expense", "Expense"


# Accounts whose balance normally sits on the debit side.
DEBIT_NORMAL = frozenset({AccountType.ASSET, AccountType.EXPENSE})


class Account(TenantOwnedModel):
    """One account in a company's chart of accounts."""

    code = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    account_type = models.CharField(max_length=10, choices=AccountType.choices)
    description = models.TextField(blank=True, default="")
    # Seeded by the platform and referenced by automatic postings: it can be
    # renamed but not deactivated.
    is_system = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta(TenantOwnedModel.Meta):
        db_table = "finance_ledger_account"
        ordering = ("code",)
        constraints = [
            models.UniqueConstraint(fields=["tenant", "code"], name="uniq_ledger_account_code")
        ]

    def __str__(self) -> str:
        return f"{self.code} {self.name}"

    @property
    def is_debit_normal(self) -> bool:
        return self.account_type in DEBIT_NORMAL


class LedgerQuerySet(models.QuerySet):
    """Refuses bulk edits and deletes. `hard_delete()` stays for demo resets."""

    def update(self, **kwargs):  # type: ignore[override]
        raise ImmutableLedgerError("Posted ledger rows cannot be edited. Post a reversal.")

    def delete(self):  # type: ignore[override]
        raise ImmutableLedgerError("Posted ledger rows cannot be deleted. Post a reversal.")

    def hard_delete(self):
        return models.QuerySet.delete(self)


class LedgerManager(models.Manager.from_queryset(LedgerQuerySet)):
    pass


class ImmutableRow(TenantOwnedModel):
    """Insert-only base for journal rows."""

    objects = LedgerManager()
    all_objects = LedgerManager()

    class Meta(TenantOwnedModel.Meta):
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableLedgerError("Posted ledger rows cannot be edited. Post a reversal.")
        super().save(*args, **kwargs)

    def delete(self, using=None, keep_parents=False):  # type: ignore[override]
        raise ImmutableLedgerError("Posted ledger rows cannot be deleted. Post a reversal.")

    def hard_delete(self, using=None, keep_parents=False):
        raise ImmutableLedgerError("Posted ledger rows cannot be deleted. Post a reversal.")


class JournalEntry(ImmutableRow):
    """A balanced set of debits and credits posted on one date."""

    number = models.CharField(max_length=40)  # "JV/12/2026-27"
    financial_year = models.CharField(max_length=9)
    sequence_number = models.PositiveIntegerField()
    entry_date = models.DateField(db_index=True)
    narration = models.TextField()
    # What raised the entry, e.g. ("finance.invoice", "<uuid>"). Blank for a
    # manual journal.
    source_type = models.CharField(max_length=60, blank=True, default="", db_index=True)
    source_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    reverses = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_by",
    )
    total = models.DecimalField(max_digits=14, decimal_places=2)
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta(ImmutableRow.Meta):
        db_table = "finance_ledger_entry"
        ordering = ("-entry_date", "-sequence_number")
        constraints = [
            models.UniqueConstraint(fields=["tenant", "number"], name="uniq_ledger_entry_number"),
            models.UniqueConstraint(
                fields=["tenant", "financial_year", "sequence_number"],
                name="uniq_ledger_entry_sequence",
            ),
        ]
        indexes = [models.Index(fields=["tenant", "source_type", "source_id"])]

    def __str__(self) -> str:
        return f"{self.number} {self.entry_date}"


class JournalLine(ImmutableRow):
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="lines")
    line_no = models.PositiveSmallIntegerField()
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    memo = models.CharField(max_length=255, blank=True, default="")

    class Meta(ImmutableRow.Meta):
        db_table = "finance_ledger_line"
        ordering = ("line_no",)
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(debit__gt=0, credit=0) | models.Q(credit__gt=0, debit=0)),
                name="ledger_line_one_sided",
            ),
            models.UniqueConstraint(fields=["entry", "line_no"], name="uniq_ledger_line_no"),
        ]
        indexes = [models.Index(fields=["account", "entry"])]

    def __str__(self) -> str:
        side = f"Dr {self.debit}" if self.debit else f"Cr {self.credit}"
        return f"{self.account.code} {side}"
