"""The Settings "Sample data" switch: a separate sample company, seeded by
every module, that the real company never sees."""

from __future__ import annotations

import pytest
from tenancy.models import Tenant

pytestmark = pytest.mark.django_db


@pytest.fixture
def operator(make_user, tenant, grant, owner_role):
    user = make_user(tenant=tenant)
    grant(user, owner_role)
    return user


def _enter(auth_client, user):
    resp = auth_client(user).post("/api/v1/tenancy/sample/")
    assert resp.status_code == 200, resp.content
    return resp.json()["data"]


def test_sample_company_is_seeded_by_every_module(operator, tenant, auth_client):
    from assets.backend.models import DeliveryChallan
    from audit.models import AuditLog
    from contracts.backend.models import Contract
    from documents.backend.models import Document
    from finance.backend.models.invoice import Invoice
    from hr.backend.models import Employee, Payroll
    from purchase.backend.models import PurchaseBill

    tokens = _enter(auth_client, operator)
    assert tokens["access"] and tokens["refresh"]

    sample = Tenant.all_objects.get(slug=f"{tenant.slug}-sample")
    for model in (Employee, Payroll, PurchaseBill, Invoice, DeliveryChallan, Document, Contract):
        assert model.all_objects.filter(tenant=sample).exists(), model.__name__
        assert not model.all_objects.filter(tenant=tenant).exists(), model.__name__

    # The timeline has the sample company's activity, and only its own.
    assert AuditLog.all_objects.filter(tenant=sample, module="finance").exists()


def test_sample_company_is_reused_and_not_reseeded(operator, auth_client):
    from finance.backend.models.invoice import Invoice

    _enter(auth_client, operator)
    count = Invoice.all_objects.count()
    _enter(auth_client, operator)
    assert Invoice.all_objects.count() == count
    assert Tenant.all_objects.filter(slug__endswith="-sample").count() == 1


def test_company_lookups_never_find_the_sample(operator, tenant, auth_client):
    from tenancy.services import TenancyService

    _enter(auth_client, operator)
    assert list(Tenant.objects.all()) == [tenant]
    assert TenancyService().resolve_existing_default_tenant() == tenant


def test_sample_user_cannot_sign_in_or_nest(operator, auth_client):
    from users.models import User

    _enter(auth_client, operator)
    sample_user = User.objects.get(email__startswith="sample+")
    assert not sample_user.has_usable_password()
    resp = auth_client(sample_user).post("/api/v1/tenancy/sample/")
    assert resp.status_code == 422
