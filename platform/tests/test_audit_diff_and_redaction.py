"""Tests for audit structured diffs (A1) and sensitive-field redaction (A2)."""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from io import StringIO

import pytest
from audit.diff import diff, snapshot
from audit.models import AuditLog
from audit.redaction import REDACTED_MASK, register_redacted_fields
from audit.services import AuditService
from django.core.management import call_command

pytestmark = pytest.mark.django_db


def test_diff_handles_scalar_decimal_date_fk_and_none(make_user, tenant):
    uid_a = uuid.uuid4()
    uid_b = uuid.uuid4()
    user_a = make_user(email="a@acme.test", username="ua", tenant=tenant)

    before = {
        "name": "Alpha",
        "amount": Decimal("100.50"),
        "due_date": date(2026, 12, 1),
        "ts": datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc),
        "ref": uid_a,
        "owner": user_a,
        "notes": None,
        "unchanged": "same",
    }
    after = {
        "name": "Beta",
        "amount": Decimal("125.00"),
        "due_date": date(2026, 12, 15),
        "ts": datetime(2026, 12, 2, 10, 30, tzinfo=timezone.utc),
        "ref": uid_b,
        "owner": None,
        "notes": "Added note",
        "unchanged": "same",
    }

    result = diff(before, after)
    assert "unchanged" not in result
    assert result["name"] == {"from": "Alpha", "to": "Beta"}
    assert result["amount"] == {"from": "100.50", "to": "125.00"}
    assert result["due_date"] == {"from": "2026-12-01", "to": "2026-12-15"}
    assert result["ts"] == {"from": "2026-12-01T09:00:00+00:00", "to": "2026-12-02T10:30:00+00:00"}
    assert result["ref"] == {"from": str(uid_a), "to": str(uid_b)}
    assert result["owner"] == {"from": str(user_a.pk), "to": None}
    assert result["notes"] == {"from": None, "to": "Added note"}


def test_snapshot_reads_model_fields_and_fk_id(make_user, tenant):
    user = make_user(email="snap@acme.test", username="snap", tenant=tenant)
    snap = snapshot(user, ["username", "tenant"])
    assert snap["username"] == "snap"
    assert snap["tenant"] == str(tenant.id)


def test_redaction_masks_registered_fields_in_diff_and_direct_changes():
    register_redacted_fields(["custom_secret"])
    result = diff(
        {"salary": Decimal("40000"), "custom_secret": "abc", "designation": "Op"},
        {"salary": Decimal("45000"), "custom_secret": "xyz", "designation": "Lead"},
    )
    assert result["salary"] == {"from": REDACTED_MASK, "to": REDACTED_MASK, "redacted": True}
    assert result["custom_secret"] == {"from": REDACTED_MASK, "to": REDACTED_MASK, "redacted": True}
    assert result["designation"] == {"from": "Op", "to": "Lead"}


def test_employee_update_never_stores_raw_salary_or_bank_account(tenant):
    from hr.backend.services.employee import EmployeeService
    from shared import context

    with context.tenant_context(tenant):
        emp = EmployeeService().create(
            {
                "employee_code": "E-REDACT-1",
                "employee_name": "Ramesh",
                "date_of_joining": date(2026, 1, 1),
                "salary": 25000.0,
                "bank_account": "111122223333",
            }
        )
        EmployeeService().update(
            emp,
            {"salary": 32500.0, "bank_account": "999988887777", "designation": "Senior Operator"},
        )

    entry = AuditLog.objects.filter(
        action="hr.employee.updated", object_type="Employee", object_id=str(emp.pk)
    ).latest("created_at")

    serialized = json.dumps(entry.changes)
    assert "32500" not in serialized
    assert "25000" not in serialized
    assert "999988887777" not in serialized
    assert "111122223333" not in serialized
    assert entry.changes["salary"]["redacted"] is True
    assert entry.changes["bank_account"]["redacted"] is True


def test_audit_scan_sensitive_reports_legacy_unredacted_rows_without_mutating(tenant):
    row = AuditLog.objects.create(
        tenant=tenant,
        action="hr.employee.updated",
        module="hr",
        object_type="Employee",
        object_id="emp-1",
        changes={"salary": 42000, "bank_account": "12345678"},
    )
    AuditService().record(
        action="hr.employee.updated",
        module="hr",
        object_type="Employee",
        object_id="emp-2",
        changes={"salary": 45000},
        tenant=tenant,
    )

    out = StringIO()
    call_command("audit_scan_sensitive", "--json", stdout=out)
    report = json.loads(out.getvalue())

    assert report["count"] == 1
    assert report["findings"][0]["id"] == str(row.id)
    assert report["findings"][0]["sensitive_keys"] == ["bank_account", "salary"]
    assert "42000" not in out.getvalue()
    row.refresh_from_db()
    assert row.changes["salary"] == 42000
