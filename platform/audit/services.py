from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from django.db import transaction
from shared import context
from shared.events import Events, publish
from shared.services import BaseService

from audit.chain import compute_entry_hash, payload_for_entry
from audit.diff import diff
from audit.models import AuditChainHead, AuditLog
from audit.redaction import redact_changes


class AuditService(BaseService):
    def record(
        self,
        *,
        action: str,
        module: str,
        object_type: str = "",
        object_id: str = "",
        changes: dict[str, Any] | None = None,
        before: Any = None,
        after: Any = None,
        diff_fields: Iterable[str] | None = None,
        actor=None,
        tenant=None,
    ) -> AuditLog:
        ctx = context.get_context()
        actor = actor or context.current_user()
        tenant = tenant or ctx.tenant

        resolved_changes = redact_changes(changes)
        if before is not None and after is not None:
            computed = diff(before, after, fields=diff_fields)
            resolved_changes = {**resolved_changes, **computed}

        head_key = str(tenant.id) if getattr(tenant, "id", None) else "global"
        with transaction.atomic():
            head, _ = AuditChainHead.objects.get_or_create(
                head_key=head_key,
                defaults={"tenant": tenant if getattr(tenant, "id", None) else None},
            )
            head = AuditChainHead.objects.select_for_update().get(pk=head.pk)
            next_seq = head.sequence + 1
            prev_hash = head.last_hash or ""

            entry = AuditLog(
                action=action,
                module=module,
                object_type=object_type,
                object_id=str(object_id or ""),
                changes=resolved_changes,
                actor=actor if getattr(actor, "pk", None) else None,
                tenant=tenant,
                ip_address=ctx.ip_address,
                user_agent=ctx.user_agent or "",
                chain_seq=next_seq,
                prev_hash=prev_hash,
            )
            entry_hash = compute_entry_hash(prev_hash, payload_for_entry(entry))
            entry.entry_hash = entry_hash
            entry.save()

            head.sequence = next_seq
            head.last_hash = entry_hash
            head.save(update_fields=["sequence", "last_hash", "updated_at"])

        publish(Events.AUDIT_RECORDED, instance=entry)
        return entry


# --------------------------------------------------------------------------- #
# Event subscribers — capabilities emit events; audit records them.
# --------------------------------------------------------------------------- #

_MODULE_BY_PREFIX = {
    "user": "users",
    "role": "roles",
    "permission": "permissions",
    "tenant": "tenancy",
    "notification": "notifications",
}


def _on_event(event: str, instance=None, actor=None, changes=None, **_extra) -> None:
    module = _MODULE_BY_PREFIX.get(event.split(".", 1)[0], "platform")
    AuditService().record(
        action=event,
        module=module,
        object_type=type(instance).__name__ if instance is not None else "",
        object_id=getattr(instance, "id", "") if instance is not None else "",
        changes=changes or {},
        actor=actor,
    )


AUDITED_EVENTS = [
    Events.USER_CREATED,
    Events.USER_UPDATED,
    Events.USER_DELETED,
    Events.USER_LOGGED_IN,
    Events.USER_LOGGED_OUT,
    Events.PASSWORD_CHANGED,
    Events.ROLE_CREATED,
    Events.ROLE_CHANGED,
    Events.ROLE_ASSIGNED,
    Events.PERMISSION_ASSIGNED,
    Events.TENANT_CREATED,
]
