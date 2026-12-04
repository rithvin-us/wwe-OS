"""Per-vendor OCR & verification learning loop (W4)."""

from __future__ import annotations

from typing import Any

from purchase.backend.models import PurchaseBill, Vendor, VendorProfile


def update_vendor_profile_from_bill(
    bill: PurchaseBill,
    *,
    changes: dict[str, Any] | None = None,
    is_ingest: bool = False,
) -> VendorProfile | None:
    """Update `VendorProfile` hints from a newly ingested or operator-corrected bill."""
    if bill.vendor is None:
        return None
    profile, _ = VendorProfile.objects.get_or_create(
        tenant=bill.tenant,
        vendor=bill.vendor,
    )
    if is_ingest:
        profile.bill_count += 1

    if changes:
        edited_fields = [
            k
            for k, v in changes.items()
            if isinstance(v, dict) and ("from" in v or "to" in v)
        ]
        if edited_fields:
            profile.correction_count += len(edited_fields)
            counts = dict(profile.field_corrections or {})
            for field in edited_fields:
                counts[field] = int(counts.get(field, 0)) + 1
            profile.field_corrections = counts

        seller_change = changes.get("seller_name")
        if isinstance(seller_change, dict):
            old_name = str(seller_change.get("from") or "").strip()
            aliases = list(profile.alias_names or [])
            if (
                old_name
                and old_name not in ("Pending OCR Processing", "Unknown Vendor")
                and old_name != bill.vendor.name
                and old_name not in aliases
            ):
                aliases.append(old_name)
                profile.alias_names = aliases

    if (bill.cgst or 0) > 0 or (bill.sgst or 0) > 0:
        profile.usual_gst_type = "cgst_sgst"
    elif (bill.igst or 0) > 0:
        profile.usual_gst_type = "igst"

    if isinstance(bill.items, list) and bill.items:
        first_keys = sorted(k for k in bill.items[0].keys() if isinstance(k, str))
        if first_keys:
            profile.usual_line_item_layout = ",".join(first_keys)[:120]

    profile.save()
    return profile


def hints_for_vendor(*, tenant, seller_hint: str = "", gst_number: str = "") -> str:
    """Build a short extraction prompt hint from learned `VendorProfile` records."""
    if tenant is None:
        return ""
    qs = VendorProfile.objects.filter(tenant=tenant).select_related("vendor")
    profile: VendorProfile | None = None
    if gst_number:
        profile = qs.filter(vendor__gst_number__iexact=gst_number.strip()).first()
    if profile is None and seller_hint:
        cleaned = seller_hint.strip()
        # Prefer a canonical vendor that explicitly learned this string as a typo/alias
        for candidate in qs.order_by("-correction_count", "-bill_count"):
            if cleaned.lower() in [str(a).lower() for a in (candidate.alias_names or [])]:
                profile = candidate
                break
        if profile is None:
            profile = qs.filter(vendor__name__iexact=cleaned).first()
    if profile is None:
        return ""

    parts = [f"Known vendor: '{profile.vendor.name}'"]
    if profile.vendor.gst_number:
        parts.append(f"GSTIN: {profile.vendor.gst_number}")
    if profile.usual_gst_type:
        parts.append(f"usual GST mode: {profile.usual_gst_type}")
    if profile.usual_line_item_layout:
        parts.append(f"usual line item keys: {profile.usual_line_item_layout}")
    if profile.alias_names:
        parts.append(f"known aliases: {', '.join(profile.alias_names[:5])}")
    return "Vendor hints: " + "; ".join(parts) + "."
