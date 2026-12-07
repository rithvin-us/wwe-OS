"""Sites and delivery challans for the sample company (see `tenancy.sample`)."""

from __future__ import annotations

import datetime
from typing import Any

from assets.backend.models import DeliveryChallan, Site
from assets.backend.services.dc import _highest_saved, dc_sequence_key
from sequences.services import SequenceService, financial_year_for
from shared.events import Events, subscribe
from tenancy.sample import record_sample_activity, store_sample_pdf

SITES = [
    ("Perungudi STP", "Perungudi, Chennai 600096", "R. Senthil", "+91 94440 12345"),
    ("Irungattukottai CETP", "SIPCOT, Sriperumbudur 602117", "M. Farook", "+91 98410 55210"),
    ("Hosur WTP", "Bagalur Road, Hosur 635109", "K. Gowri", "+91 97890 44102"),
]

# site index, days ago, returnable, items (description, qty, unit)
CHALLANS = [
    (0, 26, False, [("Gate valve 100 mm", 4, "Nos"), ("Gasket set", 8, "Nos")]),
    (1, 19, True, [("Portable dewatering pump 5 HP", 1, "Nos")]),
    (2, 11, False, [("Alum, 50 kg bags", 20, "Bags")]),
    (0, 4, True, [("Welding machine", 1, "Nos"), ("Cable drum 30 m", 1, "Nos")]),
    (1, 1, False, [("Dosing pump with controller", 2, "Nos")]),
]


def register() -> None:
    subscribe(Events.SAMPLE_DATA_REQUESTED, seed_sample, critical=True)


def seed_sample(*, tenant, owner, today: datetime.date, **_: Any) -> None:
    sites = [
        Site.objects.get_or_create(
            tenant=tenant,
            name=name,
            defaults={"address": address, "contact_person": person, "contact_phone": phone},
        )[0]
        for name, address, person, phone in SITES
    ]
    if DeliveryChallan.objects.filter(tenant=tenant).exists():
        return
    for index, days_ago, returnable, items in CHALLANS:
        site = sites[index]
        date = today - datetime.timedelta(days=days_ago)
        year = financial_year_for(date)
        serial = SequenceService().reserve(
            tenant=tenant, key=dc_sequence_key(year), floor=_highest_saved(tenant, year)
        )
        number = f"{serial}/{year}"
        stored = store_sample_pdf(
            module="assets",
            filename=f"DC_{number.replace('/', '_')}.pdf",
            title=f"Delivery challan {number} - {site.name}",
            lines=[f"{qty} {unit}  {description}" for description, qty, unit in items],
            owner=owner,
        )
        dc = DeliveryChallan.objects.create(
            tenant=tenant,
            dc_number=number,
            dc_type="returnable" if returnable else "non_returnable",
            site=site,
            file=stored,
            generated_by=owner,
            verification_hash=stored.sha256,
            items=[
                {"id": None, "description": description, "qty": qty, "unit": unit}
                for description, qty, unit in items
            ],
        )
        record_sample_activity(
            action="assets.dc.generated",
            module="assets",
            instance=dc,
            changes={"dc_number": number, "site": site.name},
        )
