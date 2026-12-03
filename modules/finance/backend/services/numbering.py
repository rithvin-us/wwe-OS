"""The shared AMC + Sales bill number sequence.

One sequence per financial year, one number per invoice, never a gap and
never a repeat. Three rules make that hold:

* **Reserve, don't guess.** `reserve()` is the only way a number is issued,
  and it is the same call whether the invoice was raised by an automation or
  typed in by hand — so a manual bill takes the next number rather than
  inventing one beside the sequence.
* **The register wins over the counter.** Every allocation takes
  `max(counter, highest number already saved) + 1`, so an invoice imported or
  back-filled straight into the register still pushes the sequence past it.
  Soft-deleted invoices count: a cancelled bill has already been seen by the
  outside world and its number must never be handed out again.
* **One counter, held by the platform.** The counter lives in the platform
  `sequences` capability under the key `finance.invoice/<financial year>`,
  which also locks it for the rest of the caller's transaction.
* **The database has the last word.** `Invoice`'s unique constraints on
  `(tenant, financial_year, sequence_number)` and `(tenant, number)` mean a
  race that slipped past both of the above still cannot commit.
"""

from __future__ import annotations

import re

from django.conf import settings
from django.db import models
from finance.backend.models.invoice import Invoice
from sequences.services import FY_START_MONTH, SequenceService, financial_year_for
from shared.exceptions import ValidationError
from shared.services import BaseService

__all__ = [
    "FY_START_MONTH",
    "InvoiceNumberingService",
    "financial_year_for",
    "format_invoice_number",
    "parse_invoice_number",
    "sequence_key",
]

# "2026-27" — four digits, hyphen, two digits.
_FINANCIAL_YEAR_RE = re.compile(r"^\d{4}-\d{2}$")


def sequence_key(financial_year: str) -> str:
    """The platform sequence that numbers invoices in `financial_year`."""
    return f"finance.invoice/{financial_year}"


def format_invoice_number(sequence_number: int, financial_year: str) -> str:
    """`(12, "2026-27")` -> `"G/M/12/2026-27"`. The prefix is configuration
    (`INVOICE_NUMBER_PREFIX`), not a literal, so it can change without a
    code change when the company's numbering does."""
    return f"{settings.INVOICE_NUMBER_PREFIX}/{sequence_number}/{financial_year}"


def parse_invoice_number(number: str) -> tuple[int, str]:
    """`"G/M/12/2026-27"` -> `(12, "2026-27")`. The inverse of
    `format_invoice_number`, for back-filling a historical invoice under the
    number it already carries.

    Parses from the right so a configurable, slash-containing prefix is handled:
    the last `/`-segment is the financial year, the one before it the integer
    serial. Anything that is not `.../<int>/<YYYY-YY>` raises `ValidationError`
    — the operator then corrects the number by hand in the review grid.
    """
    parts = [segment.strip() for segment in str(number).split("/") if segment.strip()]
    if len(parts) < 2:
        raise ValidationError(
            detail={"number": ["An invoice number must look like PREFIX/<serial>/<YYYY-YY>."]}
        )
    financial_year, serial = parts[-1], parts[-2]
    if not _FINANCIAL_YEAR_RE.match(financial_year):
        raise ValidationError(
            detail={"number": [f"'{financial_year}' is not a financial year like 2026-27."]}
        )
    try:
        sequence_number = int(serial)
    except ValueError:
        raise ValidationError(
            detail={"number": [f"'{serial}' is not a whole invoice serial number."]}
        ) from None
    if sequence_number <= 0:
        raise ValidationError(detail={"number": ["The invoice serial must be a positive number."]})
    return sequence_number, financial_year


def _highest_saved(tenant, financial_year: str) -> int:
    # all_objects: soft-deleted invoices still hold their number.
    aggregate = Invoice.all_objects.filter(tenant=tenant, financial_year=financial_year).aggregate(
        highest=models.Max("sequence_number")
    )
    return aggregate["highest"] or 0


class InvoiceNumberingService(BaseService):
    def peek(self, *, tenant, financial_year: str) -> int:
        """The number the next invoice would get. Reserves nothing — this is
        what the preview shows, so opening a preview never burns a number."""
        return SequenceService().peek(
            tenant=tenant,
            key=sequence_key(financial_year),
            floor=_highest_saved(tenant, financial_year),
        )

    def reserve(self, *, tenant, financial_year: str) -> int:
        """Claims and returns the next number, atomically."""
        return SequenceService().reserve(
            tenant=tenant,
            key=sequence_key(financial_year),
            floor=_highest_saved(tenant, financial_year),
        )

    def reconcile(self, *, tenant, financial_year: str, sequence_number: int) -> int:
        """Pulls the counter up to at least `sequence_number`, atomically.

        Used when a historical invoice is back-filled under its own printed
        number instead of one freshly reserved: the next `reserve()` must land
        above it. `reserve()`/`peek()` already reconcile against the highest
        number saved, so this is belt-and-braces — but it makes the guarantee
        hold the instant the import commits, independently of that scan and safe
        against a concurrent reserve."""
        return SequenceService().reconcile(
            tenant=tenant, key=sequence_key(financial_year), value=sequence_number
        )
