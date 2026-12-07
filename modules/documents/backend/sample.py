"""Documents for the sample company (see `tenancy.sample`)."""

from __future__ import annotations

import datetime
from typing import Any

from documents.backend.models import Document
from shared.events import Events, subscribe
from tenancy.sample import record_sample_activity, store_sample_pdf

# title, category, summary
DOCUMENTS = [
    (
        "Pollution Control Board consent to operate, Perungudi STP",
        "policy",
        "Consent valid to March 2028; quarterly effluent reports due to the district office.",
    ),
    (
        "Purchase order SIPCOT/CETP/2026/114",
        "po",
        "O&M of the Irungattukottai CETP for twelve months at Rs 1,42,000 a month plus GST.",
    ),
    (
        "Monthly plant performance report",
        "report",
        "Average outlet BOD 12 mg/L against a 20 mg/L limit; two pump trips, both cleared.",
    ),
    (
        "Safety audit findings, Hosur WTP",
        "report",
        "Three open findings: chlorine room ventilation, missing guard on pump 2, first-aid kit.",
    ),
    (
        "Letter from Chennai Metrowater on revised sampling schedule",
        "correspondence",
        "Sampling moves from weekly to twice weekly from next month; no change in rates.",
    ),
]


def register() -> None:
    subscribe(Events.SAMPLE_DATA_REQUESTED, seed_sample, critical=True)


def seed_sample(*, tenant, owner, today: datetime.date, **_: Any) -> None:
    for title, category, summary in DOCUMENTS:
        if Document.objects.filter(tenant=tenant, title=title).exists():
            continue
        stored = store_sample_pdf(
            module="documents",
            filename=f"{title[:60].replace(' ', '_').replace(',', '')}.pdf",
            title=title,
            lines=[summary],
            owner=owner,
        )
        document = Document.objects.create(
            tenant=tenant,
            title=title,
            category=category,
            file=stored,
            owner=owner,
            ai_summary=summary,
            summary_status="ready",
        )
        record_sample_activity(
            action="documents.document.uploaded",
            module="documents",
            instance=document,
            changes={"title": title},
        )
