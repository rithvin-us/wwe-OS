"""Nightly roll-up of ImpactEvent rows into ImpactDaily summary buckets."""

from __future__ import annotations

from django.core.management.base import BaseCommand

from impact.services import ImpactService


class Command(BaseCommand):
    help = "Roll up ImpactEvent rows into ImpactDaily summary buckets."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--days", type=int, default=30)

    def handle(self, *args, **options) -> None:
        count = ImpactService().rollup(days=options["days"])
        self.stdout.write(self.style.SUCCESS(f"Rolled up {count} daily impact bucket(s)."))
