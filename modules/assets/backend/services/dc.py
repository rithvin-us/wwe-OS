"""Delivery Challan (DC) generation service."""

from __future__ import annotations

import os
import subprocess
import tempfile

from assets.backend.models.dc import ChallanType, DeliveryChallan, Site
from docxtpl import DocxTemplate
from rest_framework.exceptions import ValidationError
from shared.exceptions import ConflictError
from storage.services import StorageService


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

        dc_number = (dc_number or "").strip()
        if not dc_number:
            raise ValidationError({"dc_number": ["DC number is required."]})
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

            # This requires libreoffice to be installed in the docker container
            subprocess.run(
                ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", tmpdir, docx_path],
                check=True,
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
