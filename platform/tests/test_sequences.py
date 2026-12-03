"""Platform number sequences: gap-free, never repeated, per tenant and key."""

from __future__ import annotations

from datetime import date

import pytest
from django.db import transaction
from sequences.models import Sequence
from sequences.services import SequenceService, financial_year_for

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 4, 1), "2026-27"),
        (date(2026, 3, 31), "2025-26"),
        (date(2099, 12, 31), "2099-00"),
    ],
)
def test_financial_year_starts_in_april(day, expected):
    assert financial_year_for(day) == expected


def test_reserve_is_consecutive(tenant):
    service = SequenceService()
    assert [service.reserve(tenant=tenant, key="t/a") for _ in range(3)] == [1, 2, 3]


def test_peek_reserves_nothing(tenant):
    service = SequenceService()
    assert service.peek(tenant=tenant, key="t/a") == 1
    assert service.reserve(tenant=tenant, key="t/a") == 1
    assert service.peek(tenant=tenant, key="t/a") == 2


def test_keys_and_tenants_are_independent(tenant, other_tenant):
    service = SequenceService()
    service.reserve(tenant=tenant, key="t/a")
    service.reserve(tenant=tenant, key="t/a")
    assert service.reserve(tenant=tenant, key="t/b") == 1
    assert service.reserve(tenant=other_tenant, key="t/a") == 1


def test_the_floor_wins_over_the_counter(tenant):
    service = SequenceService()
    service.reserve(tenant=tenant, key="t/a")
    assert service.peek(tenant=tenant, key="t/a", floor=40) == 41
    assert service.reserve(tenant=tenant, key="t/a", floor=40) == 41


def test_reconcile_only_moves_forward(tenant):
    service = SequenceService()
    assert service.reconcile(tenant=tenant, key="t/a", value=10) == 10
    assert service.reconcile(tenant=tenant, key="t/a", value=4) == 10
    assert service.reserve(tenant=tenant, key="t/a") == 11


def test_a_rolled_back_reservation_gives_the_number_back(tenant):
    service = SequenceService()
    with pytest.raises(RuntimeError), transaction.atomic():
        service.reserve(tenant=tenant, key="t/a")
        raise RuntimeError("document failed to save")
    assert service.reserve(tenant=tenant, key="t/a") == 1


def test_reset_clears_only_the_prefix(tenant):
    service = SequenceService()
    service.reserve(tenant=tenant, key="finance.invoice/2026-27")
    service.reserve(tenant=tenant, key="assets.dc/2026-27")
    service.reset(key_prefix="finance.invoice/", tenant=tenant)
    assert list(Sequence.all_objects.values_list("key", flat=True)) == ["assets.dc/2026-27"]
