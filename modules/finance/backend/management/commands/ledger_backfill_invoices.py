"""Post ledger entries for invoices issued before the ledger existed.

Idempotent: an invoice that already has an active entry is skipped, so it is
safe to run more than once. Cancelled and deleted invoices post nothing.
Each invoice posts in its own transaction; one failure is reported and the
rest carry on. Entries in a locked month are dated today (see
`ledger.postings`). Payments are not backfilled here: receipts arrive with
Phase 2 step 4.

    python manage.py ledger_backfill_invoices --dry-run
    python manage.py ledger_backfill_invoices [--tenant <tenant_id>]
"""

from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction
from finance.backend.ledger import postings
from finance.backend.models.invoice import Invoice, InvoiceStatus


class Command(BaseCommand):
    help = "Post ledger entries for existing issued invoices that have none."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--tenant", default="", help="Limit to one tenant id.")
        parser.add_argument(
            "--dry-run", action="store_true", help="List what would post; write nothing."
        )

    def handle(self, *args, **options) -> None:
        invoices = Invoice.objects.filter(status=InvoiceStatus.ISSUED).select_related("tenant")
        if options["tenant"]:
            invoices = invoices.filter(tenant_id=options["tenant"])

        posted = skipped = failed = 0
        for invoice in invoices.order_by("invoice_date", "sequence_number"):
            if postings.active_entry(
                tenant=invoice.tenant, source_type=postings.SOURCE_INVOICE, source_id=invoice.id
            ):
                skipped += 1
                continue
            if options["dry_run"]:
                self.stdout.write(f"would post {invoice.number} ({invoice.total})")
                posted += 1
                continue
            try:
                with transaction.atomic():
                    postings.post_document(
                        tenant=invoice.tenant,
                        source_type=postings.SOURCE_INVOICE,
                        source_id=invoice.id,
                        document_date=invoice.invoice_date,
                        narration=f"Invoice {invoice.number} to {invoice.consignee_name}",
                        lines=postings.invoice_lines(invoice),
                    )
                posted += 1
            except Exception as exc:  # noqa: BLE001 - report and carry on
                failed += 1
                self.stderr.write(f"{invoice.number}: {exc}")

        verb = "would post" if options["dry_run"] else "posted"
        self.stdout.write(
            self.style.SUCCESS(
                f"Invoices: {posted} {verb}, {skipped} already posted, {failed} failed."
            )
        )
