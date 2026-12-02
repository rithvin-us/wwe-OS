"""Email ingestion endpoint tests including tenant allowlist enforcement."""

from __future__ import annotations

import base64

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

EMAIL_INGEST_URL = "/api/v1/documents/ingest/email/"
SAMPLE_PDF_B64 = base64.b64encode(b"%PDF-1.4 email test").decode()


@override_settings(INGESTION_SERVICE_TOKENS="email-service:test-email-token")
def test_email_ingest_disabled_in_tenant_config_returns_403(tenant):
    tenant.config = {"email_ingestion": {"enabled": False, "allowed_senders": []}}
    tenant.save(update_fields=["config"])

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Service test-email-token")
    response = client.post(
        EMAIL_INGEST_URL,
        {
            "sender": "vendor@example.com",
            "subject": "Invoice",
            "attachments": [
                {
                    "filename": "inv.pdf",
                    "content_type": "application/pdf",
                    "content_b64": SAMPLE_PDF_B64,
                }
            ],
        },
        format="json",
    )

    assert response.status_code == 403


@override_settings(INGESTION_SERVICE_TOKENS="email-service:test-email-token")
def test_email_ingest_enforces_allowed_senders_allowlist(tenant):
    tenant.config = {
        "email_ingestion": {
            "enabled": True,
            "allowed_senders": ["vip@partner.com", "@trusted.org"],
        }
    }
    tenant.save(update_fields=["config"])

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Service test-email-token")

    blocked = client.post(
        EMAIL_INGEST_URL,
        {"sender": "stranger@other.com", "subject": "Hi", "attachments": []},
        format="json",
    )
    assert blocked.status_code == 403

    allowed_exact = client.post(
        EMAIL_INGEST_URL,
        {"sender": "VIP@partner.com", "subject": "Contract", "attachments": []},
        format="json",
    )
    assert allowed_exact.status_code == 200

    allowed_domain = client.post(
        EMAIL_INGEST_URL,
        {"sender": "billing@trusted.org", "subject": "Doc", "attachments": []},
        format="json",
    )
    assert allowed_domain.status_code == 200
