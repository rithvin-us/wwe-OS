"""Finance follows the platform's fail-closed tenant rule (shared.views):
a user without a tenant must never see another tenant's customers or bills."""

from __future__ import annotations

from roles.models import Role
from roles.services import RoleService

BASE = "/api/v1/finance"


def _ids(response):
    body = response.json()
    rows = body.get("data", body)
    if isinstance(rows, dict):
        rows = rows.get("results", rows.get("items", []))
    return {str(row["id"]) for row in rows}


def test_a_user_without_a_tenant_sees_no_customers(make_user, auth_client, customer):
    stray = make_user("stray@nowhere.test", "stray", tenant=None)
    RoleService().assign_role(user=stray, role=Role.objects.get(slug="owner"))

    response = auth_client(stray).get(f"{BASE}/customers/")

    assert response.status_code in (200, 403)
    if response.status_code == 200:
        assert str(customer.id) not in _ids(response)


def test_the_tenant_owner_still_sees_their_customers(owner, auth_client, customer):
    response = auth_client(owner).get(f"{BASE}/customers/")

    assert response.status_code == 200
    assert str(customer.id) in _ids(response)
