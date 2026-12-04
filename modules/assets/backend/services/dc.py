"""Delivery Challan (DC) generation service."""

from __future__ import annotations

import datetime
import os
import re
import shutil
import subprocess  # noqa: S404 - fixed LibreOffice argv, never a shell
import tempfile

from assets.backend.models.dc import ChallanType, DeliveryChallan, Site
from django.db import transaction
from docxtpl import DocxTemplate
from rest_framework.exceptions import ValidationError
from sequences.services import SequenceService, financial_year_for
from shared.exceptions import ConflictError
from storage.services import StorageService

# A converter that has not finished by now is stuck, not slow.
LIBREOFFICE_TIMEOUT_SECONDS = 120

# "28/2026-27": serial, slash, financial year.
_DC_NUMBER_RE = re.compile(r"^(\d+)/(\d{4}-\d{2})$")


def dc_sequence_key(financial_year: str) -> str:
    """The platform sequence that numbers challans in `financial_year`."""
    return f"assets.dc/{financial_year}"


def _financial_year_of(raw_date: str) -> str:
    try:
        day = datetime.date.fromisoformat(str(raw_date).strip())
    except ValueError:
        day = datetime.date.today()
    return financial_year_for(day)


def _highest_saved(tenant, financial_year: str) -> int:
    """The highest serial already used in `financial_year`, typed or automatic.
    Soft-deleted challans count: their numbers have been printed."""
    numbers = DeliveryChallan.all_objects.filter(
        tenant=tenant, dc_number__endswith=f"/{financial_year}"
    ).values_list("dc_number", flat=True)
    serials = [int(m.group(1)) for n in numbers if (m := _DC_NUMBER_RE.match(n))]
    return max(serials, default=0)


class DeliveryChallanService:
    def generate_dc(
        self,
        *,
        tenant,
        actor,
        site_id: str,
        dc_type: str,
        dc_number: str,
        date: str,
        deliver_to: str = "",
        items: list[dict],
    ) -> DeliveryChallan:
        if tenant is None and actor:
            tenant = getattr(actor, "tenant", None)
        if tenant is None:
            # Never guess a tenant: falling back to "the first one" would file
            # this challan, and its PDF, under another company.
            raise ValidationError({"detail": "No company is linked to this account."})

        with transaction.atomic():
            # One transaction: an automatic number is given back if rendering
            # or saving the challan fails.
            return self._generate(
                tenant=tenant,
                actor=actor,
                site_id=site_id,
                dc_type=dc_type,
                dc_number=(dc_number or "").strip(),
                date=date,
                deliver_to=deliver_to,
                items=items,
            )

    def _generate(
        self,
        *,
        tenant,
        actor,
        site_id: str,
        dc_type: str,
        dc_number: str,
        date: str,
        deliver_to: str,
        items: list[dict],
    ) -> DeliveryChallan:
        if not dc_number:
            # Blank means "the next number": serial/financial year of the
            # challan date, from the platform sequence.
            financial_year = _financial_year_of(date)
            serial = SequenceService().reserve(
                tenant=tenant,
                key=dc_sequence_key(financial_year),
                floor=_highest_saved(tenant, financial_year),
            )
            dc_number = f"{serial}/{financial_year}"
        elif match := _DC_NUMBER_RE.match(dc_number):
            # A typed number in the standard form moves the series past it.
            SequenceService().reconcile(
                tenant=tenant, key=dc_sequence_key(match.group(2)), value=int(match.group(1))
            )
        if DeliveryChallan.objects.filter(tenant=tenant, dc_number=dc_number).exists():
            # Checked before the PDF is rendered and stored, so a duplicate
            # number leaves no orphan file behind. The unique constraint still
            # catches a race between two requests.
            raise ConflictError(f"DC number {dc_number} is already used.")

        site = None
        if site_id:
            try:
                site = Site.objects.get(id=site_id, tenant=tenant)
                deliver_to = f"{site.name}\n{site.address}"
                if site.contact_person:
                    deliver_to += f"\nAttn: {site.contact_person} ({site.contact_phone})"
            except Exception:
                site = None

        rendered_items = []
        stored_items = []

        for req_item in items:
            raw_desc = str(req_item.get("id", req_item.get("description", ""))).strip()
            item_desc = raw_desc[0].upper() + raw_desc[1:] if raw_desc else ""
            qty = req_item.get("qty", 1)
            unit = req_item.get("unit", "")
            qty_str = f"{qty} {unit}".strip() if unit else str(qty)

            # Treat all inputs as custom text items with capitalized first letter
            rendered_items.append({"description": item_desc, "qty": qty_str})
            stored_items.append(
                {"id": None, "description": item_desc, "qty": qty, "unit": unit or "Nos"}
            )

        dc_title = (
            "RETURNABLE DELIVERY CHALLAN"
            if dc_type == ChallanType.RETURNABLE
            else "NON RETURNABLE DELIVERY CHALLAN"
        )

        context = {
            "dc_title": dc_title,
            "dc_no": dc_number,
            "date": date,
            "deliver_to": deliver_to,
            "items": rendered_items,
        }

        # 1. Fill the Word template
        template_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "templates",
            "dc_template.docx",
        )

        doc = DocxTemplate(template_path)
        doc.render(context)

        # 2. Convert to PDF using LibreOffice headless
        with tempfile.TemporaryDirectory() as tmpdir:
            docx_path = os.path.join(tmpdir, "dc.docx")
            pdf_path = os.path.join(tmpdir, "dc.pdf")

            doc.save(docx_path)

            # Resolve LibreOffice to an absolute path (never trust whatever is
            # first on PATH at call time) and bound the run, so a hung
            # converter cannot hold a worker forever.
            binary = shutil.which("libreoffice") or shutil.which("soffice")
            if binary is None:
                raise ConflictError(
                    "LibreOffice is not installed on this server, "
                    "so the challan PDF cannot be made."
                )
            subprocess.run(  # noqa: S603 - argv is a fixed list; only paths we created
                [binary, "--headless", "--convert-to", "pdf", "--outdir", tmpdir, docx_path],
                check=True,
                capture_output=True,
                timeout=LIBREOFFICE_TIMEOUT_SECONDS,
            )

            with open(pdf_path, "rb") as f:
                pdf_data = f.read()

        # 3. Store the PDF
        file_name = f"DC_{dc_number.replace('/', '_')}.pdf"
        stored_file = StorageService().store(
            data=pdf_data,
            filename=file_name,
            content_type="application/pdf",
            module="assets",
            tenant=tenant,
            uploaded_by=actor,
        )

        # 4. Create the DeliveryChallan record
        dc = DeliveryChallan.objects.create(
            tenant=tenant,
            dc_number=dc_number,
            dc_type=dc_type,
            site=site,
            file=stored_file,
            generated_by=actor,
            verification_hash=stored_file.sha256 if stored_file else "",
        )
        dc.items = stored_items
        dc.save()

        return dc
