"""Root URL configuration. All application endpoints live under /api/v1/."""

from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from config import health

api_v1 = [
    path("auth/", include("auth.urls")),
    path("users/", include("users.urls")),
    path("roles/", include("roles.urls")),
    path("permissions/", include("permissions.urls")),
    path("tenancy/", include("tenancy.urls")),
    path("audit/", include("audit.urls")),
    path("notifications/", include("notifications.urls")),
    path("storage/", include("storage.urls")),
    path("periods/", include("periods.urls")),
    path("identity/", include("identity.urls")),
    path("metadata/", include("metadata.urls")),
    path("auditor/", include("auditor.urls")),
    path("ai/", include("ai.urls")),
    path("search/", include("search.urls")),
    path("reporting/", include("reporting.urls")),
    path("impact/", include("impact.urls")),
    path("tags/", include("tagging.urls")),
    path("workflow/", include("workflow.urls")),
    path("automation/", include("automation.urls")),
    path("alerts/", include("alerts.urls")),
    path("deadlines/", include("deadlines.urls")),
    path("approvals/", include("approvals.urls")),
    path("briefing/", include("briefing.urls")),
    path("backups/", include("backups.urls")),
    # --- Business modules ---
    path("hr/", include("hr.backend.api.urls")),
    path("purchase/", include("purchase.backend.api.urls")),
    path("documents/", include("documents.backend.api.urls")),
    path("contracts/", include("contracts.backend.api.urls")),
    path("inventory/", include("inventory.backend.api.urls")),
    path("assets/", include("assets.backend.api.urls")),
    path("finance/", include("finance.backend.api.urls")),
]

urlpatterns = [
    # Health / readiness probes + metrics
    path("healthz", health.liveness, name="liveness"),
    path("readyz", health.readiness, name="readiness"),
    path("metrics", health.metrics, name="metrics"),
    path("api/v1/ops/status/", health.runtime_status, name="ops-status"),
    # API surface
    path("api/v1/", include((api_v1, "v1"))),
    # OpenAPI
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/v1/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]
