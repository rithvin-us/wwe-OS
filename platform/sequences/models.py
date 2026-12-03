"""Gap-free document number counters.

One row per (tenant, key). A key names one numbering series, such as
`finance.invoice/2026-27` or `assets.dc/2026-27`; the module that owns the
series chooses it. Rows are only moved forward, and only by
`sequences.services.SequenceService`.
"""

from __future__ import annotations

from django.db import models
from shared.models import TenantOwnedModel


class Sequence(TenantOwnedModel):
    key = models.CharField(max_length=120)
    last_number = models.PositiveIntegerField(default=0)

    class Meta(TenantOwnedModel.Meta):
        db_table = "sequences_sequence"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "key"], name="uniq_sequence_key_per_tenant")
        ]

    def __str__(self) -> str:
        return f"{self.key} · {self.last_number}"
