"""Tests for client IP resolution behind Cloudflare Tunnel and throttle key stability."""

from __future__ import annotations

from django.core.cache import cache
from django.test import RequestFactory, override_settings
from rest_framework.test import APIRequestFactory, force_authenticate
from shared.middleware import get_client_ip
from shared.throttles import PlatformAnonRateThrottle


def test_get_client_ip_prefers_cf_connecting_ip_behind_tunnel():
    factory = RequestFactory()
    request = factory.get(
        "/api/v1/auth/login/",
        REMOTE_ADDR="172.18.0.5",
        HTTP_CF_CONNECTING_IP="203.0.113.42",
        HTTP_X_FORWARDED_FOR="198.51.100.99, 172.18.0.5",
    )
    with override_settings(TRUSTED_PROXY_COUNT=1, TRUST_CF_CONNECTING_IP=True):
        assert get_client_ip(request) == "203.0.113.42"


def test_get_client_ip_uses_rightmost_trusted_hop_when_not_on_cloudflare():
    factory = RequestFactory()
    request = factory.get(
        "/api/v1/auth/login/",
        REMOTE_ADDR="10.0.0.1",
        HTTP_X_FORWARDED_FOR="198.51.100.99, 203.0.113.7",
    )
    with override_settings(TRUSTED_PROXY_COUNT=1, TRUST_CF_CONNECTING_IP=False):
        assert get_client_ip(request) == "203.0.113.7"


def test_get_client_ip_ignores_forwarding_headers_without_trusted_proxies():
    factory = RequestFactory()
    request = factory.get(
        "/api/v1/auth/login/",
        REMOTE_ADDR="192.0.2.10",
        HTTP_CF_CONNECTING_IP="203.0.113.42",
        HTTP_X_FORWARDED_FOR="198.51.100.99",
    )
    with override_settings(TRUSTED_PROXY_COUNT=0, TRUST_CF_CONNECTING_IP=True):
        assert get_client_ip(request) == "192.0.2.10"


def test_forged_x_forwarded_for_does_not_change_throttle_key(api, db, settings):
    cache.clear()
    settings.TRUSTED_PROXY_COUNT = 1
    settings.TRUST_CF_CONNECTING_IP = True
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "NUM_PROXIES": 1,
        "DEFAULT_THROTTLE_CLASSES": ("shared.throttles.PlatformScopedRateThrottle",),
        "DEFAULT_THROTTLE_RATES": {"login": "2/minute"},
    }

    # Two requests from the same Cloudflare IP with different forged XFF headers
    # must share the same bucket, and the third forged header must still hit 429.
    for forged in ("198.51.100.1", "198.51.100.2"):
        resp = api.post(
            "/api/v1/auth/login/",
            {"email": "nobody@example.com", "password": "wrong-password"},
            format="json",
            REMOTE_ADDR="172.18.0.5",
            HTTP_CF_CONNECTING_IP="203.0.113.50",
            HTTP_X_FORWARDED_FOR=forged,
        )
        assert resp.status_code != 429

    blocked = api.post(
        "/api/v1/auth/login/",
        {"email": "nobody@example.com", "password": "wrong-password"},
        format="json",
        REMOTE_ADDR="172.18.0.5",
        HTTP_CF_CONNECTING_IP="203.0.113.50",
        HTTP_X_FORWARDED_FOR="198.51.100.3",
    )
    assert blocked.status_code == 429

    # A different genuine CF-Connecting-IP still gets its own budget.
    other_client = api.post(
        "/api/v1/auth/login/",
        {"email": "nobody@example.com", "password": "wrong-password"},
        format="json",
        REMOTE_ADDR="172.18.0.5",
        HTTP_CF_CONNECTING_IP="203.0.113.51",
        HTTP_X_FORWARDED_FOR="198.51.100.3",
    )
    assert other_client.status_code != 429


def test_platform_anon_throttle_ident_ignores_forged_xff_without_cloudflare(monkeypatch):
    monkeypatch.setattr(PlatformAnonRateThrottle, "THROTTLE_RATES", {"anon": "10/minute"})
    factory = APIRequestFactory()
    throttle = PlatformAnonRateThrottle()
    req_a = factory.get(
        "/",
        REMOTE_ADDR="10.0.0.2",
        HTTP_X_FORWARDED_FOR="198.51.100.1, 203.0.113.88",
    )
    req_b = factory.get(
        "/",
        REMOTE_ADDR="10.0.0.2",
        HTTP_X_FORWARDED_FOR="198.51.100.2, 203.0.113.88",
    )
    force_authenticate(req_a, user=None)
    force_authenticate(req_b, user=None)
    with override_settings(TRUSTED_PROXY_COUNT=1, TRUST_CF_CONNECTING_IP=False):
        assert throttle.get_ident(req_a) == "203.0.113.88"
        assert throttle.get_ident(req_a) == throttle.get_ident(req_b)
