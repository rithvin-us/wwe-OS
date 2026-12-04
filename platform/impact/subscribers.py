"""Event subscribers that feed `ImpactEvent` without coupling modules to `impact`."""

from __future__ import annotations

from typing import Any

from shared.events import Events, subscribe

from impact.services import ImpactService


def _on_purchase_event(
    event: str, instance: Any = None, changes: dict | None = None, **_extra
) -> None:
    if instance is None:
        return
    tenant = getattr(instance, "tenant", None)
    if tenant is None:
        return
    svc = ImpactService()
    if event == "purchase.bill.ingested":
        svc.record_event(
            tenant=tenant,
            kind="purchase_bill",
            module="purchase",
            object_type="PurchaseBill",
            object_id=str(getattr(instance, "id", "")),
            started_at=getattr(instance, "created_at", None),
            finished_at=getattr(instance, "updated_at", None),
            touchless=getattr(instance, "status", "") == "processed",
            is_duplicate=bool(getattr(instance, "is_duplicate", False)),
        )
    elif event in ("purchase.bill.processed", "purchase.bill.needs_attention"):
        edited_fields = [
            k
            for k, v in (changes or {}).items()
            if isinstance(v, dict) and ("from" in v or "to" in v)
        ]
        svc.record_event(
            tenant=tenant,
            kind="purchase_bill",
            module="purchase",
            object_type="PurchaseBill",
            object_id=str(getattr(instance, "id", "")),
            started_at=getattr(instance, "created_at", None),
            finished_at=getattr(instance, "updated_at", None),
            touchless=len(edited_fields) == 0 and event == "purchase.bill.processed",
            corrections=len(edited_fields),
            corrected_fields=edited_fields,
            is_duplicate=bool(getattr(instance, "is_duplicate", False)),
        )


def _on_audit_recorded(event: str, instance: Any = None, **_extra) -> None:
    if instance is None or getattr(instance, "tenant", None) is None:
        return
    tenant = instance.tenant
    action = getattr(instance, "action", "")
    changes = getattr(instance, "changes", None) or {}
    svc = ImpactService()

    if action == "finance.invoice_imported":
        corrected = changes.get("corrected_fields") or {}
        corrected_keys = list(corrected.keys()) if isinstance(corrected, dict) else []
        svc.record_event(
            tenant=tenant,
            kind="invoice_import",
            module="finance",
            object_type="Invoice",
            object_id=str(getattr(instance, "object_id", "")),
            started_at=getattr(instance, "created_at", None),
            finished_at=getattr(instance, "created_at", None),
            touchless=len(corrected_keys) == 0,
            corrections=len(corrected_keys),
            corrected_fields=corrected_keys,
        )
    elif action == "hr.payroll.generated":
        svc.record_event(
            tenant=tenant,
            kind="payroll_run",
            module="hr",
            object_type="Payroll",
            object_id=str(getattr(instance, "object_id", "")),
        )
    elif action == "hr.register.generated":
        svc.record_event(
            tenant=tenant,
            kind="register_generation",
            module="hr",
            object_type="GenerationLog",
            object_id=str(getattr(instance, "object_id", "")),
        )
    elif action == "hr.attendance.checkin":
        svc.record_event(
            tenant=tenant,
            kind="attendance_auto",
            module="hr",
            object_type="Attendance",
            object_id=str(getattr(instance, "object_id", "")),
        )
    elif action == "hr.attendance.bulk_updated":
        svc.record_event(
            tenant=tenant,
            kind="attendance_manual",
            module="hr",
            object_type="Attendance",
            object_id=str(getattr(instance, "object_id", "")),
        )
    elif action == "documents.created":
        svc.record_event(
            tenant=tenant,
            kind="email_document",
            module="documents",
            object_type="Document",
            object_id=str(getattr(instance, "object_id", "")),
            touchless=True,
        )


def register_subscribers() -> None:
    for ev in (
        "purchase.bill.ingested",
        "purchase.bill.processed",
        "purchase.bill.needs_attention",
    ):
        subscribe(ev, _on_purchase_event)
    subscribe(Events.AUDIT_RECORDED, _on_audit_recorded)
