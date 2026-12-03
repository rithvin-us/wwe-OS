"""Imports `main` from the service root and stubs network waits."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def bot(monkeypatch):
    import main

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(main.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(main, "PLATFORM_API_URL", "http://platform.test")
    monkeypatch.setattr(main, "PLATFORM_SERVICE_TOKEN", "svc-token")
    return main


@pytest.fixture
def http(monkeypatch, bot):
    """Routes every httpx.AsyncClient in `main` through a handler.

    `http(handler)` installs `handler(request) -> httpx.Response` and returns
    the list of requests seen.
    """
    import httpx

    real_client = httpx.AsyncClient

    def install(handler):
        seen: list[httpx.Request] = []

        def record(request):
            seen.append(request)
            return handler(request)

        transport = httpx.MockTransport(record)
        monkeypatch.setattr(
            bot.httpx,
            "AsyncClient",
            lambda *args, **kwargs: real_client(*args, transport=transport, **kwargs),
        )
        return seen

    return install
