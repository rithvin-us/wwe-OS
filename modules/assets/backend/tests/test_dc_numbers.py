"""Delivery challan numbers are unique per company, and a challan is never
filed under a guessed company."""

from __future__ import annotations

import pytest
from assets.backend.models.dc import DeliveryChallan
from assets.backend.services.dc import DeliveryChallanService
from django.db import IntegrityError
from rest_framework.exceptions import ValidationError
from shared.exceptions import ConflictError
from storage.services import StorageService


def _stored(tenant):
    return StorageService().store(
        data=b"%PDF-1.4",
        filename="dc.pdf",
        content_type="application/pdf",
        module="assets",
        tenant=tenant,
    )


def _generate(tenant, number):
    return DeliveryChallanService().generate_dc(
        tenant=tenant,
        actor=None,
        site_id="",
        dc_type="non_returnable",
        dc_number=number,
        date="2026-07-20",
        items=[],
    )


def test_a_used_dc_number_is_rejected_before_anything_is_rendered(tenant):
    DeliveryChallan.objects.create(tenant=tenant, dc_number="DC/26/001", file=_stored(tenant))

    with pytest.raises(ConflictError):
        _generate(tenant, "DC/26/001")


def test_the_same_number_is_fine_in_another_company(tenant, other_tenant):
    DeliveryChallan.objects.create(tenant=tenant, dc_number="DC/26/001", file=_stored(tenant))
    DeliveryChallan.objects.create(
        tenant=other_tenant, dc_number="DC/26/001", file=_stored(other_tenant)
    )


def test_the_database_refuses_a_duplicate_number(tenant):
    DeliveryChallan.objects.create(tenant=tenant, dc_number="DC/26/001", file=_stored(tenant))
    with pytest.raises(IntegrityError):
        DeliveryChallan.objects.create(tenant=tenant, dc_number="DC/26/001", file=_stored(tenant))


def test_no_tenant_means_no_challan(db):
    with pytest.raises(ValidationError):
        _generate(None, "DC/26/002")
