"""T6 tests for Contracts renewal deadlines & tenant scoping."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from contracts.backend.models import ContractStatus
from contracts.backend.services.contract import ContractService
from deadlines.services import DeadlineService
from tenancy.models import Tenant

pytestmark = pytest.mark.django_db


def test_active_contracts_surface_in_deadlines_and_respect_tenant_isolation(tenant, owner):
    svc = ContractService()
    other = Tenant.objects.create(name="Other Org", slug="other-org")

    upcoming = svc.create(
        tenant=tenant,
        owner=owner,
        data={
            "title": "ISO Audit Retainer",
            "counterparty": "TUV India",
            "category": "service",
            "status": ContractStatus.ACTIVE,
            "end_date": date.today() + timedelta(days=10),
        },
    )
    overdue = svc.create(
        tenant=tenant,
        owner=owner,
        data={
            "title": "Expired AMC Pending Renewal",
            "counterparty": "PowerCo",
            "category": "maintenance",
            "status": ContractStatus.ACTIVE,
            "end_date": date.today() - timedelta(days=3),
        },
    )
    svc.create(
        tenant=tenant,
        owner=owner,
        data={
            "title": "Draft Contract",
            "counterparty": "DraftCo",
            "category": "other",
            "status": ContractStatus.DRAFT,
            "end_date": date.today() + timedelta(days=5),
        },
    )
    svc.create(
        tenant=other,
        owner=owner,
        data={
            "title": "Other Tenant Contract",
            "counterparty": "SecretCo",
            "category": "other",
            "status": ContractStatus.ACTIVE,
            "end_date": date.today() + timedelta(days=5),
        },
    )

    deadlines = DeadlineService().upcoming(user=owner, within_days=30)
    contract_deadlines = [d for d in deadlines if d["kind"] == "contract_expiry"]
    ids = {d["object_id"] for d in contract_deadlines}
    assert ids == {str(upcoming.id), str(overdue.id)}

    overdue_entry = next(d for d in contract_deadlines if d["object_id"] == str(overdue.id))
    assert overdue_entry["is_overdue"] is True
