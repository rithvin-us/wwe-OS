"""RulesEngine — the single deterministic seam between what AI/lookups
found and what state a record is allowed to enter. Takes already-known
facts; makes no DB/AI calls itself. See design §2a:
docs/superpowers/specs/2026-07-25-rules-engine-design.md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from enum import StrEnum

from django.conf import settings
from periods.models import PeriodStatus
from shared.services import BaseService

from rules.validators import validate_gst_number

CONFIDENCE_THRESHOLD = Decimal("0.80")
NEW_VENDOR_ALERT_THRESHOLD = Decimal("25000.00")
AUTO_APPROVAL_MAX_AMOUNT = Decimal("10000.00")
UNIDENTIFIED_VENDOR_LABEL = "Pending OCR Processing"


@dataclass(frozen=True)
class PurchaseRuleConfig:
    confidence_threshold: Decimal = CONFIDENCE_THRESHOLD
    new_vendor_threshold: Decimal = NEW_VENDOR_ALERT_THRESHOLD
    require_approval_for_payment: bool = True
    auto_approve_enabled: bool = False
    auto_approve_max_amount: Decimal = AUTO_APPROVAL_MAX_AMOUNT


def _decimal_setting(val, default: Decimal) -> Decimal:
    if val is None or val == "":
        return default
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError, TypeError):
        return default


def get_purchase_rule_config(tenant=None) -> PurchaseRuleConfig:
    """Resolve purchase verification & approval thresholds for `tenant`."""
    cfg = (getattr(tenant, "config", None) or {}) if tenant is not None else {}
    req_approval = cfg.get("purchase_require_approval")
    if req_approval is None:
        req_approval = getattr(settings, "PURCHASE_REQUIRE_APPROVAL", True)
    auto_enabled = cfg.get("purchase_auto_approve_enabled")
    if auto_enabled is None:
        auto_enabled = getattr(settings, "PURCHASE_AUTO_APPROVE_ENABLED", False)
    return PurchaseRuleConfig(
        confidence_threshold=_decimal_setting(
            cfg.get("purchase_confidence_threshold"), CONFIDENCE_THRESHOLD
        ),
        new_vendor_threshold=_decimal_setting(
            cfg.get("purchase_new_vendor_threshold"),
            _decimal_setting(
                getattr(settings, "PURCHASE_NEW_VENDOR_THRESHOLD", None),
                NEW_VENDOR_ALERT_THRESHOLD,
            ),
        ),
        require_approval_for_payment=bool(req_approval),
        auto_approve_enabled=bool(auto_enabled),
        auto_approve_max_amount=_decimal_setting(
            cfg.get("purchase_auto_approve_max_amount"),
            _decimal_setting(
                getattr(settings, "PURCHASE_AUTO_APPROVE_MAX_AMOUNT", None),
                AUTO_APPROVAL_MAX_AMOUNT,
            ),
        ),
    )


class RuleOutcome(StrEnum):
    APPROVED = "approved"
    NEEDS_ATTENTION = "needs_attention"


@dataclass(frozen=True)
class RuleEvaluation:
    outcome: str
    reasons: list[str] = field(default_factory=list)


class RulesEngine(BaseService):
    def evaluate_purchase_bill(
        self,
        *,
        confidence: Decimal,
        seller_name: str,
        gst_number: str = "",
        is_duplicate: bool = False,
        period_status: str | None = None,
    ) -> RuleEvaluation:
        reasons: list[str] = []

        if confidence < CONFIDENCE_THRESHOLD:
            reasons.append("low_confidence")
        if seller_name == UNIDENTIFIED_VENDOR_LABEL:
            reasons.append("vendor_unidentified")
        if not validate_gst_number(gst_number):
            reasons.append("invalid_gst_format")
        if is_duplicate:
            reasons.append("duplicate_invoice")
        if period_status == PeriodStatus.CLOSED:
            reasons.append("period_closed")

        outcome = RuleOutcome.NEEDS_ATTENTION if reasons else RuleOutcome.APPROVED
        return RuleEvaluation(outcome=outcome, reasons=reasons)
