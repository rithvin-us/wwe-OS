from __future__ import annotations

from django.db import models
from shared.models import TenantOwnedModel


class VendorProfile(TenantOwnedModel):
    """Per-tenant learned OCR & GST hints for a vendor (W4)."""

    vendor = models.OneToOneField(
        "purchase.Vendor",
        on_delete=models.CASCADE,
        related_name="profile",
    )
    alias_names = models.JSONField(default=list, blank=True)
    usual_gst_type = models.CharField(max_length=20, blank=True, default="")
    usual_line_item_layout = models.CharField(max_length=120, blank=True, default="")
    correction_count = models.PositiveIntegerField(default=0)
    bill_count = models.PositiveIntegerField(default=0)
    field_corrections = models.JSONField(default=dict, blank=True)

    class Meta(TenantOwnedModel.Meta):
        db_table = "purchase_vendor_profile"

    def __str__(self) -> str:
        return f"Profile · {self.vendor.name}"
