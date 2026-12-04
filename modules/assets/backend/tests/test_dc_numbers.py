"""Delivery challan numbers are unique per company, and a challan is never
filed under a guessed company."""

from __future__ import annotations

import pytest
from assets.backend.models.dc import DeliveryChallan
from assets.backend.services.dc import DeliveryChallanService
from django.db import IntegrityError
from rest_framework.exceptions import ValidationError
from shared.exceptions import ConflictError
from storage.services import StorageService


def _stored(tenant):
    return StorageService().store(
        data=b"%PDF-1.4",
        filename="dc.pdf",
        content_type="application/pdf",
        module="assets",
        tenant=tenant,
    )


def _generate(tenant, number):
    return DeliveryChallanService().generate_dc(
        tenant=tenant,
        actor=None,
        site_id="",
        dc_type="non_returnable",
        dc_number=number,
        date="2026-07-20",
        items=[],
    )


def test_a_used_dc_number_is_rejected_before_anything_is_rendered(tenant):
    DeliveryChallan.objects.create(tenant=tenant, dc_number="DC/26/001", file=_stored(tenant))

    with pytest.raises(ConflictError):
        _generate(tenant, "DC/26/001")


def test_the_same_number_is_fine_in_another_company(tenant, other_tenant):
    DeliveryChallan.objects.create(tenant=tenant, dc_number="DC/26/001", file=_stored(tenant))
    DeliveryChallan.objects.create(
        tenant=other_tenant, dc_number="DC/26/001", file=_stored(other_tenant)
    )


def test_the_database_refuses_a_duplicate_number(tenant):
    DeliveryChallan.objects.create(tenant=tenant, dc_number="DC/26/001", file=_stored(tenant))
    with pytest.raises(IntegrityError):
        DeliveryChallan.objects.create(tenant=tenant, dc_number="DC/26/001", file=_stored(tenant))


def test_no_tenant_means_no_challan(db):
    with pytest.raises(ValidationError):
        _generate(None, "DC/26/002")


# --------------------------------------------------------------------------- #
# Automatic numbering: a blank number takes the next serial/financial year
# --------------------------------------------------------------------------- #
class _FakeTemplate:
    def __init__(self, _path):
        pass

    def render(self, _context):
        pass

    def save(self, path):
        with open(path, "wb") as fh:
            fh.write(b"docx")


def _fake_convert(args, **_kwargs):
    outdir = args[args.index("--outdir") + 1]
    with open(f"{outdir}/dc.pdf", "wb") as fh:
        fh.write(b"%PDF-1.4")


@pytest.fixture
def renderer(monkeypatch):
    monkeypatch.setattr("assets.backend.services.dc.DocxTemplate", _FakeTemplate)
    monkeypatch.setattr("assets.backend.services.dc.subprocess.run", _fake_convert)
    monkeypatch.setattr("assets.backend.services.dc.shutil.which", lambda name: f"/usr/bin/{name}")


def test_a_blank_number_takes_the_next_in_the_financial_year(tenant, renderer):
    first = _generate(tenant, "")
    second = _generate(tenant, "  ")
    assert [first.dc_number, second.dc_number] == ["1/2026-27", "2/2026-27"]


def test_automatic_numbers_continue_past_typed_ones(tenant, renderer):
    DeliveryChallan.objects.create(tenant=tenant, dc_number="27/2026-27", file=_stored(tenant))
    assert _generate(tenant, "").dc_number == "28/2026-27"


def test_a_typed_standard_number_moves_the_series(tenant, renderer):
    _generate(tenant, "40/2026-27")
    assert _generate(tenant, "").dc_number == "41/2026-27"


def test_a_failed_render_gives_the_number_back(tenant, renderer, monkeypatch):
    def broken(args, **_kwargs):
        raise RuntimeError("libreoffice crashed")

    monkeypatch.setattr("assets.backend.services.dc.subprocess.run", broken)
    with pytest.raises(RuntimeError):
        _generate(tenant, "")

    monkeypatch.setattr("assets.backend.services.dc.subprocess.run", _fake_convert)
    assert _generate(tenant, "").dc_number == "1/2026-27"


def test_a_missing_libreoffice_is_a_plain_error_and_gives_the_number_back(
    tenant, renderer, monkeypatch
):
    monkeypatch.setattr("assets.backend.services.dc.shutil.which", lambda _name: None)
    with pytest.raises(ConflictError, match="LibreOffice is not installed"):
        _generate(tenant, "")

    monkeypatch.setattr("assets.backend.services.dc.shutil.which", lambda name: f"/usr/bin/{name}")
    assert _generate(tenant, "").dc_number == "1/2026-27"
