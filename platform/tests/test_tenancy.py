from __future__ import annotations

import pytest

pytestmark = pytest.mark.django_db


def test_users_are_isolated_per_tenant(
    make_user, tenant, other_tenant, auth_client, grant, owner_role
):
    owner = make_user(email="owner@acme.test", username="owner_a", tenant=tenant)
    grant(owner, owner_role)
    make_user(email="peer@acme.test", username="peer_a", tenant=tenant)
    make_user(email="outsider@globex.test", username="outsider_b", tenant=other_tenant)

    resp = auth_client(owner).get("/api/v1/users/")
    assert resp.status_code == 200
    emails = {row["email"] for row in resp.json()["data"]}
    assert "peer@acme.test" in emails
    assert "outsider@globex.test" not in emails


def test_company_profile_is_scoped_to_caller_tenant(
    make_user, tenant, auth_client, grant, owner_role
):
    owner = make_user(tenant=tenant)
    grant(owner, owner_role)
    resp = auth_client(owner).get("/api/v1/tenancy/company-profile/")
    assert resp.status_code == 200
    assert resp.json()["data"]["tenant"] == str(tenant.id)


def test_tenantless_non_superuser_cannot_read_other_tenants(
    make_user, tenant, make_role, grant, auth_client
):
    from contracts.backend.models import Contract

    Contract.objects.create(tenant=tenant, title="Secret Tenant Contract")
    role = make_role(tenant, "contracts-reader", ["contracts.read", "storage.read", "assets.read"])
    tenantless = make_user(email="notenant@acme.test", username="notenant", tenant=None)
    grant(tenantless, role)
    client = auth_client(tenantless)

    for path in (
        "/api/v1/contracts/contracts/",
        "/api/v1/assets/sites/",
        "/api/v1/assets/dcs/",
        "/api/v1/storage/files/",
    ):
        resp = client.get(path)
        assert resp.status_code == 200
        assert resp.json()["data"] == []
