"""Contracts for the sample company (see `tenancy.sample`): running AMCs, a
lease, and one coming up for renewal so Deadlines has something to say."""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Any

from contracts.backend.models import Contract
from shared.events import Events, subscribe
from tenancy.sample import record_sample_activity

# title, counterparty, category, value, started days ago, runs days, auto renew
CONTRACTS = [
    (
        "O&M of Perungudi STP",
        "Chennai Metrowater",
        "service",
        "2220000",
        200,
        365,
        False,
    ),
    (
        "O&M of Irungattukottai CETP",
        "SIPCOT Industrial Park",
        "service",
        "1704000",
        120,
        365,
        True,
    ),
    (
        "Hosur WTP maintenance",
        "Hosur Municipal Corporation",
        "service",
        "1158000",
        340,
        365,
        False,
    ),
    (
        "Chemical supply rate contract",
        "Chemtreat Water Solutions",
        "supply",
        "480000",
        90,
        365,
        True,
    ),
    (
        "Stores godown lease, Ambattur",
        "K. Raghavan",
        "lease",
        "264000",
        300,
        330,
        False,
    ),
]


def register() -> None:
    subscribe(Events.SAMPLE_DATA_REQUESTED, seed_sample, critical=True)


def seed_sample(*, tenant, owner, today: datetime.date, **_: Any) -> None:
    for title, party, category, value, started, runs, renew in CONTRACTS:
        start = today - datetime.timedelta(days=started)
        contract, created = Contract.objects.get_or_create(
            tenant=tenant,
            title=title,
            defaults={
                "counterparty": party,
                "category": category,
                "status": "active",
                "value": Decimal(value),
                "currency": "INR",
                "start_date": start,
                "end_date": start + datetime.timedelta(days=runs),
                "auto_renew": renew,
                "renewal_notice_days": 45,
                "owner": owner,
            },
        )
        if created:
            record_sample_activity(
                action="contracts.contract.created",
                module="contracts",
                instance=contract,
                changes={"title": title, "counterparty": party},
            )
