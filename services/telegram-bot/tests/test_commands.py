"""Chat commands reply with what the platform knows, in plain words."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import httpx


class FakeMessage:
    def __init__(self):
        self.replies: list[str] = []

    async def reply_text(self, text, **_kwargs):
        self.replies.append(text)

    async def reply_html(self, text, **_kwargs):
        self.replies.append(text)


def _update():
    return SimpleNamespace(effective_user=SimpleNamespace(id=7), message=FakeMessage())


def test_status_shows_the_latest_upload(bot, http):
    http(
        lambda request: httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "1234567890",
                        "status": "needs_attention",
                        "seller_name": "Acme Pipes",
                        "currency": "INR",
                        "total_rate": "1180.00",
                    }
                ]
            },
        )
    )
    update = _update()

    asyncio.run(bot.status_command(update, None))

    reply = update.message.replies[0]
    assert "Needs Attention" in reply
    assert "Acme Pipes" in reply
    assert "INR 1180.00" in reply
    assert "12345678..." in reply


def test_status_with_no_uploads(bot, http):
    http(lambda request: httpx.Response(200, json={"data": []}))
    update = _update()
    asyncio.run(bot.status_command(update, None))
    assert "No purchase uploads" in update.message.replies[0]


def test_status_when_the_platform_is_down(bot, http):
    def down(request):
        raise httpx.ConnectError("refused", request=request)

    http(down)
    update = _update()
    asyncio.run(bot.status_command(update, None))
    assert "Unable to reach WWE OS" in update.message.replies[0]
