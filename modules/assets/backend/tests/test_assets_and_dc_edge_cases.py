"""Additional T6 unit tests for DeliveryChallan PDF rendering and Asset state machine."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from assets.backend.models import AssetStatus, DeliveryChallan, Site
from assets.backend.services.asset import AssetService
from assets.backend.services.dc import DeliveryChallanService
from shared.exceptions import ConflictError

pytestmark = pytest.mark.django_db


def test_dc_generation_rolls_back_if_libreoffice_missing(tenant, owner):
    site = Site.objects.create(tenant=tenant, name="Main Yard")
    with patch("assets.backend.services.dc.shutil.which", return_value=None):
        with pytest.raises(ConflictError, match="LibreOffice"):
            DeliveryChallanService().generate_dc(
                tenant=tenant,
                actor=owner,
                site_id=str(site.id),
                dc_type="returnable",
                dc_number="",
                date="2026-05-10",
                deliver_to="Client Site A",
                items=[{"description": "Valve", "quantity": 2, "unit": "Nos", "uom": "Nos"}],
            )

    assert DeliveryChallan.objects.filter(tenant=tenant).count() == 0


def test_dc_generation_renders_and_hashes_pdf_successfully(tenant, owner):
    site = Site.objects.create(tenant=tenant, name="Plant B")

    def fake_libreoffice(cmd, check=True, capture_output=True, timeout=120):
        outdir = cmd[cmd.index("--outdir") + 1]
        with open(os.path.join(outdir, "dc.pdf"), "wb") as handle:
            handle.write(b"%PDF-1.4\n%fake-dc\n")

    with (
        patch("assets.backend.services.dc.shutil.which", return_value="/usr/bin/libreoffice"),
        patch("assets.backend.services.dc.subprocess.run", side_effect=fake_libreoffice),
    ):
        dc = DeliveryChallanService().generate_dc(
            tenant=tenant,
            actor=owner,
            site_id=str(site.id),
            dc_type="non_returnable",
            dc_number="",
            date="2026-05-10",
            deliver_to="Warehouse 2",
            items=[{"description": "Pipe", "quantity": 4, "unit": "m"}],
        )

    assert dc.dc_number == "1/2026-27"
    assert dc.file is not None
    assert dc.verification_hash == dc.file.sha256


def test_asset_state_machine_rejects_invalid_transitions(tenant, owner):
    svc = AssetService()
    asset = svc.create(
        tenant=tenant,
        actor=owner,
        data={"name": "Laser Cutter", "asset_tag": "AST-900"},
    )
    assert asset.status == AssetStatus.IN_STOCK

    svc.start_maintenance(asset=asset, actor=owner)
    asset.refresh_from_db()
    assert asset.status == AssetStatus.IN_MAINTENANCE

    with pytest.raises(ConflictError):
        svc.assign(asset=asset, actor=owner, assigned_to="Line 1")

    svc.complete_maintenance(asset=asset, actor=owner, description="Lens calibrated")
    asset.refresh_from_db()
    assert asset.status == AssetStatus.IN_STOCK

    svc.dispose(asset=asset, actor=owner, reason="End of life")
    asset.refresh_from_db()
    assert asset.status == AssetStatus.DISPOSED

    with pytest.raises(ConflictError):
        svc.update_metadata(asset=asset, actor=owner, data={"name": "Renamed"})
