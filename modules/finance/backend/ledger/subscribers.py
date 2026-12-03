"""Every new company starts with the default chart of accounts."""

from __future__ import annotations

from shared.events import Events, subscribe


def _seed_chart(event: str, instance=None, **_payload) -> None:
    from finance.backend.ledger.services import seed_chart_of_accounts

    if instance is not None:
        seed_chart_of_accounts(instance)


def register() -> None:
    subscribe(Events.TENANT_CREATED, _seed_chart)
