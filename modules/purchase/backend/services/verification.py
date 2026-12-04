"""Explainable deterministic verification engine for purchase bills (W1).

Each check produces a `Check(code, passed, message, field)`. Any failed check
routes the bill to `NEEDS_ATTENTION` with plain-language reasons.
"""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from django.conf import settings
from django.utils import timezone
from periods.models import PeriodStatus
from rules.services import UNIDENTIFIED_VENDOR_LABEL, get_purchase_rule_config
from rules.validators import validate_gst_checksum, validate_gst_number

from purchase.backend.models import PurchaseBill

_ROUNDING_TOLERANCE = Decimal("1.00")


@dataclass(frozen=True)
class Check:
    code: str
    passed: bool
    message: str
    field: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _dec(val: Any) -> Decimal:
    if val is None or val == "":
        return Decimal("0")
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0")


def _company_state_code(tenant) -> str:
    cfg_gstin = ""
    if tenant is not None and isinstance(getattr(tenant, "config", None), dict):
        cfg_gstin = str(tenant.config.get("gstin") or "").strip().upper()
    gstin = cfg_gstin or str(getattr(settings, "COMPANY_GSTIN", "") or "").strip().upper()
    if len(gstin) >= 2 and gstin[:2].isdigit():
        return gstin[:2]
    return ""


def _check_line_items_math(bill: PurchaseBill) -> Check:
    total = _dec(bill.total_rate)
    tax = _dec(bill.tax_amount)
    items = bill.items if isinstance(bill.items, list) else []

    if total < 0 or tax < 0 or (total > 0 and tax > total):
        return Check(
            code="line_items_math",
            passed=False,
            message="Tax amount cannot exceed the bill total.",
            field="tax_amount",
        )

    if not items:
        return Check(
            code="line_items_math",
            passed=True,
            message="No line items to reconcile against total.",
            field="total_rate",
        )

    qty_price_sum = Decimal("0")
    item_total_sum = Decimal("0")
    item_tax_sum = Decimal("0")
    has_qty_price = False
    has_item_total = False

    for item in items:
        if not isinstance(item, dict):
            continue
        qty = _dec(item.get("quantity"))
        unit_price = _dec(item.get("unit_price"))
        line_total = _dec(item.get("total"))
        line_tax = _dec(item.get("tax"))
        if qty > 0 and unit_price > 0:
            has_qty_price = True
            qty_price_sum += qty * unit_price
        elif line_total > 0:
            qty_price_sum += line_total - line_tax
        if line_total > 0:
            has_item_total = True
            item_total_sum += line_total
        item_tax_sum += line_tax

    if total > 0:
        candidates = []
        if has_qty_price:
            candidates.append(abs((qty_price_sum + tax) - total))
            candidates.append(abs((qty_price_sum + item_tax_sum) - total))
            candidates.append(abs(qty_price_sum - total))
        if has_item_total:
            candidates.append(abs(item_total_sum - total))
            candidates.append(abs((item_total_sum + tax) - total))
        if candidates and min(candidates) > _ROUNDING_TOLERANCE:
            return Check(
                code="line_items_math",
                passed=False,
                message=(
                    f"Line items ({item_total_sum or qty_price_sum:.2f}) plus tax ({tax:.2f}) "
                    f"do not match bill total ({total:.2f} ±₹1)."
                ),
                field="total_rate",
            )

    return Check(
        code="line_items_math",
        passed=True,
        message="Line items and tax add up to the bill total.",
        field="total_rate",
    )


def _check_gst_split(bill: PurchaseBill, *, tenant) -> Check:
    cgst = _dec(bill.cgst)
    sgst = _dec(bill.sgst)
    igst = _dec(bill.igst)
    tax = _dec(bill.tax_amount)

    if (cgst > 0 or sgst > 0) and igst > 0:
        return Check(
            code="gst_split",
            passed=False,
            message="Bill mixes CGST/SGST with IGST; only one GST mode applies.",
            field="tax_amount",
        )
    if (cgst > 0 or sgst > 0) and abs(cgst - sgst) > _ROUNDING_TOLERANCE:
        return Check(
            code="gst_split",
            passed=False,
            message="CGST and SGST amounts should match (±₹1 rounding).",
            field="tax_amount",
        )
    split_sum = cgst + sgst + igst
    if split_sum > 0 and tax > 0 and abs(split_sum - tax) > _ROUNDING_TOLERANCE:
        return Check(
            code="gst_split",
            passed=False,
            message=f"GST split ({split_sum:.2f}) does not equal tax amount ({tax:.2f}).",
            field="tax_amount",
        )

    supplier_gstin = (bill.gst_number or "").strip().upper()
    company_state = _company_state_code(tenant)
    if len(supplier_gstin) >= 2 and supplier_gstin[:2].isdigit() and company_state:
        same_state = supplier_gstin[:2] == company_state
        if same_state and igst > 0:
            return Check(
                code="gst_split",
                passed=False,
                message="Intra-state supplier should charge CGST + SGST rather than IGST.",
                field="tax_amount",
            )
        if not same_state and (cgst > 0 or sgst > 0):
            return Check(
                code="gst_split",
                passed=False,
                message="Inter-state supplier should charge IGST rather than CGST + SGST.",
                field="tax_amount",
            )

    return Check(
        code="gst_split",
        passed=True,
        message="GST tax split is consistent with place of supply.",
        field="tax_amount",
    )


def _check_gstin(bill: PurchaseBill) -> Check:
    gstin = (bill.gst_number or "").strip().upper()
    if not gstin:
        return Check(
            code="gstin_checksum",
            passed=True,
            message="No GSTIN provided.",
            field="gst_number",
        )
    if not validate_gst_number(gstin) or not validate_gst_checksum(gstin):
        return Check(
            code="gstin_checksum",
            passed=False,
            message=f"GSTIN '{gstin}' failed format or check-digit verification.",
            field="gst_number",
        )
    return Check(
        code="gstin_checksum",
        passed=True,
        message="GSTIN format and check digit verified.",
        field="gst_number",
    )


def _check_duplicate(bill: PurchaseBill, *, has_content_hash_duplicate: bool) -> Check:
    dup = bool(bill.is_duplicate or has_content_hash_duplicate)
    if not dup and bill.content_hash:
        dup = (
            PurchaseBill.objects.filter(tenant=bill.tenant, content_hash=bill.content_hash)
            .exclude(id=bill.id)
            .exists()
        )
    if not dup and bill.invoice_number:
        dup = (
            PurchaseBill.objects.filter(
                tenant=bill.tenant,
                seller_name=bill.seller_name,
                invoice_number=bill.invoice_number,
            )
            .exclude(id=bill.id)
            .exists()
        )
    if dup:
        return Check(
            code="duplicate",
            passed=False,
            message="Possible duplicate bill (same vendor + invoice number or identical file).",
            field="invoice_number",
        )
    return Check(
        code="duplicate",
        passed=True,
        message="No duplicate bill found.",
        field="invoice_number",
    )


def _check_anomaly(bill: PurchaseBill, *, new_vendor_threshold: Decimal) -> Check:
    total = _dec(bill.total_rate)
    if total <= 0:
        return Check(
            code="amount_anomaly",
            passed=True,
            message="Amount anomaly check skipped for zero total.",
            field="total_rate",
        )

    cutoff = timezone.now().date() - timedelta(days=180)
    qs = PurchaseBill.objects.filter(tenant=bill.tenant, total_rate__gt=0).exclude(id=bill.id)
    if bill.vendor_id:
        qs = qs.filter(vendor_id=bill.vendor_id)
    else:
        qs = qs.filter(seller_name__iexact=bill.seller_name)

    recent_totals = list(
        qs.filter(purchase_date__gte=cutoff).values_list("total_rate", flat=True)
    )
    all_prior_count = qs.count()

    if len(recent_totals) >= 3:
        med = Decimal(str(statistics.median([float(x) for x in recent_totals])))
        if med > 0 and total > med * Decimal("3"):
            return Check(
                code="amount_anomaly",
                passed=False,
                message=(
                    f"Bill total ({bill.currency} {total:.2f}) is more than 3× the vendor's "
                    f"6-month median ({bill.currency} {med:.2f})."
                ),
                field="total_rate",
            )
    elif all_prior_count == 0 and total > new_vendor_threshold:
        return Check(
            code="amount_anomaly",
            passed=False,
            message=(
                f"First bill from '{bill.seller_name}' ({bill.currency} {total:.2f}) "
                f"exceeds the {bill.currency} {new_vendor_threshold:.2f} new-vendor threshold."
            ),
            field="total_rate",
        )

    return Check(
        code="amount_anomaly",
        passed=True,
        message="Amount is within expected vendor range.",
        field="total_rate",
    )


def _check_confidence(bill: PurchaseBill, *, threshold: Decimal) -> Check:
    if bill.seller_name == UNIDENTIFIED_VENDOR_LABEL:
        return Check(
            code="extraction_confidence",
            passed=False,
            message="Vendor name could not be identified from the document.",
            field="seller_name",
        )
    conf = _dec(bill.confidence_score)
    if conf < threshold:
        return Check(
            code="extraction_confidence",
            passed=False,
            message=(
                f"Extraction confidence ({int(conf * 100)}%) is below the "
                f"{int(threshold * 100)}% review threshold."
            ),
            field="confidence_score",
        )
    raw = bill.raw_extraction if isinstance(bill.raw_extraction, dict) else {}
    field_conf = raw.get("field_confidence")
    if isinstance(field_conf, dict):
        low_fields = [
            f
            for f in ("vendor", "invoice_number", "invoice_date", "grand_total")
            if f in field_conf and _dec(field_conf[f]) < threshold
        ]
        if low_fields:
            return Check(
                code="extraction_confidence",
                passed=False,
                message=f"Low OCR confidence on key field(s): {', '.join(low_fields)}.",
                field=low_fields[0],
            )

    return Check(
        code="extraction_confidence",
        passed=True,
        message="Extraction confidence meets threshold.",
        field="confidence_score",
    )


def verify_purchase_bill(
    bill: PurchaseBill,
    *,
    tenant=None,
    has_content_hash_duplicate: bool = False,
    period_status: str | None = None,
) -> list[Check]:
    """Run every deterministic verification check on `bill` and return the list."""
    tenant = tenant or bill.tenant
    cfg = get_purchase_rule_config(tenant)

    checks = [
        _check_line_items_math(bill),
        _check_gst_split(bill, tenant=tenant),
        _check_gstin(bill),
        _check_duplicate(bill, has_content_hash_duplicate=has_content_hash_duplicate),
        _check_anomaly(bill, new_vendor_threshold=cfg.new_vendor_threshold),
        _check_confidence(bill, threshold=cfg.confidence_threshold),
    ]
    if period_status == PeriodStatus.CLOSED:
        checks.append(
            Check(
                code="period_closed",
                passed=False,
                message="Bill date falls in a locked accounting period.",
                field="purchase_date",
            )
        )
    return checks
