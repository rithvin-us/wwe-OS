"""Structured before/after snapshot and diff helpers for audit logging."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from django.db import models

from audit.redaction import is_redacted, redacted_diff_entry


def serialize_value(value: Any) -> Any:
    """Convert model field values into JSON-safe primitives.

    Decimals, dates/datetimes/times, UUIDs, and related model instances are
    serialized to strings so comparisons and JSON storage are deterministic.
    """
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, models.Model):
        return str(value.pk) if value.pk is not None else None
    if isinstance(value, (list, tuple)):
        return [serialize_value(item) for item in value]
    if isinstance(value, dict):
        return {str(k): serialize_value(v) for k, v in value.items()}
    return str(value)


def _default_fields(instance: Any) -> list[str]:
    meta = getattr(instance, "_meta", None)
    if meta is None:
        return []
    return [
        field.name
        for field in meta.concrete_fields
        if field.name not in {"created_at", "updated_at"}
    ]


def snapshot(instance: Any, fields: Iterable[str] | None = None) -> dict[str, Any]:
    """Capture a serialized dict of `fields` from `instance` (model or mapping)."""
    if instance is None:
        return {}
    if isinstance(instance, dict):
        keys = list(fields) if fields is not None else list(instance.keys())
        return {str(key): serialize_value(instance.get(key)) for key in keys}

    selected = list(fields) if fields is not None else _default_fields(instance)
    meta = getattr(instance, "_meta", None)
    fk_names: set[str] = set()
    if meta is not None:
        fk_names = {
            f.name
            for f in meta.concrete_fields
            if getattr(f, "many_to_one", False) or getattr(f, "one_to_one", False)
        }

    result: dict[str, Any] = {}
    for field_name in selected:
        if field_name in fk_names:
            raw = getattr(instance, f"{field_name}_id", None)
        else:
            raw = getattr(instance, field_name, None)
        result[field_name] = serialize_value(raw)
    return result


def diff(
    before: dict[str, Any] | Any,
    after: dict[str, Any] | Any,
    *,
    fields: Iterable[str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Compute `{"field": {"from": x, "to": y}}` for changed fields only.

    Fields registered in `AUDIT_REDACTED_FIELDS` emit
    `{"from": "•••", "to": "•••", "redacted": true}` without raw values.
    """
    before_snap = before if isinstance(before, dict) else snapshot(before, fields)
    after_snap = after if isinstance(after, dict) else snapshot(after, fields)

    if fields is not None:
        keys = list(fields)
    else:
        keys = list(dict.fromkeys([*before_snap.keys(), *after_snap.keys()]))

    changes: dict[str, dict[str, Any]] = {}
    for key in keys:
        old_val = serialize_value(before_snap.get(key))
        new_val = serialize_value(after_snap.get(key))
        if old_val == new_val:
            continue
        if is_redacted(key):
            changes[key] = redacted_diff_entry()
        else:
            changes[key] = {"from": old_val, "to": new_val}
    return changes
