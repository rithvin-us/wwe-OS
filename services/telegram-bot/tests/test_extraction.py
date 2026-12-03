"""Bill field extraction: the model's JSON is parsed, failures are explicit."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest


def _gemini_reply(text: str) -> httpx.Response:
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})


def test_fenced_json_from_the_model_is_parsed(bot, http, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    fields = {"seller_name": "Acme", "total_rate": "100.00"}
    seen = http(lambda request: _gemini_reply(f"```json\n{json.dumps(fields)}\n```"))

    assert asyncio.run(bot._extract_bill_fields("aGVsbG8=")) == fields
    assert seen[0].headers["x-goog-api-key"] == "k"


def test_no_api_key_fails_before_any_request(bot, http, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    seen = http(lambda request: _gemini_reply("{}"))
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        asyncio.run(bot._extract_bill_fields("aGVsbG8="))
    assert seen == []


def test_every_model_failing_without_local_text_raises(bot, http, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    http(lambda request: httpx.Response(429, text="quota"))
    with pytest.raises(RuntimeError, match="429"):
        asyncio.run(bot._extract_bill_fields("aGVsbG8="))


def test_an_empty_model_reply_is_an_error(bot, http, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    http(lambda request: httpx.Response(200, json={"candidates": []}))
    with pytest.raises(RuntimeError, match="no candidates"):
        asyncio.run(bot._extract_bill_fields("aGVsbG8="))
