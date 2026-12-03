"""The event bus: ordinary subscribers never break a publisher; critical
subscribers are part of the publisher's transaction."""

from __future__ import annotations

import pytest
from django.db import transaction
from shared.events import (
    EventOutsideTransactionError,
    has_critical_subscribers,
    publish,
    subscribe,
    unsubscribe,
)
from tenancy.models import Tenant

EVENT = "test.events.happened"


@pytest.fixture
def handlers():
    registered: list = []

    def add(handler, *, critical=False):
        subscribe(EVENT, handler, critical=critical)
        registered.append(handler)
        return handler

    yield add
    for handler in registered:
        unsubscribe(EVENT, handler)


def test_an_ordinary_subscriber_failure_is_swallowed(handlers):
    seen = []

    def broken(**_):
        raise RuntimeError("boom")

    handlers(broken)
    handlers(lambda **payload: seen.append(payload["value"]))

    publish(EVENT, value=1)

    assert seen == [1]


def test_critical_subscribers_run_before_ordinary_ones(handlers, db):
    order = []
    handlers(lambda **_: order.append("ordinary"))
    handlers(lambda **_: order.append("critical"), critical=True)

    with transaction.atomic():
        publish(EVENT)

    assert order == ["critical", "ordinary"]


def test_a_critical_subscriber_failure_rolls_back_the_publisher(handlers, db):
    def broken(**_):
        raise ValueError("posting failed")

    handlers(broken, critical=True)

    with pytest.raises(ValueError, match="posting failed"), transaction.atomic():
        Tenant.objects.create(name="Rolled back", slug="rolled-back")
        publish(EVENT)

    assert not Tenant.objects.filter(slug="rolled-back").exists()


def test_a_critical_subscriber_failure_stops_ordinary_side_effects(handlers, db):
    seen = []

    def broken(**_):
        raise ValueError("posting failed")

    handlers(broken, critical=True)
    handlers(lambda **_: seen.append("ordinary"))

    with pytest.raises(ValueError), transaction.atomic():
        publish(EVENT)

    assert seen == []


def test_critical_subscribers_demand_a_transaction(handlers, db):
    handlers(lambda **_: None, critical=True)

    with pytest.raises(EventOutsideTransactionError):
        publish(EVENT)


def test_an_event_without_critical_subscribers_needs_no_transaction(handlers):
    seen = []
    handlers(lambda **_: seen.append(True))

    publish(EVENT)

    assert seen == [True]
    assert not has_critical_subscribers(EVENT)


def test_a_failed_ordinary_write_does_not_poison_the_transaction(handlers, db):
    Tenant.objects.create(name="Taken", slug="taken")

    def duplicate(**_):
        Tenant.objects.create(name="Taken again", slug="taken")  # IntegrityError

    handlers(duplicate)

    with transaction.atomic():
        publish(EVENT)
        # Without a savepoint around the subscriber, PostgreSQL would refuse
        # every further query in this transaction.
        Tenant.objects.create(name="After", slug="after")

    assert Tenant.objects.filter(slug="after").exists()


def test_a_handler_cannot_be_both_kinds(handlers):
    def handler(**_):
        return None

    handlers(handler)
    with pytest.raises(ValueError):
        subscribe(EVENT, handler, critical=True)
