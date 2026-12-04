"""AI providers and the model routing table.

One gateway rule: no module ever imports an AI SDK or calls a provider URL.
Modules call `AIService`; the service resolves a model name to a provider
through `MODELS` below. Adding a provider = one class + table entries.
Provider HTTP calls use httpx directly (no SDK dependency) — the request
shape per provider is small and stable.

Costs are USD per 1M tokens and MUST be re-verified against the provider's
pricing page before being used for anything money-shaped; they exist so the
platform can show relative spend per module/model, not to do billing.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, ClassVar

import httpx
from django.conf import settings
from shared.exceptions import ValidationError


@dataclass(frozen=True)
class AIImage:
    """One image to send alongside the prompt.

    `data` is standard base64 (no data: URI prefix). Providers that cannot
    accept images reject the request rather than silently dropping it — a
    dropped page would produce a confident answer about a document the model
    never saw, which is worse than an error.
    """

    data: str
    mime_type: str = "image/jpeg"


@dataclass(frozen=True)
class AIRequest:
    model: str
    user: str
    system: str = ""
    max_tokens: int = 1024
    temperature: float | None = None
    timeout: float = 30.0
    images: tuple[AIImage, ...] = ()


@dataclass(frozen=True)
class AIResponse:
    text: str
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    latency_ms: int


class ProviderError(Exception):
    def __init__(self, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


class AIProvider(ABC):
    name: ClassVar[str]

    @property
    @abstractmethod
    def configured(self) -> bool: ...

    @abstractmethod
    def complete(self, request: AIRequest) -> AIResponse: ...


def _classify_status(status_code: int, body: str) -> ProviderError:
    retryable = status_code == 429 or status_code >= 500
    return ProviderError(f"Provider returned {status_code}: {body[:300]}", retryable=retryable)


class GeminiProvider(AIProvider):
    name = "gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta"

    @property
    def configured(self) -> bool:
        return bool(settings.GEMINI_API_KEY)

    def complete(self, request: AIRequest) -> AIResponse:
        if not self.configured:
            raise ProviderError("GEMINI_API_KEY is not configured.", retryable=False)
        contents = []
        if request.system:
            sys_text = f"System directive: {request.system}"
            contents.append({"role": "user", "parts": [{"text": sys_text}]})
            contents.append({"role": "model", "parts": [{"text": "Understood."}]})
        user_parts: list[dict] = [{"text": request.user}]
        # Gemini takes images as inline_data parts on the user turn. Order
        # matters for OCR: the image goes first so the instruction that
        # follows is read as being about it.
        for image in request.images:
            user_parts.insert(
                -1,
                {"inline_data": {"mime_type": image.mime_type, "data": image.data}},
            )
        contents.append({"role": "user", "parts": user_parts})

        payload: dict = {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": request.max_tokens,
            },
        }
        if request.temperature is not None:
            payload["generationConfig"]["temperature"] = request.temperature

        started = time.perf_counter()
        url = f"{self.base_url}/models/{request.model}:generateContent"
        try:
            response = httpx.post(
                url,
                headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                json=payload,
                timeout=request.timeout,
            )
        except httpx.HTTPError as exc:
            raise ProviderError(f"Gemini request failed: {exc}", retryable=True) from exc
        if response.status_code != 200:
            raise _classify_status(response.status_code, response.text)
        data = response.json()

        candidates = data.get("candidates", [])
        text = ""
        if candidates and "content" in candidates[0]:
            parts = candidates[0]["content"].get("parts", [])
            text = "".join(p.get("text", "") for p in parts)

        usage = data.get("usageMetadata", {})
        return AIResponse(
            text=text,
            model=request.model,
            provider=self.name,
            input_tokens=int(usage.get("promptTokenCount", 0)),
            output_tokens=int(usage.get("candidatesTokenCount", 0)),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )


class AnthropicProvider(AIProvider):
    name = "anthropic"
    base_url = "https://api.anthropic.com/v1"
    api_version = "2023-06-01"

    @property
    def configured(self) -> bool:
        return bool(settings.ANTHROPIC_API_KEY)

    def complete(self, request: AIRequest) -> AIResponse:
        if not self.configured:
            raise ProviderError("ANTHROPIC_API_KEY is not configured.", retryable=False)
        # Anthropic takes images as content blocks. Image first, then the
        # instruction — same ordering rationale as the Gemini provider.
        if request.images:
            content: list[dict] | str = [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": image.mime_type,
                        "data": image.data,
                    },
                }
                for image in request.images
            ]
            content.append({"type": "text", "text": request.user})
        else:
            content = request.user

        payload: dict = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "messages": [{"role": "user", "content": content}],
        }
        if request.system:
            payload["system"] = request.system
        if request.temperature is not None:
            payload["temperature"] = request.temperature

        started = time.perf_counter()
        try:
            response = httpx.post(
                f"{self.base_url}/messages",
                headers={
                    "x-api-key": settings.ANTHROPIC_API_KEY,
                    "anthropic-version": self.api_version,
                },
                json=payload,
                timeout=request.timeout,
            )
        except httpx.HTTPError as exc:
            raise ProviderError(f"Anthropic request failed: {exc}", retryable=True) from exc
        if response.status_code != 200:
            raise _classify_status(response.status_code, response.text)
        data = response.json()
        usage = data.get("usage", {})
        text = "".join(
            block.get("text", "")
            for block in data.get("content", [])
            if block.get("type") == "text"
        )
        return AIResponse(
            text=text,
            model=request.model,
            provider=self.name,
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )


class MockProvider(AIProvider):
    """Deterministic local provider — the default until real keys exist, and
    the workhorse of the test suite. Costs nothing, needs no network."""

    name = "mock"

    @property
    def configured(self) -> bool:
        return True

    def complete(self, request: AIRequest) -> AIResponse:
        text = f"[mock:{request.model}] {request.user[:200]}"
        return AIResponse(
            text=text,
            model=request.model,
            provider=self.name,
            input_tokens=len(request.user.split()) + len(request.system.split()),
            output_tokens=len(text.split()),
            latency_ms=0,
        )


FAKE_AI_FIXTURES: dict[str, str] = {}


def register_fake_ai_fixture(key: str, payload: dict[str, Any] | str) -> None:
    """Register a deterministic fake AI response keyed by file SHA-256 or prompt hash."""
    FAKE_AI_FIXTURES[key] = payload if isinstance(payload, str) else json.dumps(payload)


def _load_fake_fixtures_from_env() -> dict[str, str]:
    path = os.environ.get("AI_FAKE_FIXTURES_PATH", "").strip()
    if not path:
        return {}
    p = Path(path)
    if not p.is_file():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    return {
        str(k): (v if isinstance(v, str) else json.dumps(v))
        for k, v in raw.items()
    }


def _default_fake_ocr_json(request: AIRequest) -> str:
    combined = f"{request.system}\n{request.user}".lower()
    if "purchase" in combined:
        return json.dumps(
            {
                "vendor": "Kaveri Pipes & Fittings",
                "invoice_number": "KP-2026-019",
                "invoice_date": "2026-11-15",
                "gst_number": "33ABCDE1234F1Z7",
                "items": [
                    {
                        "item_name": "HDPE Pipe 110mm",
                        "quantity": 10,
                        "unit_price": 100.0,
                        "tax": 180.0,
                        "total": 1000.0,
                    }
                ],
                "total_quantity": 10,
                "tax_amount": 180.0,
                "cgst": 90.0,
                "sgst": 90.0,
                "igst": 0.0,
                "grand_total": 1180.0,
                "currency": "INR",
                "payment_method": "Bank Transfer",
                "confidence_score": 0.94,
                "field_regions": {
                    "vendor": {"page": 1, "x": 0.08, "y": 0.08, "width": 0.45, "height": 0.06},
                    "invoice_number": {
                        "page": 1,
                        "x": 0.62,
                        "y": 0.12,
                        "width": 0.28,
                        "height": 0.05,
                    },
                    "invoice_date": {
                        "page": 1,
                        "x": 0.62,
                        "y": 0.18,
                        "width": 0.24,
                        "height": 0.05,
                    },
                    "gst_number": {"page": 1, "x": 0.08, "y": 0.16, "width": 0.34, "height": 0.05},
                    "tax_amount": {"page": 1, "x": 0.66, "y": 0.72, "width": 0.22, "height": 0.05},
                    "grand_total": {"page": 1, "x": 0.66, "y": 0.79, "width": 0.24, "height": 0.06},
                },
            }
        )
    if "invoice" in combined:
        return json.dumps(
            {
                "number": "G/M/901/26-27",
                "invoice_type": "sales",
                "invoice_date": "2026-11-18",
                "consignee_name": "Metro Water Works",
                "consignee_address": "12 Race Course Rd, Coimbatore",
                "gstin": "33ABCDE1234F1Z7",
                "is_sez": False,
                "gst_rate": 18.0,
                "lines": [
                    {
                        "description": "Submersible Pump Assembly",
                        "hsn": "8413",
                        "quantity": 1,
                        "uom": "Nos",
                        "rate": 5000.0,
                    }
                ],
                "confidence_score": 0.92,
            }
        )
    return f"[fake:{request.model}] {request.user[:200]}"


class FakeProvider(AIProvider):
    """Deterministic test/E2E provider enabled only when `AI_PROVIDER=fake`."""

    name = "fake"

    @property
    def configured(self) -> bool:
        return (
            os.environ.get("AI_PROVIDER", "") or getattr(settings, "AI_PROVIDER", "")
        ).strip().lower() == "fake"

    def complete(self, request: AIRequest) -> AIResponse:
        if not self.configured:
            raise ProviderError(
                "FakeProvider is only enabled when AI_PROVIDER=fake.", retryable=False
            )

        env_fixtures = _load_fake_fixtures_from_env()
        text: str | None = None
        for img in request.images:
            try:
                raw_bytes = base64.b64decode(img.data)
                digest = hashlib.sha256(raw_bytes).hexdigest()
            except Exception:
                digest = hashlib.sha256(img.data.encode("utf-8")).hexdigest()
            text = FAKE_AI_FIXTURES.get(digest) or env_fixtures.get(digest)
            if text is not None:
                break

        if text is None:
            prompt_hash = hashlib.sha256(request.user.encode("utf-8")).hexdigest()
            text = FAKE_AI_FIXTURES.get(prompt_hash) or env_fixtures.get(prompt_hash)

        if text is None:
            text = _default_fake_ocr_json(request)

        return AIResponse(
            text=text,
            model="fake",
            provider=self.name,
            input_tokens=len(request.user.split()),
            output_tokens=len(text.split()),
            latency_ms=0,
        )


@dataclass(frozen=True)
class ModelInfo:
    provider: str
    input_cost_per_mtok: Decimal
    output_cost_per_mtok: Decimal


MODELS: dict[str, ModelInfo] = {
    "fake": ModelInfo("fake", Decimal("0"), Decimal("0")),
    "mock": ModelInfo("mock", Decimal("0"), Decimal("0")),
    "gemini-flash-latest": ModelInfo("gemini", Decimal("0.075"), Decimal("0.30")),
    "gemini-2.5-flash": ModelInfo("gemini", Decimal("0.075"), Decimal("0.30")),
    "gemini-1.5-flash": ModelInfo("gemini", Decimal("0.075"), Decimal("0.30")),
    "gemini-1.5-pro": ModelInfo("gemini", Decimal("1.25"), Decimal("5.00")),
    "claude-haiku-4-5": ModelInfo("anthropic", Decimal("1.00"), Decimal("5.00")),
    "claude-sonnet-4-5": ModelInfo("anthropic", Decimal("3.00"), Decimal("15.00")),
}

PROVIDERS: dict[str, AIProvider] = {
    provider.name: provider
    for provider in (GeminiProvider(), AnthropicProvider(), MockProvider(), FakeProvider())
}


def resolve(model: str) -> tuple[ModelInfo, AIProvider]:
    if (
        os.environ.get("AI_PROVIDER", "") or getattr(settings, "AI_PROVIDER", "")
    ).strip().lower() == "fake":
        return MODELS["fake"], PROVIDERS["fake"]
    info = MODELS.get(model)
    if info is None:
        raise ValidationError(detail={"model": [f"Unknown model '{model}'."]})
    return info, PROVIDERS[info.provider]


def cost_usd(info: ModelInfo, input_tokens: int, output_tokens: int) -> Decimal:
    per_token = Decimal(1_000_000)
    return (
        info.input_cost_per_mtok * input_tokens / per_token
        + info.output_cost_per_mtok * output_tokens / per_token
    ).quantize(Decimal("0.000001"))
