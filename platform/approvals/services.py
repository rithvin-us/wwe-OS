"""Approval Center — one inbox for every pending human decision across the
platform (leave, expenses, and whatever else registers a source).

The centre owns aggregation, permission enforcement and routing a decision back
to the module that owns it; each module owns what a pending item looks like and
what approving/rejecting it actually does. No decision logic is duplicated here
— `decide` just calls back into the registered source.
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from django.db import transaction
from shared.exceptions import PermissionDeniedError, ValidationError
from shared.services import BaseService

from approvals import registry

logger = logging.getLogger(__name__)


class ApprovalService(BaseService):
    def pending(self, *, user, failed: list[str] | None = None) -> list[dict[str, Any]]:
        """Every pending approval across the sources this user may view,
        oldest first (longest-waiting at the top).

        A source that raises is logged and skipped, and its label appended to
        `failed` (when given), so one module's fault never empties the whole
        approvals list."""
        tenant = None if getattr(user, "is_superuser", False) else getattr(user, "tenant", None)
        results: list[dict[str, Any]] = []
        for source in registry.all_sources():
            if not self._may(user, source.view_permission):
                continue
            try:
                with transaction.atomic():
                    rows = [asdict(a) for a in source.pending(tenant)]
            except Exception:  # noqa: BLE001 - isolate one bad source
                logger.exception("Approval source %s failed", source.kind)
                if failed is not None:
                    failed.append(source.label)
                continue
            for row in rows:
                row["label"] = source.label
                results.append(row)
        results.sort(key=lambda a: (a["submitted_at"] is None, a["submitted_at"]))
        return results

    def decide(self, *, user, kind: str, object_id: str, approve: bool, note: str = "") -> None:
        source = registry.get(kind)
        if not self._may(user, source.decide_permission):
            raise PermissionDeniedError("You do not have permission to decide this approval.")
        if not approve and not note.strip():
            raise ValidationError(detail={"note": ["A reason is required to reject."]})
        source.decide(object_id, approve=approve, actor=user, note=note.strip())

    @staticmethod
    def _may(user, permission: str) -> bool:
        if getattr(user, "is_superuser", False):
            return True
        return user.has_platform_permission(permission)
