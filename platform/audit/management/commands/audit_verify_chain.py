"""Verify tamper-evident AuditLog hash chains across tenants (A5).

Run manually or on a weekly cron schedule:
    python manage.py audit_verify_chain
    python manage.py audit_verify_chain --alert
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from audit.chain import notify_chain_failures, verify_all_chains


class Command(BaseCommand):
    help = "Verify SHA-256 hash chain continuity across all tenant AuditLog streams."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--alert",
            action="store_true",
            help="Create owner notifications when chain tampering is detected.",
        )

    def handle(self, *args, **options) -> None:
        report = verify_all_chains()
        if report["ok"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Audit chain verified: {report['entries_checked']} entries across "
                    f"{report['tenants_checked']} stream(s)."
                )
            )
            return

        if options.get("alert"):
            notify_chain_failures(report)
        raise CommandError(
            f"Audit chain verification FAILED: {len(report['failures'])} stream(s) corrupted."
        )
