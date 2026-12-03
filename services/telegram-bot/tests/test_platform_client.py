"""The bot's calls to the platform: posting a bill and reading its status."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest


def run(coro):
    return asyncio.run(coro)


# --------------------------------------------------------------------------- #
# _post_to_platform
# --------------------------------------------------------------------------- #
def test_a_created_bill_returns_the_platform_response(bot, http):
    seen = http(lambda request: httpx.Response(201, json={"data": {"id": "b1"}}))

    result = run(bot._post_to_platform({"seller_name": "Acme"}))

    assert result == {"data": {"id": "b1"}}
    assert len(seen) == 1
    request = seen[0]
    assert str(request.url) == "http://platform.test/api/v1/purchase/bills/ingest/"
    assert request.headers["Authorization"] == "Service svc-token"
    assert json.loads(request.content) == {"seller_name": "Acme"}


def test_a_duplicate_is_reported_as_such(bot, http):
    http(lambda request: httpx.Response(409, json={}))
    with pytest.raises(bot.DuplicateBillError):
        run(bot._post_to_platform({}))


@pytest.mark.parametrize(("status", "message"), [(401, "credentials"), (403, "credentials")])
def test_rejected_credentials_are_not_retried(bot, http, status, message):
    seen = http(lambda request: httpx.Response(status))
    with pytest.raises(RuntimeError, match=message):
        run(bot._post_to_platform({}))
    assert len(seen) == 1


def test_rejected_data_is_not_retried(bot, http):
    seen = http(lambda request: httpx.Response(422, text="total_rate: bad"))
    with pytest.raises(RuntimeError, match="extracted data"):
        run(bot._post_to_platform({}))
    assert len(seen) == 1


def test_a_server_error_is_retried_until_it_succeeds(bot, http):
    replies = iter([httpx.Response(503), httpx.Response(201, json={"ok": True})])
    seen = http(lambda request: next(replies))

    assert run(bot._post_to_platform({})) == {"ok": True}
    assert len(seen) == 2


def test_it_gives_up_after_three_server_errors(bot, http):
    seen = http(lambda request: httpx.Response(500, text="boom"))
    with pytest.raises(RuntimeError, match="500"):
        run(bot._post_to_platform({}))
    assert len(seen) == bot._MAX_POST_ATTEMPTS


def test_network_errors_are_retried_then_raised(bot, http):
    def unreachable(request):
        raise httpx.ConnectError("refused", request=request)

    seen = http(unreachable)
    with pytest.raises(httpx.ConnectError):
        run(bot._post_to_platform({}))
    assert len(seen) == bot._MAX_POST_ATTEMPTS


def test_no_token_means_no_request(bot, http, monkeypatch):
    monkeypatch.setattr(bot, "PLATFORM_SERVICE_TOKEN", None)
    seen = http(lambda request: httpx.Response(201))
    with pytest.raises(RuntimeError, match="PLATFORM_SERVICE_TOKEN"):
        run(bot._post_to_platform({}))
    assert seen == []


# --------------------------------------------------------------------------- #
# _fetch_recent_bills
# --------------------------------------------------------------------------- #
def test_recent_bills_unwraps_the_envelope(bot, http):
    seen = http(lambda request: httpx.Response(200, json={"success": True, "data": [{"id": "b1"}]}))

    assert run(bot._fetch_recent_bills(42)) == [{"id": "b1"}]
    assert seen[0].url.params["telegram_user_id"] == "42"


def test_recent_bills_is_none_when_the_platform_refuses(bot, http):
    http(lambda request: httpx.Response(401, text="no"))
    assert run(bot._fetch_recent_bills(42)) is None
