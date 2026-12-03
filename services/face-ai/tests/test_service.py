"""Face-AI API behaviour beyond the happy path: auth, errors, frame handling,
rate limits and lazy model loading. Stub engine only."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import main
from app.engine import BlurryFaceError, MultipleFacesError, NoFaceDetectedError, StubEngine

client = TestClient(main.app)
AUTH = {"X-API-Key": "test-key"}
IMG = ("selfie.jpg", b"pretend-jpeg-bytes", "image/jpeg")


def test_root_points_to_the_probes():
    body = client.get("/").json()
    assert body["status"] == "ok"
    assert body["health"] == "/health"


def test_a_wrong_api_key_is_refused():
    response = client.post("/enroll-face", headers={"X-API-Key": "nope"}, files={"file": IMG})
    assert response.status_code == 401


@pytest.mark.parametrize(
    "error", [NoFaceDetectedError(), MultipleFacesError(), BlurryFaceError("Too blurry.")]
)
def test_face_quality_errors_become_422_with_their_message(monkeypatch, error):
    def refuse(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(main._engine, "embed", refuse)
    response = client.post("/enroll-face", headers=AUTH, files={"file": IMG})
    assert response.status_code == 422
    assert response.json()["detail"] == error.message


def test_verify_passes_at_most_four_non_empty_frames(monkeypatch):
    seen = {}

    def liveness(image_bytes, extra_frames):
        seen["frames"] = extra_frames
        return False

    monkeypatch.setattr(main._engine, "verify_liveness", liveness)
    frames = [("frames", (f"f{i}.jpg", f"frame-{i}".encode(), "image/jpeg")) for i in range(6)]
    frames.insert(1, ("frames", ("empty.jpg", b"", "image/jpeg")))

    response = client.post("/verify-face", headers=AUTH, files=[("file", IMG), *frames])

    assert response.status_code == 200
    assert response.json()["liveness"] is False
    # Six frames sent plus an empty one: the first four are read, the empty
    # one among them dropped.
    assert seen["frames"] == [b"frame-0", b"frame-1", b"frame-2"]


def test_enrolment_is_rate_limited_per_client():
    limit = int(main.settings.FACE_AI_RATE_ENROLL.split("/")[0])
    for _ in range(limit):
        assert client.post("/enroll-face", headers=AUTH, files={"file": IMG}).status_code == 200
    assert client.post("/enroll-face", headers=AUTH, files={"file": IMG}).status_code == 429


def test_rate_limits_follow_the_cloudflare_client_ip():
    limit = int(main.settings.FACE_AI_RATE_ENROLL.split("/")[0])
    first = {**AUTH, "CF-Connecting-IP": "203.0.113.1"}
    second = {**AUTH, "CF-Connecting-IP": "203.0.113.2"}
    for _ in range(limit):
        client.post("/enroll-face", headers=first, files={"file": IMG})
    assert client.post("/enroll-face", headers=first, files={"file": IMG}).status_code == 429
    assert client.post("/enroll-face", headers=second, files={"file": IMG}).status_code == 200


class _BrokenEngine(StubEngine):
    ready = False

    def load(self):
        raise RuntimeError("model files missing")


def test_a_model_that_cannot_load_answers_503(monkeypatch):
    monkeypatch.setattr(main, "_engine", _BrokenEngine())
    response = client.post("/enroll-face", headers=AUTH, files={"file": IMG})
    assert response.status_code == 503


def test_the_stub_engine_is_deterministic_and_sized():
    engine = StubEngine()
    assert engine.embed(b"a") == engine.embed(b"a")
    assert engine.embed(b"a") != engine.embed(b"b")
    assert len(engine.embed(b"a")) == engine.embedding_dim == 16
    with pytest.raises(NoFaceDetectedError):
        engine.embed(b"")


def test_oversized_upload_is_rejected_with_413(monkeypatch):
    monkeypatch.setattr(main.settings, "MAX_UPLOAD_BYTES", 1024)
    big = ("big.jpg", b"x" * 1025, "image/jpeg")

    assert client.post("/enroll-face", headers=AUTH, files={"file": big}).status_code == 413
    assert client.post("/verify-face", headers=AUTH, files={"file": big}).status_code == 413
    assert (
        client.post(
            "/verify-face",
            headers=AUTH,
            files=[("file", IMG), ("frames", big)],
        ).status_code
        == 413
    )


def test_default_upload_cap_is_5mb():
    assert main.settings.MAX_UPLOAD_BYTES == 5 * 1024 * 1024
