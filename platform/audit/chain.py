"""Tamper-evident hash chain calculation & verification for AuditLog (A5)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from audit.models import AuditLog


def canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def payload_for_entry(entry: AuditLog) -> dict[str, Any]:
    return {
        "id": str(entry.id),
        "tenant_id": str(entry.tenant_id or ""),
        "actor_id": str(entry.actor_id or ""),
        "action": entry.action,
        "module": entry.module,
        "object_type": entry.object_type,
        "object_id": entry.object_id,
        "ip_address": str(entry.ip_address or ""),
        "user_agent": entry.user_agent or "",
        "changes": entry.changes or {},
        "chain_seq": int(entry.chain_seq or 0),
    }


def compute_entry_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    material = f"{prev_hash}:{canonical_json(payload)}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def verify_tenant_chain(tenant_id=None) -> tuple[bool, int, list[str]]:
    """Verify hash chain continuity for a tenant (or global null-tenant entries)."""
    entries = list(
        AuditLog.objects.filter(tenant_id=tenant_id)
        .filter(chain_seq__gt=0)
        .order_by("chain_seq", "created_at", "id")
    )
    expected_prev = ""
    errors: list[str] = []
    for entry in entries:
        if entry.prev_hash != expected_prev:
            errors.append(
                f"AuditLog {entry.id} (seq={entry.chain_seq}): prev_hash mismatch "
                f"(expected {expected_prev[:12] or 'genesis'}, "
                f"got {entry.prev_hash[:12] or 'empty'})."
            )
        expected_hash = compute_entry_hash(entry.prev_hash, payload_for_entry(entry))
        if entry.entry_hash != expected_hash:
            errors.append(
                f"AuditLog {entry.id} (seq={entry.chain_seq}): entry_hash mismatch "
                "(row contents may have been modified outside Django)."
            )
        expected_prev = entry.entry_hash
    return (len(errors) == 0, len(entries), errors)


def verify_all_chains() -> dict[str, Any]:
    tenant_ids = list(
        AuditLog.objects.filter(chain_seq__gt=0)
        .values_list("tenant_id", flat=True)
        .distinct()
    )
    total_checked = 0
    all_errors: list[dict[str, Any]] = []
    for tid in tenant_ids:
        ok, checked, errors = verify_tenant_chain(tenant_id=tid)
        total_checked += checked
        if not ok:
            all_errors.append({"tenant_id": str(tid or "global"), "errors": errors})
    return {
        "ok": len(all_errors) == 0,
        "tenants_checked": len(tenant_ids),
        "entries_checked": total_checked,
        "failures": all_errors,
    }


def notify_chain_failures(report: dict[str, Any]) -> int:
    """Send urgent owner notifications if chain verification failed."""
    if report.get("ok", True):
        return 0
    from notifications.services import NotificationService
    from roles.models import UserRole
    from tenancy.models import Tenant

    sent = 0
    for failure in report.get("failures", []):
        tid = failure["tenant_id"]
        if tid == "global":
            continue
        tenant = Tenant.objects.filter(id=tid).first()
        if tenant is None:
            continue
        owners = [
            ur.user
            for ur in UserRole.objects.filter(
                role__slug="owner", user__tenant=tenant
            ).select_related("user")
        ]
        summary = "; ".join(failure["errors"][:3])
        for owner in owners:
            NotificationService().create(
                recipient=owner,
                tenant=tenant,
                title="Audit chain verification failed",
                body=f"Tamper check detected hash mismatch: {summary}",
                category="security",
                data={"errors": failure["errors"][:5]},
            )
            sent += 1
    return sent
