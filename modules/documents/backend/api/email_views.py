"""Email Ingestion View for incoming mails.

Ingests email payloads via ServiceTokenAuthentication.
- Attachments classified as Purchase Bills/Receipts -> routed to Purchase module.
- All other incoming mail attachments -> stored in Documents (DMS).
"""

from __future__ import annotations

import base64
import logging

from documents.backend.models import DocumentCategory
from documents.backend.services.document import DocumentService
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from shared.ingest import IngestKind, get_ingest_handler
from shared.logging_utils import log_safe
from shared.service_auth import IngestionRateThrottle, ServiceTokenAuthentication
from tenancy.models import Tenant

logger = logging.getLogger(__name__)


class EmailIngestView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [IngestionRateThrottle]
    throttle_scope = "ingestion"

    max_attachments = 20
    max_attachment_bytes = 20 * 1024 * 1024
    max_total_attachment_bytes = 25 * 1024 * 1024

    @extend_schema(
        tags=["documents"],
        request=OpenApiTypes.OBJECT,
        responses={200: OpenApiTypes.OBJECT, 201: OpenApiTypes.OBJECT},
    )
    def post(self, request: Request) -> Response:
        payload = request.data
        if not isinstance(payload, dict):
            raise ValidationError({"detail": "Payload must be an object."})
        sender = payload.get("sender", "")
        subject = payload.get("subject", "")
        body = payload.get("body", "")
        attachments = payload.get("attachments", [])
        if not all(isinstance(value, str) for value in (sender, subject, body)):
            raise ValidationError({"detail": "sender, subject, and body must be strings."})
        if not isinstance(attachments, list) or len(attachments) > self.max_attachments:
            raise ValidationError({"attachments": ["Attach between 0 and 20 files."]})
        if not all(isinstance(attachment, dict) for attachment in attachments):
            raise ValidationError({"attachments": ["Each attachment must be an object."]})
        sender = sender.strip().lower()
        subject = subject.strip()
        body = body.strip()

        tenant = Tenant.objects.first()
        if tenant is None:
            tenant, _ = Tenant.objects.get_or_create(name="WWE OS", slug="wwe-os")

        email_cfg = (tenant.config or {}).get("email_ingestion")
        if isinstance(email_cfg, dict):
            if email_cfg.get("enabled") is False:
                return Response(
                    {"detail": "Email ingestion is disabled for this tenant."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            allowed_senders = email_cfg.get("allowed_senders")
            if isinstance(allowed_senders, list) and allowed_senders:
                normalized_allowed = [
                    entry.strip().lower()
                    for entry in allowed_senders
                    if isinstance(entry, str) and entry.strip()
                ]
                if normalized_allowed and not any(
                    sender == entry or (entry.startswith("@") and sender.endswith(entry))
                    for entry in normalized_allowed
                ):
                    return Response(
                        {"detail": "Sender is not on the tenant email ingestion allowlist."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

        created_docs = []
        encoded_attachment_bytes = 0

        tags = payload.get("tags") or payload.get("labels") or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            raise ValidationError({"tags": ["Tags must be a list of strings."]})

        for idx, att in enumerate(attachments):
            filename = (
                att.get("file_name") or att.get("filename") or f"incoming-attachment-{idx + 1}.pdf"
            )
            content_type = att.get("content_type", "application/pdf")
            content_b64 = att.get("content_b64") or att.get("content", "")
            if not all(isinstance(value, str) for value in (filename, content_type, content_b64)):
                raise ValidationError(
                    {"attachments": [f"Attachment {idx + 1} has invalid fields."]}
                )
            # Base64 expands data by approximately 4/3. Reject oversized
            # payloads before decoding so a request cannot allocate hundreds
            # of megabytes merely to receive a validation error.
            encoded_attachment_bytes += len(content_b64)
            max_encoded_bytes = (self.max_total_attachment_bytes * 4) // 3
            if encoded_attachment_bytes > max_encoded_bytes:
                raise ValidationError(
                    {"attachments": ["Attachments exceed the 25 MB total limit."]}
                )
            if len(content_b64) > (self.max_attachment_bytes * 4) // 3:
                raise ValidationError(
                    {"attachments": [f"Attachment {idx + 1} exceeds the 20 MB limit."]}
                )

            try:
                data = base64.b64decode(content_b64, validate=True) if content_b64 else b""
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    {"attachments": [f"Attachment {idx + 1} is not valid base64."]}
                ) from exc

            if not data:
                continue
            if len(data) > self.max_attachment_bytes:
                raise ValidationError(
                    {"attachments": [f"Attachment {idx + 1} exceeds the 20 MB limit."]}
                )

            low_filename = filename.lower()
            low_subject = subject.lower()

            # Classification: Purchase Bill vs External Document
            is_purchase_bill = any(
                kw in low_filename or kw in low_subject
                for kw in ("purchase", "vendor", "receipt", "bill_rec", "p_order")
            )

            if is_purchase_bill:
                # Route to the Purchase module through the platform ingest port
                # (shared.ingest) — never by importing PurchaseBillService here.
                # If Purchase has no handler registered, or ingestion raises,
                # fall back to filing the attachment as a Document so nothing
                # is ever silently lost — but log the fall-through instead of
                # swallowing it.
                handler = get_ingest_handler(IngestKind.PURCHASE_BILL)
                if handler is not None:
                    try:
                        bill = handler(
                            tenant=tenant,
                            file_data=data,
                            filename=filename,
                            content_type=content_type,
                            channel="email",
                        )
                        created_docs.append(
                            {
                                "type": "purchase_bill",
                                "id": str(bill.id),
                                "filename": filename,
                                "tags": tags,
                            }
                        )
                        continue
                    except Exception:
                        logger.exception(
                            "Purchase ingest failed for %s; filing it as a Document instead.",
                            log_safe(filename),
                        )
                else:
                    logger.warning(
                        "No purchase ingest handler registered; filing %s as a Document.",
                        log_safe(filename),
                    )

            # Determine category for External Document
            if any(kw in low_filename or kw in low_subject for kw in ("inv", "invoice")):
                category = DocumentCategory.INVOICE
            elif any(kw in low_filename or kw in low_subject for kw in ("contract", "agreement")):
                category = DocumentCategory.CONTRACT
            elif any(kw in low_filename or kw in low_subject for kw in ("policy", "terms")):
                category = DocumentCategory.POLICY
            else:
                category = DocumentCategory.CORRESPONDENCE

            doc = DocumentService().create(
                tenant=tenant,
                owner=None,
                title=f"Mail Attachment: {filename} ({subject or 'No Subject'})",
                category=category,
                data=data,
                filename=filename,
                content_type=content_type,
                description=(
                    f"Received via email from {sender}. Subject: {subject}\n"
                    f"Tags: {', '.join(tags)}\n{body[:300]}"
                ),
                summarize=True,
            )
            created_docs.append(
                {
                    "type": "document",
                    "id": str(doc.id),
                    "filename": filename,
                    "category": category,
                    "tags": tags,
                }
            )

        sender_email = sender or "unknown"
        msg = f"Processed {len(created_docs)} attachment(s) from {sender_email}."
        return Response(
            {
                "success": True,
                "message": msg,
                "processed": created_docs,
            },
            status=status.HTTP_201_CREATED if created_docs else status.HTTP_200_OK,
        )
