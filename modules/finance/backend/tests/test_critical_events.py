"""Invoice events are published inside the transaction that changed the
register, so a critical subscriber (a ledger posting) commits or rolls back
with the invoice. See ADR-0003."""

from __future__ import annotations

from datetime import date

import pytest
from finance.backend.events.registry import (
    INVOICE_CANCELLED,
    INVOICE_DELETED,
    INVOICE_GENERATED,
    INVOICE_IMPORTED,
    INVOICE_UPDATED,
)
from finance.backend.models.invoice import Invoice, InvoiceStatus, InvoiceType
from finance.backend.services.invoice import InvoiceService
from shared.events import subscribe, unsubscribe

pytestmark = pytest.mark.django_db

EVENTS = (INVOICE_GENERATED, INVOICE_UPDATED, INVOICE_CANCELLED, INVOICE_DELETED, INVOICE_IMPORTED)


@pytest.fixture
def critical():
    """Subscribes `handler` as critical to every invoice event."""
    registered = []

    def add(handler):
        for event in EVENTS:
            subscribe(event, handler, critical=True)
        registered.append(handler)

    yield add
    for handler in registered:
        for event in EVENTS:
            unsubscribe(event, handler)


def _kwargs(tenant, customer, line_items):
    return {
        "tenant": tenant,
        "invoice_type": InvoiceType.SALES,
        "invoice_date": date(2026, 7, 26),
        "customer": customer,
        "lines": line_items(),
    }


def test_every_invoice_event_reaches_critical_subscribers(critical, tenant, customer, line_items):
    seen = []
    critical(lambda event, **_: seen.append(event))
    service = InvoiceService()

    invoice = service.generate(**_kwargs(tenant, customer, line_items))
    corrected = _kwargs(tenant, customer, line_items)
    del corrected["tenant"]
    service.update(invoice=invoice, **corrected)
    service.cancel(invoice=invoice, reason="Raised twice")
    fresh = service.generate(**_kwargs(tenant, customer, line_items))
    service.delete(invoice=fresh)
    service.import_historical(number="G/M/90/2026-27", **_kwargs(tenant, customer, line_items))

    assert seen == [
        INVOICE_GENERATED,
        INVOICE_UPDATED,
        INVOICE_CANCELLED,
        INVOICE_GENERATED,
        INVOICE_DELETED,
        INVOICE_IMPORTED,
    ]


def test_a_failed_posting_rolls_back_the_invoice(critical, tenant, customer, line_items):
    def broken(**_):
        raise RuntimeError("ledger refused the posting")

    critical(broken)

    with pytest.raises(RuntimeError):
        InvoiceService().generate(**_kwargs(tenant, customer, line_items))

    assert not Invoice.all_objects.filter(tenant=tenant).exists()


def test_a_failed_posting_keeps_the_invoice_issued(critical, tenant, customer, line_items):
    invoice = InvoiceService().generate(**_kwargs(tenant, customer, line_items))

    def broken(**_):
        raise RuntimeError("ledger refused the reversal")

    critical(broken)
    with pytest.raises(RuntimeError):
        InvoiceService().cancel(invoice=invoice, reason="Wrong customer")

    invoice.refresh_from_db()
    assert invoice.status == InvoiceStatus.ISSUED
