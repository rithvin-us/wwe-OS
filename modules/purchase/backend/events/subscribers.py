"""Wires purchase events into platform capabilities (audit).

Imported once from PurchaseConfig.ready(). Each handler calls the platform's
own service — this module never touches audit's internals, only its public
service surface, exactly as any other caller would.
"""

from __future__ import annotations

from typing import Any

from shared.events import subscribe

from purchase.backend.events.registry import (
    PURCHASE_BILL_APPROVED,
    PURCHASE_BILL_DELETED,
    PURCHASE_BILL_INGESTED,
    PURCHASE_BILL_NEEDS_ATTENTION,
    PURCHASE_BILL_PAID,
    PURCHASE_BILL_PROCESSED,
    PURCHASE_BILL_REJECTED,
    PURCHASE_BILL_UNPAID,
)


def _record_audit(
    event: str,
    instance: Any = None,
    actor: Any = None,
    changes: dict[str, Any] | None = None,
    **_extra: Any,
) -> None:
    from audit.services import AuditService

    AuditService().record(
        action=event,
        module="purchase",
        object_type=type(instance).__name__ if instance is not None else "",
        object_id=str(getattr(instance, "id", "") or ""),
        changes=changes or {},
        actor=actor,
        tenant=getattr(instance, "tenant", None),
    )


for _event in (
    PURCHASE_BILL_INGESTED,
    PURCHASE_BILL_PROCESSED,
    PURCHASE_BILL_NEEDS_ATTENTION,
    PURCHASE_BILL_APPROVED,
    PURCHASE_BILL_REJECTED,
    PURCHASE_BILL_PAID,
    PURCHASE_BILL_UNPAID,
    PURCHASE_BILL_DELETED,
):
    subscribe(_event, _record_audit)
