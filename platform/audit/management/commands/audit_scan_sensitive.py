"""One-off audit scanner that reports rows holding unredacted sensitive keys.

Read-only by design: it never mutates or deletes rows in the immutable
`audit_log` table. The operator decides whether to archive reported entries.
"""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand

from audit.models import AuditLog
from audit.redaction import find_unredacted_sensitive_keys


class Command(BaseCommand):
    help = "Scan existing AuditLog rows for unredacted sensitive keys (read-only report)."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--json",
            action="store_true",
            dest="as_json",
            help="Emit machine-readable JSON summary.",
        )

    def handle(self, *args, **options) -> None:
        findings: list[dict[str, str | list[str]]] = []
        for row in AuditLog.objects.order_by("created_at").iterator():
            keys = find_unredacted_sensitive_keys(row.changes)
            if keys:
                findings.append(
                    {
                        "id": str(row.id),
                        "tenant_id": str(row.tenant_id or ""),
                        "created_at": row.created_at.isoformat(),
                        "module": row.module,
                        "action": row.action,
                        "object_type": row.object_type,
                        "object_id": row.object_id,
                        "sensitive_keys": keys,
                        "archived": row.archived,
                    }
                )

        if options["as_json"]:
            self.stdout.write(json.dumps({"count": len(findings), "findings": findings}, indent=2))
            return

        if not findings:
            self.stdout.write(
                self.style.SUCCESS("No audit rows contain unredacted sensitive keys.")
            )
            return

        self.stdout.write(
            self.style.WARNING(
                f"Found {len(findings)} audit row(s) with unredacted sensitive keys "
                "(no rows modified):"
            )
        )
        for item in findings:
            keys_str = ", ".join(item["sensitive_keys"])
            self.stdout.write(
                f"  - {item['id']} [{item['created_at']}] {item['module']}:{item['action']} "
                f"{item['object_type']}#{item['object_id']} "
                f"keys=[{keys_str}] archived={item['archived']}"
            )
