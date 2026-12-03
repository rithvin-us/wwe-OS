"""Bill lists load tags in one query; the timeline resolves many vendor names
in one request."""

from __future__ import annotations

import datetime

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from tagging.services import TagService

from purchase.backend.models import BillStatus, PurchaseBill, Vendor
from purchase.backend.serializers.purchase_bill import PurchaseBillSerializer

BASE = "/api/v1/purchase/bills"


def _bill(tenant, n, vendor=None):
    return PurchaseBill.objects.create(
        tenant=tenant,
        vendor=vendor,
        seller_name=f"Seller {n}",
        purchase_date=datetime.date(2026, 7, 20),
        total_rate="100.00",
        currency="INR",
        status=BillStatus.PROCESSED,
        payment_status="unpaid",
        confidence_score=0.9,
    )


@pytest.fixture
def bills(db, tenant):
    created = [_bill(tenant, n) for n in range(6)]
    tags = TagService()
    for bill in created[:3]:
        tags.set_tags_for_object(
            tenant=tenant,
            module="purchase",
            object_type="PurchaseBill",
            object_id=str(bill.id),
            tag_names=["Site A", "Urgent"],
        )
    return created


def test_a_bill_list_loads_tags_in_one_query(bills):
    queryset = PurchaseBill.objects.filter(id__in=[b.id for b in bills]).select_related("vendor")

    with CaptureQueriesContext(connection) as captured:
        data = PurchaseBillSerializer(queryset, many=True).data

    # One query for the bills, one for every bill's tags.
    assert len(captured.captured_queries) == 2
    tagged = {row["id"]: [t["name"] for t in row["tags"]] for row in data}
    assert sorted(tagged[str(bills[0].id)]) == ["Site A", "Urgent"]
    assert tagged[str(bills[5].id)] == []


def test_a_single_bill_still_has_its_tags(bills):
    data = PurchaseBillSerializer(bills[0]).data
    assert sorted(t["name"] for t in data["tags"]) == ["Site A", "Urgent"]


def test_vendor_names_resolves_many_bills_at_once(auth_client, owner, tenant):
    vendor = Vendor.objects.create(tenant=tenant, name="Acme Pipes")
    with_vendor = _bill(tenant, 1, vendor=vendor)
    without_vendor = _bill(tenant, 2)

    response = auth_client(owner).get(
        f"{BASE}/vendor-names/", {"ids": f"{with_vendor.id},{without_vendor.id},not-a-uuid"}
    )

    assert response.status_code == 200
    assert response.json()["data"] == {
        str(with_vendor.id): "Acme Pipes",
        str(without_vendor.id): "Seller 2",
    }


def test_vendor_names_caps_the_batch(auth_client, owner):
    import uuid

    ids = ",".join(str(uuid.uuid4()) for _ in range(201))
    response = auth_client(owner).get(f"{BASE}/vendor-names/", {"ids": ids})
    assert response.status_code == 422
