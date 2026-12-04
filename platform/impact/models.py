from __future__ import annotations

from django.conf import settings
from django.db import models
from shared.models import BaseModel, TenantOwnedModel


class ImpactBaseline(BaseModel):
    """Per-tenant manual baseline minutes per task (M2). Shipped empty."""

    tenant = models.OneToOneField(
        "tenancy.Tenant",
        on_delete=models.CASCADE,
        related_name="impact_baseline",
    )
    bill_minutes = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    invoice_minutes = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    attendance_minutes = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    payroll_minutes = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    class Meta(BaseModel.Meta):
        db_table = "impact_baseline"

    @property
    def has_any(self) -> bool:
        return any(
            val is not None
            for val in (
                self.bill_minutes,
                self.invoice_minutes,
                self.attendance_minutes,
                self.payroll_minutes,
            )
        )


class ImpactEvent(TenantOwnedModel):
    """Individual operational automation or document-processing event (M3)."""

    kind = models.CharField(max_length=80, db_index=True)
    module = models.CharField(max_length=60, db_index=True)
    object_type = models.CharField(max_length=80, blank=True, default="")
    object_id = models.CharField(max_length=100, blank=True, default="", db_index=True)
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField()
    touchless = models.BooleanField(default=True)
    corrections = models.PositiveIntegerField(default=0)
    corrected_fields = models.JSONField(default=list, blank=True)
    is_duplicate = models.BooleanField(default=False)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta(TenantOwnedModel.Meta):
        db_table = "impact_event"
        indexes = [
            models.Index(fields=["tenant", "kind", "finished_at"]),
            models.Index(fields=["tenant", "module", "finished_at"]),
        ]


class ImpactDaily(TenantOwnedModel):
    """Rolled-up daily metrics read by the Executive Dashboard and reports."""

    date = models.DateField(db_index=True)
    kind = models.CharField(max_length=80)
    module = models.CharField(max_length=60)
    count = models.PositiveIntegerField(default=0)
    touchless_count = models.PositiveIntegerField(default=0)
    duplicate_count = models.PositiveIntegerField(default=0)
    total_corrections = models.PositiveIntegerField(default=0)
    median_seconds = models.FloatField(null=True, blank=True)
    field_corrections = models.JSONField(default=dict, blank=True)

    class Meta(TenantOwnedModel.Meta):
        db_table = "impact_daily"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "date", "kind", "module"],
                condition=models.Q(is_deleted=False),
                name="uniq_impact_daily_bucket",
            )
        ]
