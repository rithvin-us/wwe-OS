"""Audit trail CSV/XLSX export via the platform reporting engine (A7)."""

from __future__ import annotations

import json

from reporting.registry import ReportDefinition, register_report
from reporting.spec import ReportColumn, ReportSpec

from audit.models import AuditLog


def build_audit_report_spec(tenant, filters: dict) -> ReportSpec:
    qs = AuditLog.objects.filter(tenant=tenant).select_related("actor").order_by("-created_at")

    module = (filters.get("module") or "").strip()
    if module:
        qs = qs.filter(module=module)

    action = (filters.get("action") or "").strip()
    if action:
        qs = qs.filter(action=action)

    archived_param = filters.get("archived")
    if archived_param in (True, "true", "True", "1"):
        qs = qs.filter(archived=True)
    elif archived_param in (False, "false", "False", "0"):
        qs = qs.filter(archived=False)

    date_from = filters.get("date_from")
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)

    date_to = filters.get("date_to")
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    limit = int(filters.get("limit") or 5000)
    rows = []
    for entry in qs[:limit]:
        rows.append(
            {
                "timestamp": entry.created_at.isoformat(),
                "actor": getattr(entry.actor, "email", "") or "system",
                "module": entry.module,
                "action": entry.action,
                "object_type": entry.object_type,
                "object_id": entry.object_id,
                "archived": "yes" if entry.archived else "no",
                "changes": json.dumps(entry.changes or {}, sort_keys=True),
                "entry_hash": entry.entry_hash,
            }
        )

    return ReportSpec(
        key="audit-trail",
        title="Audit trail",
        module="audit",
        subtitle="Immutable, hash-chained platform & business audit events.",
        columns=[
            ReportColumn("timestamp", "Timestamp"),
            ReportColumn("actor", "Actor"),
            ReportColumn("module", "Module"),
            ReportColumn("action", "Action"),
            ReportColumn("object_type", "Record type"),
            ReportColumn("object_id", "Record ID"),
            ReportColumn("archived", "Archived"),
            ReportColumn("changes", "Changes"),
            ReportColumn("entry_hash", "Entry SHA-256"),
        ],
        rows=rows,
        filters=filters,
    )


def register_reports() -> None:
    register_report(
        ReportDefinition(
            key="audit-trail",
            label="Audit trail",
            module="audit",
            permission="audit.view",
            description="Filtered immutable audit log export (CSV / XLSX) for compliance review.",
            build_spec=build_audit_report_spec,
        )
    )
