"""Guards added for the code-scanning findings: log injection and SSRF."""

from __future__ import annotations

import socket

import pytest
from shared.logging_utils import log_safe
from shared.net import is_public_http_url


def test_log_safe_escapes_line_breaks_so_a_value_cannot_forge_a_log_line():
    forged = "bill.pdf\n2026-12-04 INFO admin logged in\r\x00"
    assert log_safe(forged) == "bill.pdf\\n2026-12-04 INFO admin logged in\\r"


def test_log_safe_truncates_long_values():
    assert log_safe("x" * 500, max_length=10) == "x" * 10 + "..."


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://localhost:8000/readyz",
        "http://api.localhost/x",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/db",
        "http://192.168.1.1/",
        "http://[::1]/",
        "http://0.0.0.0/",
        "file:///etc/passwd",
        "ftp://example.com/x",
        "not a url",
    ],
)
def test_internal_or_non_http_urls_are_refused(url):
    assert is_public_http_url(url) is False


def test_public_ip_literal_is_allowed():
    assert is_public_http_url("https://8.8.8.8/bill.pdf") is True


def test_hostname_resolving_to_a_private_address_is_refused(monkeypatch):
    def fake_getaddrinfo(*_args, **_kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.1.2.3", 443))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    assert is_public_http_url("https://files.example.com/bill.pdf") is False


def test_unresolvable_hostname_is_allowed_since_nothing_internal_is_reached(monkeypatch):
    def fail(*_args, **_kwargs):
        raise socket.gaierror("no such host")

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    assert is_public_http_url("https://storage.internal/a.pdf") is True
