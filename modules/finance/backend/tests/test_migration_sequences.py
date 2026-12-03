"""Finance data migrations: invoice counters move to platform sequences
(0005) and existing companies get the chart of accounts (0006)."""

from __future__ import annotations

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

BEFORE = [("finance", "0004_invoice_source_invoice_source_file_and_more")]
AFTER = [("finance", "0005_move_invoice_counter_to_sequences")]


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return executor.loader.project_state(targets).apps


@pytest.mark.django_db(transaction=True)
def test_counters_move_to_sequences_and_back():
    apps = _migrate(BEFORE)
    Tenant = apps.get_model("tenancy", "Tenant")
    Old = apps.get_model("finance", "InvoiceNumberSequence")
    tenant = Tenant.objects.create(name="Acme", slug="acme")
    Old.objects.create(tenant=tenant, financial_year="2026-27", last_number=57)

    apps = _migrate(AFTER)
    Sequence = apps.get_model("sequences", "Sequence")
    assert list(Sequence.objects.values_list("key", "last_number")) == [
        ("finance.invoice/2026-27", 57)
    ]

    apps = _migrate(BEFORE)
    Old = apps.get_model("finance", "InvoiceNumberSequence")
    assert list(Old.objects.values_list("financial_year", "last_number")) == [("2026-27", 57)]

    # Leave the database fully migrated for the tests that follow.
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


@pytest.mark.django_db(transaction=True)
def test_ledger_migration_seeds_existing_companies():
    from finance.backend.ledger.chart import DEFAULT_CHART

    apps = _migrate(AFTER)
    Tenant = apps.get_model("tenancy", "Tenant")
    Tenant.objects.create(name="Existing", slug="existing")

    apps = _migrate([("finance", "0006_ledger")])
    Account = apps.get_model("finance", "Account")
    assert Account.objects.count() == len(DEFAULT_CHART)

    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())
