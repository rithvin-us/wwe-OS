"""Tests for P4 operational impact measurement (`impact` app)."""

from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from django.core.management import call_command
from impact.models import ImpactBaseline, ImpactDaily
from impact.services import ImpactService
from permissions.models import Permission
from purchase.backend.services.purchase_bill import PurchaseBillService
from reporting.models import ExportFormat
from reporting.registry import get_report
from reporting.services import ReportService
from rest_framework.test import APIClient
from roles.models import Role
from roles.services import RoleService
from rules.validators import compute_gst_check_digit
from tenancy.models import Tenant
from users.models import User


def _valid_gstin(prefix14: str) -> str:
    return prefix14 + compute_gst_check_digit(prefix14)


@pytest.mark.django_db
def test_baseline_is_empty_by_default_and_time_saved_none_until_set():
    tenant = Tenant.objects.create(name="Impact Co", slug="impact-co")
    gstin = _valid_gstin("33ABCDE1234F1Z")
    PurchaseBillService().ingest(
        data={
            "seller_name": "Paper Mill",
            "invoice_number": "PM-1",
            "purchase_date": datetime.date(2026, 5, 1),
            "total_rate": Decimal("590.00"),
            "tax_amount": Decimal("90.00"),
            "cgst": Decimal("45.00"),
            "sgst": Decimal("45.00"),
            "gst_number": gstin,
        },
        raw_extraction={
            "vendor": "Paper Mill",
            "invoice_number": "PM-1",
            "grand_total": "590.00",
            "tax_amount": 90,
            "cgst": 45,
            "sgst": 45,
            "gst_number": gstin,
            "confidence_score": 0.95,
        },
        tenant=tenant,
    )

    svc = ImpactService()
    baseline = svc.get_or_create_baseline(tenant)
    assert baseline.has_any is False

    summary = svc.summary(tenant=tenant, days=30)
    assert summary["documents_processed"] >= 1
    assert summary["touchless_rate_pct"] == 100.0
    assert summary["has_baseline"] is False
    assert summary["time_saved_minutes"] is None

    # Set a measured baseline (M2) -> time_saved_minutes becomes concrete
    svc.update_baseline(tenant, {"bill_minutes": Decimal("4.5")})
    updated = svc.summary(tenant=tenant, days=30)
    assert updated["has_baseline"] is True
    assert updated["time_saved_minutes"] is not None
    assert updated["time_saved_minutes"] >= 0.0


@pytest.mark.django_db
def test_impact_rollup_and_monthly_report_and_endpoints():
    tenant = Tenant.objects.create(name="Metrics Corp", slug="metrics-corp")
    owner = User.objects.create_user(
        username="impact_owner",
        email="impact@example.com",
        password="pw",
        tenant=tenant,
    )
    role = Role.objects.create(tenant=tenant, name="ImpactAdmin", slug="impact-admin")
    perms = [
        Permission.objects.get_or_create(code=code, defaults={"module": "impact"})[0]
        for code in ("impact.view", "impact.manage")
    ]
    role.permissions.set(perms)
    RoleService().assign_role(user=owner, role=role)

    svc = ImpactService()
    svc.record_event(
        tenant=tenant,
        kind="purchase_bill",
        module="purchase",
        object_type="PurchaseBill",
        object_id="bill-1",
        touchless=False,
        corrections=1,
        corrected_fields=["invoice_number"],
        is_duplicate=True,
    )
    svc.record_event(
        tenant=tenant,
        kind="payroll_run",
        module="hr",
        object_type="Payroll",
        object_id="pay-1",
    )

    call_command("impact_rollup", days=30)
    assert ImpactDaily.objects.filter(tenant=tenant, kind="purchase_bill").exists()
    assert ImpactDaily.objects.filter(tenant=tenant, kind="payroll_run").exists()

    report = get_report("impact-monthly")
    assert report is not None
    spec = report.build_spec(tenant, {"days": 30})
    assert spec.title == "Operations impact"
    assert any(r["metric"] == "Duplicates caught" and r["value"] == "1" for r in spec.rows)
    assert any(
        r["metric"] == "Estimated time saved" and "Set a baseline" in r["value"] for r in spec.rows
    )
    rendered_bytes, content_type, _ = ReportService().render(
        spec, ExportFormat.CSV, tenant=tenant
    )
    assert b"Duplicates caught" in rendered_bytes
    assert content_type == "text/csv"

    client = APIClient()
    client.force_authenticate(user=owner)

    sum_resp = client.get("/api/v1/impact/summary/?days=30")
    assert sum_resp.status_code == 200
    sum_body = sum_resp.json().get("data", sum_resp.json())
    assert sum_body["duplicates_caught"] == 1
    assert sum_body["automated_runs"] == 1

    patch_resp = client.patch(
        "/api/v1/impact/baseline/",
        data={"bill_minutes": "5.0", "payroll_minutes": "45.0"},
        format="json",
    )
    assert patch_resp.status_code == 200
    assert ImpactBaseline.objects.get(tenant=tenant).has_any is True

    insight_resp = client.get("/api/v1/impact/insight/?days=30")
    assert insight_resp.status_code == 200
    insight_body = insight_resp.json().get("data", insight_resp.json())
    assert "invoice_number" in insight_body["insight"]
