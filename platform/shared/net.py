"""Outbound-request guards.

The server fetches a few URLs it was handed (a purchase document link from the
Telegram ingest, for instance). Fetching an arbitrary URL from inside the
deployment can reach things the internet cannot: the cloud metadata service,
the database, an admin port on localhost. `is_public_http_url` refuses those
before any request is made.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

_BLOCKED_HOSTNAMES = frozenset({"localhost", "localhost.localdomain", "metadata.google.internal"})


def _is_public_address(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def is_public_http_url(url: str) -> bool:
    """True when `url` is http(s) and its host is not an internal address.

    A literal IP is checked directly. A hostname is resolved and every address
    it maps to must be public. A hostname that does not resolve is allowed:
    the request itself will fail, and nothing internal is reachable through it.
    """
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    host = parts.hostname.lower()
    if host in _BLOCKED_HOSTNAMES or host.endswith(".localhost"):
        return False
    try:
        return _is_public_address(host)
    except ValueError:
        pass  # Not an IP literal; resolve it below.
    try:
        infos = socket.getaddrinfo(host, parts.port or None, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return True
    return all(_is_public_address(str(info[4][0]).split("%", 1)[0]) for info in infos)
