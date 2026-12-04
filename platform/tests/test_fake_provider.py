"""Tests for T1 FakeProvider (`AI_PROVIDER=fake`) deterministic test double."""

from __future__ import annotations

import hashlib
import json

import pytest
from ai.providers import FakeProvider, register_fake_ai_fixture, resolve
from ai.services import AIService


@pytest.mark.django_db
def test_fake_provider_selected_when_ai_provider_is_fake(settings):
    settings.AI_PROVIDER = "fake"
    info, provider = resolve("fake-model")
    assert info.provider == "fake"
    assert isinstance(provider, FakeProvider)


@pytest.mark.django_db
def test_fake_provider_returns_registered_fixture(settings, tenant):
    settings.AI_PROVIDER = "fake"
    prompt = "extract sample fixture"
    prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    register_fake_ai_fixture(
        prompt_hash,
        json.dumps(
            {
                "vendor": "Fixture Traders",
                "invoice_number": "FIX-01",
                "invoice_date": "2026-05-01",
                "gst_number": "",
                "items": [],
                "total_quantity": 1,
                "tax_amount": 0,
                "grand_total": "100.00",
                "currency": "INR",
                "payment_method": "Cash",
                "confidence_score": 0.96,
            }
        ),
    )
    res = AIService().generate(
        module="purchase",
        use_case="purchase-ocr",
        system="extract",
        user=prompt,
        tenant=tenant,
    )
    data = json.loads(res.text)
    assert data["vendor"] == "Fixture Traders"
    assert data["invoice_number"] == "FIX-01"
