"""In-process platform event bus.

The single channel for cross-capability reactions. Capabilities publish events;
others subscribe. Future modules subscribe the same way and never call each
other directly. Dispatch is synchronous now; the contract allows an async
(Celery/Redis) transport later without changing publishers or subscribers.

Two kinds of subscriber (ADR-0003):

* **Ordinary** subscribers react to an event: notify, index, audit. One that
  fails is logged and skipped; it never breaks the publisher. Inside a
  transaction each one runs in its own savepoint, so a failed database write
  in a subscriber cannot poison the publisher's transaction.
* **Critical** subscribers (`subscribe(..., critical=True)`) are part of the
  publisher's write, such as a ledger posting for an issued invoice. They run
  first, inside the caller's transaction, and their errors propagate: the
  publisher's whole write rolls back with them. An event that has a critical
  subscriber must therefore be published inside `transaction.atomic()`;
  `publish` raises if it is not.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from django.db import transaction

logger = logging.getLogger("platform.events")

EventHandler = Callable[..., None]

_subscribers: dict[str, list[EventHandler]] = defaultdict(list)
_critical_subscribers: dict[str, list[EventHandler]] = defaultdict(list)


class EventOutsideTransactionError(RuntimeError):
    """An event with critical subscribers was published outside a transaction."""


class Events:
    """Canonical platform event names."""

    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DELETED = "user.deleted"
    USER_LOGGED_IN = "user.logged_in"
    USER_LOGGED_OUT = "user.logged_out"
    PASSWORD_CHANGED = "user.password_changed"  # noqa: S105 - an event name, not a secret
    FACE_ENROLLED = "user.face_enrolled"
    FACE_REVOKED = "user.face_revoked"
    ROLE_CREATED = "role.created"
    ROLE_CHANGED = "role.changed"
    ROLE_ASSIGNED = "role.assigned"
    PERMISSION_ASSIGNED = "permission.assigned"
    TENANT_CREATED = "tenant.created"
    # Published inside the sample company's tenant context when its sample
    # data is (re)filled. Each module seeds its own records, idempotently;
    # payload: tenant, owner (the sample company's user), today (date).
    SAMPLE_DATA_REQUESTED = "tenant.sample_data_requested"
    NOTIFICATION_CREATED = "notification.created"
    AUDIT_RECORDED = "audit.recorded"
    WORKFLOW_STARTED = "workflow.started"
    WORKFLOW_STEP_APPROVED = "workflow.step_approved"
    WORKFLOW_COMPLETED = "workflow.completed"
    WORKFLOW_FAILED = "workflow.failed"
    WORKFLOW_REJECTED = "workflow.rejected"
    WORKFLOW_CANCELLED = "workflow.cancelled"
    FILE_STORED = "storage.file_stored"
    FILE_DELETED = "storage.file_deleted"
    REPORT_EXPORTED = "reporting.exported"
    SEARCH_REINDEXED = "search.reindexed"
    TAG_CREATED = "tags.created"
    TAG_DELETED = "tags.deleted"
    TAG_ATTACHED = "tags.attached"
    TAG_DETACHED = "tags.detached"
    IDENTITY_RESOLVED = "identity.resolved"
    IDENTITY_MAPPED = "identity.mapped"


def subscribe(event: str, handler: EventHandler, *, critical: bool = False) -> None:
    """Register `handler` for `event`.

    `critical=True` makes the handler part of the publisher's transaction: it
    runs before ordinary subscribers and any exception it raises reaches the
    publisher. Use it only for writes that must commit or fail together with
    the publisher's own write.
    """
    registry = _critical_subscribers if critical else _subscribers
    other = _subscribers if critical else _critical_subscribers
    if handler in other[event]:
        raise ValueError(f"{handler!r} is already subscribed to {event} with another kind")
    if handler not in registry[event]:
        registry[event].append(handler)


def unsubscribe(event: str, handler: EventHandler) -> None:
    for registry in (_subscribers, _critical_subscribers):
        if handler in registry.get(event, []):
            registry[event].remove(handler)


def has_critical_subscribers(event: str) -> bool:
    return bool(_critical_subscribers.get(event))


def _in_caller_transaction(connection) -> bool:
    """True inside an `atomic()` block opened by application code. The block a
    test case wraps around every test does not count, so tests catch a
    publisher that forgot its own transaction."""
    return any(not getattr(block, "_from_testcase", False) for block in connection.atomic_blocks)


def publish(event: str, **payload: Any) -> None:
    """Notify subscribers: critical ones first, then ordinary ones.

    A critical subscriber's exception propagates, so the publisher's
    transaction rolls back. An ordinary subscriber's exception is logged and
    swallowed, so it never breaks the publisher.
    """
    critical = list(_critical_subscribers.get(event, []))
    connection = transaction.get_connection()
    in_transaction = connection.in_atomic_block
    if critical and not _in_caller_transaction(connection):
        raise EventOutsideTransactionError(
            f"{event} has critical subscribers and must be published inside "
            "transaction.atomic(), so they commit or roll back with the publisher."
        )
    for handler in critical:
        handler(event=event, **payload)

    for handler in list(_subscribers.get(event, [])):
        try:
            if in_transaction:
                # A savepoint: a failed query here rolls back only this
                # subscriber, not the publisher's transaction.
                with transaction.atomic():
                    handler(event=event, **payload)
            else:
                handler(event=event, **payload)
        except Exception:  # noqa: BLE001 - one bad subscriber must not cascade
            logger.exception("Event subscriber failed for %s", event)
