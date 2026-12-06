"""Ledger subscribers.

* Every new company starts with the default chart of accounts.
* Invoices and purchase bills post their journal entries as **critical**
  subscribers (ADR-0003): the entry commits or rolls back with the document,
  and a failed posting blocks the business action instead of leaving the
  books silently out of step. Posting rules live in `ledger.postings`.
"""

from __future__ import annotations

from finance.backend.events.registry import (
    INVOICE_CANCELLED,
    INVOICE_DELETED,
    INVOICE_GENERATED,
    INVOICE_IMPORTED,
    INVOICE_UPDATED,
)
from purchase.backend.events.registry import (
    PURCHASE_BILL_CONFIRMED,
    PURCHASE_BILL_DELETED,
    PURCHASE_BILL_PROCESSED,
    PURCHASE_BILL_REJECTED,
)
from shared.events import Events, subscribe


def _seed_chart(event: str, instance=None, **_payload) -> None:
    from finance.backend.ledger.services import seed_chart_of_accounts

    if instance is not None:
        seed_chart_of_accounts(instance)


# --------------------------------------------------------------------------- #
# Invoices
# --------------------------------------------------------------------------- #
def _invoice_narration(invoice) -> str:
    return f"Invoice {invoice.number} to {invoice.consignee_name}"


def _invoice_issued(event: str, instance=None, actor=None, **_payload) -> None:
    from finance.backend.ledger import postings

    postings.post_document(
        tenant=instance.tenant,
        source_type=postings.SOURCE_INVOICE,
        source_id=instance.id,
        document_date=instance.invoice_date,
        narration=_invoice_narration(instance),
        lines=postings.invoice_lines(instance),
        actor=actor,
    )


def _invoice_corrected(event: str, instance=None, actor=None, **_payload) -> None:
    from finance.backend.ledger import postings

    postings.repost_document(
        tenant=instance.tenant,
        source_type=postings.SOURCE_INVOICE,
        source_id=instance.id,
        document_date=instance.invoice_date,
        narration=f"{_invoice_narration(instance)} (revision {instance.revision})",
        lines=postings.invoice_lines(instance),
        reason=f"invoice {instance.number} corrected",
        actor=actor,
    )


def _invoice_withdrawn(event: str, instance=None, actor=None, **_payload) -> None:
    from finance.backend.ledger import postings

    what = "cancelled" if event == INVOICE_CANCELLED else "deleted"
    postings.reverse_document(
        tenant=instance.tenant,
        source_type=postings.SOURCE_INVOICE,
        source_id=instance.id,
        reason=f"invoice {instance.number} {what}",
        actor=actor,
    )


# --------------------------------------------------------------------------- #
# Purchase bills: the payload's `posting` mapping is the contract
# --------------------------------------------------------------------------- #
def _bill_narration(posting) -> str:
    reference = posting.get("reference") or "without number"
    return f"Purchase bill {reference} from {posting.get('vendor') or 'supplier'}"


def _bill_confirmed(event: str, instance=None, actor=None, posting=None, **_payload) -> None:
    from finance.backend.ledger import postings

    if not posting:
        return
    postings.post_document(
        tenant=instance.tenant,
        source_type=postings.SOURCE_PURCHASE_BILL,
        source_id=instance.id,
        document_date=posting["date"],
        narration=_bill_narration(posting),
        lines=postings.purchase_bill_lines(posting),
        actor=actor,
    )


def _bill_corrected(event: str, instance=None, actor=None, posting=None, **_payload) -> None:
    from finance.backend.ledger import postings

    if not posting:
        return
    postings.repost_document(
        tenant=instance.tenant,
        source_type=postings.SOURCE_PURCHASE_BILL,
        source_id=instance.id,
        document_date=posting["date"],
        narration=_bill_narration(posting),
        lines=postings.purchase_bill_lines(posting),
        reason="purchase bill corrected",
        actor=actor,
    )


def _bill_withdrawn(event: str, instance=None, actor=None, **_payload) -> None:
    from finance.backend.ledger import postings

    what = "rejected" if event == PURCHASE_BILL_REJECTED else "deleted"
    postings.reverse_document(
        tenant=instance.tenant,
        source_type=postings.SOURCE_PURCHASE_BILL,
        source_id=instance.id,
        reason=f"purchase bill {what}",
        actor=actor,
    )


def register() -> None:
    subscribe(Events.TENANT_CREATED, _seed_chart)

    subscribe(INVOICE_GENERATED, _invoice_issued, critical=True)
    subscribe(INVOICE_IMPORTED, _invoice_issued, critical=True)
    subscribe(INVOICE_UPDATED, _invoice_corrected, critical=True)
    subscribe(INVOICE_CANCELLED, _invoice_withdrawn, critical=True)
    subscribe(INVOICE_DELETED, _invoice_withdrawn, critical=True)

    subscribe(PURCHASE_BILL_CONFIRMED, _bill_confirmed, critical=True)
    subscribe(PURCHASE_BILL_PROCESSED, _bill_corrected, critical=True)
    subscribe(PURCHASE_BILL_REJECTED, _bill_withdrawn, critical=True)
    subscribe(PURCHASE_BILL_DELETED, _bill_withdrawn, critical=True)
