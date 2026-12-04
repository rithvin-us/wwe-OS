"""E2E server settings — file-backed SQLite + FakeProvider for browser workflows."""

from __future__ import annotations

import os
from pathlib import Path

from config.settings_test import *  # noqa: F401,F403

_BASE = Path(__file__).resolve().parent.parent
_DB_PATH = os.environ.get("DJANGO_DB_PATH", str(_BASE / "db_e2e.sqlite3"))

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": _DB_PATH,
    }
}

AI_PROVIDER = os.environ.get("AI_PROVIDER", "fake")
AI_DEFAULT_MODEL = "fake-model"
CORS_ALLOW_ALL_ORIGINS = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]
