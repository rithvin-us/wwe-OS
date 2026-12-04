"""Liveness and readiness probes for orchestration, plus metrics exposition."""

from __future__ import annotations

import hmac
import os

from django.conf import settings
from django.core.cache import cache
from django.db import connections
from django.db.utils import OperationalError
from django.http import Http404, HttpRequest, HttpResponse
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from shared.permissions import PUBLIC_TO_AUTHENTICATED, HasPlatformPermission
from shared.permissions import required_permissions as set_required_permissions


@extend_schema(tags=["health"], responses={200: OpenApiResponse(description="Service is up.")})
@api_view(["GET", "HEAD"])  # HEAD: uptime monitors probe with it
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def liveness(_request) -> Response:
    """Process is up. No dependency checks."""
    return Response({"status": "ok"})


def _cache_state() -> str:
    """ "ok" for a shared cache (Redis), "local" for the in-process fallback.

    "local" still counts as ready, since the process can serve, but it tells the
    operator that login lockout and rate limits are per process, so only one
    Gunicorn worker is safe until REDIS_URL is set."""
    backend = settings.CACHES.get("default", {}).get("BACKEND", "")
    return "local" if backend.endswith("LocMemCache") else "ok"


@extend_schema(
    tags=["health"],
    responses={
        200: OpenApiResponse(description="Ready — database and cache reachable."),
        503: OpenApiResponse(description="Not ready — a dependency is unavailable."),
    },
)
@api_view(["GET", "HEAD"])  # HEAD: uptime monitors probe with it
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def readiness(_request) -> Response:
    """Ready to serve traffic — database and cache reachable."""
    checks: dict[str, str] = {}

    try:
        connections["default"].cursor().execute("SELECT 1")
        checks["database"] = "ok"
    except OperationalError:
        checks["database"] = "error"

    try:
        cache.set("readyz", "1", timeout=5)
        checks["cache"] = _cache_state() if cache.get("readyz") == "1" else "error"
    except Exception:  # noqa: BLE001 - readiness must never raise
        checks["cache"] = "error"

    ready = all(value in ("ok", "local") for value in checks.values())
    return Response(
        {"status": "ready" if ready else "not-ready", "checks": checks},
        status=200 if ready else 503,
    )


@extend_schema(
    tags=["health"],
    responses={
        200: OpenApiResponse(description="Deploy identity, effective config, request counts.")
    },
)
@set_required_permissions(PUBLIC_TO_AUTHENTICATED)
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasPlatformPermission])
def runtime_status(request) -> Response:
    """What's actually running, right now — for the Maintenance dashboard.

    Render auto-injects RENDER_GIT_COMMIT/RENDER_GIT_BRANCH/RENDER_SERVICE_ID
    into every service's environment with no configuration needed, so "which
    commit is live" is free. The AI model fields exist because a wrong one
    (a retired Gemini snapshot silently used as the default) took a while to
    trace back to platform/config/settings.py — this makes that value
    visible instead of implicit.
    """
    from shared.metrics import summary_dict

    checks: dict[str, str] = {}
    try:
        connections["default"].cursor().execute("SELECT 1")
        checks["database"] = "ok"
    except OperationalError:
        checks["database"] = "error"
    try:
        cache.set("readyz", "1", timeout=5)
        checks["cache"] = _cache_state() if cache.get("readyz") == "1" else "error"
    except Exception:  # noqa: BLE001 - status must never raise
        checks["cache"] = "error"

    commit = os.environ.get("RENDER_GIT_COMMIT", "")
    return Response(
        {
            "deploy": {
                "commit": commit[:12] if commit else None,
                "branch": os.environ.get("RENDER_GIT_BRANCH") or None,
                "service": os.environ.get("RENDER_SERVICE_NAME") or None,
                "on_render": bool(commit),
            },
            "config": {
                "debug": settings.DEBUG,
                "ai_default_model": settings.AI_DEFAULT_MODEL,
                "ai_fallback_model": settings.AI_FALLBACK_MODEL or None,
                "invoice_pdf_engine": settings.INVOICE_PDF_ENGINE,
                "metrics_scrape_configured": bool(getattr(settings, "METRICS_TOKEN", "")),
                "integrations": {
                    "gemini": bool(getattr(settings, "GEMINI_API_KEY", "")),
                    "anthropic": bool(getattr(settings, "ANTHROPIC_API_KEY", "")),
                    "telegram": bool(
                        getattr(settings, "TELEGRAM_BOT_TOKEN", "")
                        and getattr(settings, "TELEGRAM_ALERT_CHAT_ID", "")
                    ),
                    "smtp": bool(os.environ.get("SMTP_HOST")),
                    "email_ingest": bool(getattr(settings, "EMAIL_INGEST_WEBHOOK_SECRET", "")),
                    "face_ai": bool(getattr(settings, "FACE_AI_URL", "")),
                },
            },
            "checks": checks,
            "requests": {
                **summary_dict(),
                "note": (
                    "Aggregated across workers via Redis; resets on deploy/restart."
                    if "redis" in settings.CACHES["default"]["BACKEND"].lower()
                    else "Per-process counters (no Redis cache configured) — reset on "
                    "deploy/restart and not summed across gunicorn workers."
                ),
            },
        }
    )


def metrics(request: HttpRequest) -> HttpResponse:
    """Prometheus exposition. Disabled (404) until METRICS_TOKEN is set;
    then requires `Authorization: Bearer <token>`. Plain Django view — the
    scraper wants text/plain, not the API envelope."""
    token = getattr(settings, "METRICS_TOKEN", "")
    if not token:
        raise Http404
    supplied = request.headers.get("Authorization", "")
    if not hmac.compare_digest(supplied, f"Bearer {token}"):
        return HttpResponse(status=403)
    from shared.metrics import prometheus_text

    return HttpResponse(prometheus_text(), content_type="text/plain; version=0.0.4")
