"""Confirm existing approved or paid bills so the ledger posts them.

Publishes `purchase.bill.confirmed` for each, the same event approval and
payment publish; the ledger posts a bill once, so it is safe to run more
than once. Each bill runs in its own transaction; one failure is reported and
the rest carry on.

    python manage.py purchase_ledger_backfill --dry-run
    python manage.py purchase_ledger_backfill [--tenant <tenant_id>]
"""

from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from shared.events import publish

from purchase.backend.events.registry import PURCHASE_BILL_CONFIRMED
from purchase.backend.models import ApprovalStatus, PaymentStatus, PurchaseBill
from purchase.backend.services.purchase_bill import bill_posting


class Command(BaseCommand):
    help = "Confirm existing approved or paid purchase bills to the ledger."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--tenant", default="", help="Limit to one tenant id.")
        parser.add_argument(
            "--dry-run", action="store_true", help="List what would post; write nothing."
        )

    def handle(self, *args, **options) -> None:
        bills = PurchaseBill.objects.filter(
            Q(approval_status=ApprovalStatus.APPROVED) | Q(payment_status=PaymentStatus.PAID)
        ).select_related("tenant", "vendor")
        if options["tenant"]:
            bills = bills.filter(tenant_id=options["tenant"])

        sent = failed = 0
        for bill in bills.order_by("purchase_date", "created_at"):
            label = bill.invoice_number or str(bill.id)
            if options["dry_run"]:
                self.stdout.write(f"would confirm {label} ({bill.total_rate})")
                sent += 1
                continue
            try:
                with transaction.atomic():
                    publish(PURCHASE_BILL_CONFIRMED, instance=bill, posting=bill_posting(bill))
                sent += 1
            except Exception as exc:  # noqa: BLE001 - report and carry on
                failed += 1
                self.stderr.write(f"{label}: {exc}")

        verb = "would confirm" if options["dry_run"] else "confirmed"
        self.stdout.write(
            self.style.SUCCESS(
                f"Bills: {sent} {verb} (already-posted bills are left as they are), "
                f"{failed} failed."
            )
        )
