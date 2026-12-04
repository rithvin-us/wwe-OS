"""Z4: Parametrized tenant-isolation matrix across every business module."""

from __future__ import annotations

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

pytestmark = pytest.mark.django_db


def _create_record_in_tenant_a(client_a, tenant_a) -> list[tuple[str, str, dict | None]]:
    """Create one record per module endpoint in tenant A."""
    cases: list[tuple[str, str, dict | None]] = []

    emp = client_a.post(
        "/api/v1/hr/employees/",
        {
            "employee_code": "ISO-1",
            "employee_name": "Tenant A Emp",
            "date_of_joining": "2026-01-01",
        },
        format="json",
    )
    assert emp.status_code == 201
    cases.append(
        (
            "/api/v1/hr/employees/",
            f"/api/v1/hr/employees/{emp.json()['data']['id']}/",
            {"department": "Ops"},
        )
    )

    vendor = client_a.post(
        "/api/v1/purchase/vendors/",
        {"name": "Tenant A Vendor"},
        format="json",
    )
    assert vendor.status_code == 201
    cases.append(
        (
            "/api/v1/purchase/vendors/",
            f"/api/v1/purchase/vendors/{vendor.json()['data']['id']}/",
            {"notes": "x"},
        )
    )

    bill = client_a.post(
        "/api/v1/purchase/bills/upload/",
        {"file": SimpleUploadedFile("a.pdf", b"%PDF-1.4\n", content_type="application/pdf")},
        format="multipart",
    )
    assert bill.status_code == 201
    cases.append(
        (
            "/api/v1/purchase/bills/",
            f"/api/v1/purchase/bills/{bill.json()['data']['id']}/",
            None,
        )
    )

    cust = client_a.post(
        "/api/v1/finance/customers/",
        {"name": "Tenant A Customer"},
        format="json",
    )
    assert cust.status_code == 201
    cust_id = cust.json()["data"]["id"]
    cases.append(
        (
            "/api/v1/finance/customers/",
            f"/api/v1/finance/customers/{cust_id}/",
            {"address": "x"},
        )
    )

    inv = client_a.post(
        "/api/v1/finance/invoices/",
        {
            "invoice_type": "sales",
            "invoice_date": "2026-04-10",
            "customer_id": cust_id,
            "lines": [{"description": "Pump", "quantity": 1, "rate": "500.00"}],
        },
        format="json",
    )
    assert inv.status_code == 201
    cases.append(
        (
            "/api/v1/finance/invoices/",
            f"/api/v1/finance/invoices/{inv.json()['data']['id']}/",
            None,
        )
    )

    doc = client_a.post(
        "/api/v1/documents/documents/",
        {
            "file": SimpleUploadedFile("doc.pdf", b"%PDF-1.4\n", content_type="application/pdf"),
            "title": "Tenant A Doc",
            "summarize": False,
        },
        format="multipart",
    )
    assert doc.status_code == 201
    cases.append(
        (
            "/api/v1/documents/documents/",
            f"/api/v1/documents/documents/{doc.json()['data']['id']}/",
            {"title": "Hacked"},
        )
    )

    ctr = client_a.post(
        "/api/v1/contracts/contracts/",
        {"title": "Tenant A Contract", "counterparty": "X"},
        format="json",
    )
    assert ctr.status_code == 201
    cases.append(
        (
            "/api/v1/contracts/contracts/",
            f"/api/v1/contracts/contracts/{ctr.json()['data']['id']}/",
            {"notes": "Hacked"},
        )
    )

    item = client_a.post(
        "/api/v1/inventory/items/",
        {"name": "Tenant A Item", "sku": "ISO-SKU-1"},
        format="json",
    )
    assert item.status_code == 201
    cases.append(
        (
            "/api/v1/inventory/items/",
            f"/api/v1/inventory/items/{item.json()['data']['id']}/",
            {"location": "Hacked"},
        )
    )

    asset = client_a.post(
        "/api/v1/assets/assets/",
        {"name": "Tenant A Asset", "asset_tag": "ISO-AST-1"},
        format="json",
    )
    assert asset.status_code == 201
    cases.append(
        (
            "/api/v1/assets/assets/",
            f"/api/v1/assets/assets/{asset.json()['data']['id']}/",
            {"location": "Hacked"},
        )
    )

    site = client_a.post(
        "/api/v1/assets/sites/",
        {"name": "Tenant A Site", "code": "SITE-A"},
        format="json",
    )
    assert site.status_code == 201
    cases.append(
        (
            "/api/v1/assets/sites/",
            f"/api/v1/assets/sites/{site.json()['data']['id']}/",
            {"address": "Hacked"},
        )
    )

    return cases


def test_tenant_b_cannot_list_retrieve_update_or_delete_tenant_a_records(
    make_user, tenant, other_tenant, owner_role, grant, auth_client
):
    owner_a = make_user(email="ownera@acme.test", username="ownera", tenant=tenant)
    grant(owner_a, owner_role)
    client_a = auth_client(owner_a)

    owner_b = make_user(email="ownerb@globex.test", username="ownerb", tenant=other_tenant)
    grant(owner_b, owner_role)
    client_b = auth_client(owner_b)

    cases = _create_record_in_tenant_a(client_a, tenant)
    assert len(cases) == 10

    for list_url, detail_url, patch_payload in cases:
        # List returns no tenant A items
        listed = client_b.get(list_url)
        assert listed.status_code == 200, f"{list_url} returned {listed.status_code}"
        assert listed.json()["data"] == [], f"{list_url} leaked tenant A rows to tenant B"

        # Retrieve returns 404
        retrieved = client_b.get(detail_url)
        assert retrieved.status_code == 404, f"GET {detail_url} returned {retrieved.status_code}"

        # Patch returns 404 (or 405 if read-only)
        if patch_payload is not None:
            patched = client_b.patch(detail_url, patch_payload, format="json")
            assert patched.status_code == 404, f"PATCH {detail_url} returned {patched.status_code}"

        # Delete returns 404 (unless endpoint disables DELETE -> 405)
        deleted = client_b.delete(detail_url)
        assert deleted.status_code in (404, 405), (
            f"DELETE {detail_url} returned {deleted.status_code}"
        )
