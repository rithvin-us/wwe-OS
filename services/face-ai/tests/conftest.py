"""Every test runs the light stub engine with a known API key. Set before the
app is imported: settings are cached at import."""

import os

import pytest

os.environ["FACE_ENGINE"] = "stub"
os.environ["FACE_AI_API_KEY"] = "test-key"


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    from app.main import limiter

    limiter.reset()
    yield
    limiter.reset()
