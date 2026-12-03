"""DRF throttle classes anchored to `shared.middleware.get_client_ip`.

DRF's built-in throttles fall back to the full `X-Forwarded-For` string when
`NUM_PROXIES` is unset and never inspect `CF-Connecting-IP`. Routing every
throttle through `get_client_ip` ensures Cloudflare Tunnel deployments use
`CF-Connecting-IP` and forged `X-Forwarded-For` headers cannot rotate the
throttle key.
"""

from __future__ import annotations

from rest_framework.settings import api_settings
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle, UserRateThrottle

from shared.middleware import get_client_ip


class ClientIPThrottleMixin:
    """Resolve client identity via the platform's trusted-proxy IP helper."""

    def get_ident(self, request) -> str:  # type: ignore[override]
        return get_client_ip(request) or super().get_ident(request)  # type: ignore[misc]


class PlatformScopedRateThrottle(ClientIPThrottleMixin, ScopedRateThrottle):
    pass


class PlatformUserRateThrottle(ClientIPThrottleMixin, UserRateThrottle):
    pass


class PlatformAnonRateThrottle(ClientIPThrottleMixin, AnonRateThrottle):
    pass


class OptionalScopedRateThrottle(PlatformScopedRateThrottle):
    """ScopedRateThrottle that treats an unconfigured scope as no throttle.

    Test settings blank `DEFAULT_THROTTLE_RATES` (`config.settings_test`), which
    would otherwise raise `ImproperlyConfigured` on views declaring
    `throttle_scope`.
    """

    def get_rate(self) -> str | None:  # type: ignore[override]
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)

    def allow_request(self, request, view):
        if not self.get_rate():
            return True
        return super().allow_request(request, view)
