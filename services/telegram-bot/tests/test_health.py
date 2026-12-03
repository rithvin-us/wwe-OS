"""The health endpoint answers 200 with a small JSON body."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import HTTPServer


def test_health_endpoint(bot):
    server = HTTPServer(("127.0.0.1", 0), bot.HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/health") as resp:
            assert resp.status == 200
            assert json.loads(resp.read()) == {
                "status": "ok",
                "mode": "active",
                "service": "telegram-bot",
            }
    finally:
        server.shutdown()
