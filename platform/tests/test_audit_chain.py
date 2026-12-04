"""Tests for A5 tamper-evident hash chain and A7 filtered audit CSV/XLSX export."""

from __future__ import annotations

import pytest
from audit.chain import verify_all_chains, verify_tenant_chain
from audit.models import AuditLog
from audit.services import AuditService
from django.core.management import call_command
from django.core.management.base import CommandError
from notifications.models import Notification
from permissions.models import Permission
from roles.models import Role
from roles.services import RoleService
from rest_framework.test import APIClient
from tenancy.models import Tenant
from users.models import User


@pytest.mark.django_db
def test_audit_hash_chain_links_and_detects_sql_tampering():
    tenant = Tenant.objects.create(name="Chain Co", slug="chain-co")
    svc = AuditService()

    e1 = svc.record(
        action="purchase.bill.ingested",
        module="purchase",
        object_type="PurchaseBill",
        object_id="b1",
        changes={"amount": 100},
        tenant=tenant,
    )
    e2 = svc.record(
        action="purchase.bill.approved",
        module="purchase",
        object_type="PurchaseBill",
        object_id="b1",
        changes={"approval_status": {"from": "pending", "to": "approved"}},
        tenant=tenant,
    )

    assert e1.chain_seq == 1
    assert e1.prev_hash == ""
    assert len(e1.entry_hash) == 64
    assert e2.chain_seq == 2
    assert e2.prev_hash == e1.entry_hash
    assert len(e2.entry_hash) == 64

    ok, checked, errors = verify_tenant_chain(tenant.id)
    assert ok is True
    assert checked == 2
    assert errors == []

    # Archiving is permitted and does not break the chain hash
    e1.archive()
    ok_arch, _, errors_arch = verify_tenant_chain(tenant.id)
    assert ok_arch is True
    assert errors_arch == []

    summary_ok = verify_all_chains()
    assert summary_ok["ok"] is True
    assert summary_ok["entries_checked"] >= 2

    # Out-of-band SQL mutation simulates tampering on e1 -> chain breaks
    AuditLog.objects.filter(pk=e1.pk).update(changes={"amount": 999999})
    ok_after, _, errors_after = verify_tenant_chain(tenant.id)
    assert ok_after is False
    assert errors_after

    owner_role = Role.objects.create(tenant=tenant, name="Owner", slug="owner")
    owner = User.objects.create_user(
        username="chain_owner", email="chain_owner@example.com", password="pw", tenant=tenant
    )
    RoleService().assign_role(user=owner, role=owner_role)

    with pytest.raises(CommandError):
        call_command("audit_verify_chain", "--alert")

    assert Notification.objects.filter(
        recipient=owner, title="Audit chain verification failed"
    ).exists()


@pytest.mark.django_db
def test_audit_export_csv_and_xlsx():
    tenant = Tenant.objects.create(name="Export Co", slug="export-co")
    user = User.objects.create_user(
        username="auditor", email="auditor@example.com", password="pw", tenant=tenant
    )
    role = Role.objects.create(tenant=tenant, name="Auditor", slug="auditor")
    perm, _ = Permission.objects.get_or_create(code="audit.view", defaults={"module": "audit"})
    role.permissions.set([perm])
    RoleService().assign_role(user=user, role=role)

    AuditService().record(
        action="hr.employee.updated",
        module="hr",
        object_type="Employee",
        object_id="emp-1",
        changes={"department": {"from": "Ops", "to": "Finance"}},
        actor=user,
        tenant=tenant,
    )

    client = APIClient()
    client.force_authenticate(user=user)

    csv_resp = client.get("/api/v1/audit/export/?export_format=csv&module=hr")
    assert csv_resp.status_code == 200
    assert csv_resp["Content-Type"].startswith("text/csv")
    assert b"hr.employee.updated" in csv_resp.content

    xlsx_resp = client.get("/api/v1/audit/export/?export_format=xlsx&module=hr")
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml" in xlsx_resp["Content-Type"]
    assert len(xlsx_resp.content) > 100
