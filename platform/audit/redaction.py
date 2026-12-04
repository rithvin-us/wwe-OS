"""Audit redaction registry and sanitizer.

Modules register sensitive field names (for example HR's salary, bank_account,
PAN, Aadhaar, face embeddings) from their `apps.py` `ready()` hook so raw
values are never copied into the immutable audit trail.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

REDACTED_MASK = "•••"

# Lowercased field names registered across modules.
AUDIT_REDACTED_FIELDS: set[str] = set()


def register_redacted_fields(fields: Iterable[str]) -> None:
    """Register field names whose values must never appear in audit changes."""
    for field in fields:
        cleaned = str(field).strip().lower()
        if cleaned:
            AUDIT_REDACTED_FIELDS.add(cleaned)


def get_redacted_fields() -> frozenset[str]:
    return frozenset(AUDIT_REDACTED_FIELDS)


def is_redacted(field_name: str) -> bool:
    return str(field_name).strip().lower() in AUDIT_REDACTED_FIELDS


def redacted_diff_entry() -> dict[str, Any]:
    return {"from": REDACTED_MASK, "to": REDACTED_MASK, "redacted": True}


def _is_already_redacted_marker(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and value.get("redacted") is True
        and value.get("from") == REDACTED_MASK
        and value.get("to") == REDACTED_MASK
    )


def redact_changes(changes: dict[str, Any] | None) -> dict[str, Any]:
    """Return a copy of `changes` with any registered sensitive keys masked."""
    if not changes:
        return {}
    if not isinstance(changes, dict):
        return changes

    sanitized: dict[str, Any] = {}
    for key, value in changes.items():
        if is_redacted(key):
            sanitized[key] = value if _is_already_redacted_marker(value) else redacted_diff_entry()
        elif isinstance(value, dict):
            sanitized[key] = redact_changes(value)
        else:
            sanitized[key] = value
    return sanitized


def find_unredacted_sensitive_keys(changes: Any) -> list[str]:
    """Return any registered sensitive keys holding unredacted data in `changes`."""
    found: list[str] = []
    if not isinstance(changes, dict):
        return found
    for key, value in changes.items():
        if is_redacted(key):
            if not _is_already_redacted_marker(value):
                found.append(key)
        elif isinstance(value, dict):
            found.extend(find_unredacted_sensitive_keys(value))
    return sorted(set(found))
