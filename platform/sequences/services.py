"""Locked, gap-free number allocation for any document series.

Modules number their documents through `SequenceService` instead of keeping
their own counter tables. Three rules hold for every series:

* **Reserve, don't guess.** `reserve()` is the only way a number is issued.
* **The register wins over the counter.** The caller passes `floor`, the
  highest number already used in its own register; every allocation takes
  `max(counter, floor) + 1`. A document imported straight into the register
  still pushes the series past itself.
* **Lock the row.** The counter row is locked for the rest of the caller's
  transaction where the database supports it, so two requests never get the
  same number. Call `reserve()` inside the transaction that saves the
  document: if that write rolls back, the number is given back with it.

The owning module's unique constraint on its document number stays the last
line of defence.
"""

from __future__ import annotations

from datetime import date

from django.db import connection, transaction
from shared.services import BaseService

from sequences.models import Sequence

# Indian financial year: 1 April - 31 March.
FY_START_MONTH = 4


def financial_year_for(day: date) -> str:
    """`date(2026, 7, 26)` -> `"2026-27"`; `date(2026, 2, 1)` -> `"2025-26"`."""
    start = day.year if day.month >= FY_START_MONTH else day.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def _locked_row(*, tenant, key: str) -> Sequence:
    row, _created = Sequence.all_objects.get_or_create(
        tenant=tenant, key=key, defaults={"last_number": 0}
    )
    # SQLite (tests) has no SELECT ... FOR UPDATE and does not need it: it
    # serialises writes anyway.
    if connection.features.has_select_for_update:
        row = Sequence.all_objects.select_for_update().filter(pk=row.pk).get()
    return row


class SequenceService(BaseService):
    def peek(self, *, tenant, key: str, floor: int = 0) -> int:
        """The number the next `reserve()` would return. Reserves nothing, so a
        preview never burns a number."""
        row = Sequence.all_objects.filter(tenant=tenant, key=key).first()
        counter = row.last_number if row else 0
        return max(counter, floor) + 1

    def reserve(self, *, tenant, key: str, floor: int = 0) -> int:
        """Claims and returns the next number, atomically."""
        with transaction.atomic():
            row = _locked_row(tenant=tenant, key=key)
            row.last_number = max(row.last_number, floor) + 1
            row.save(update_fields=["last_number", "updated_at"])
            return row.last_number

    def reconcile(self, *, tenant, key: str, value: int) -> int:
        """Pulls the counter up to at least `value`, atomically. For a document
        saved under a number it already carries (an import, a hand-typed
        number), so the next `reserve()` lands above it."""
        with transaction.atomic():
            row = _locked_row(tenant=tenant, key=key)
            if value > row.last_number:
                row.last_number = value
                row.save(update_fields=["last_number", "updated_at"])
            return row.last_number

    def reset(self, *, key_prefix: str, tenant=None) -> None:
        """Deletes every counter whose key starts with `key_prefix`. For demo
        resets only: on real data a counter never goes backwards."""
        rows = Sequence.all_objects.filter(key__startswith=key_prefix)
        if tenant is not None:
            rows = rows.filter(tenant=tenant)
        rows.hard_delete()
