"""T4 & Z1: Fail-closed permission coverage across every URL in the project."""

from __future__ import annotations

import logging

import pytest
from django.urls import URLPattern, URLResolver, get_resolver
from permissions.models import Permission
from rest_framework.decorators import api_view
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.routers import APIRootView
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from shared.permissions import PUBLIC_TO_AUTHENTICATED, HasPlatformPermission

pytestmark = pytest.mark.django_db

# Explicit allowlist of routes that are intentionally public (AllowAny,
# signed-token, or ServiceTokenAuthentication) rather than gated by RBAC.
PUBLIC_OR_SERVICE_VIEWS = {
    "config.health.liveness",
    "config.health.readiness",
    "config.health.metrics",
    "drf_spectacular.views.SpectacularAPIView",
    "drf_spectacular.views.SpectacularRedocView",
    "drf_spectacular.views.SpectacularSwaggerView",
    "storage.views.signed_download",
    "auth.views.RegisterView",
    "auth.views.LoginView",
    "rest_framework_simplejwt.views.TokenRefreshView",
    "auth.views.PasswordResetRequestView",
    "auth.views.PasswordResetConfirmView",
    "auth.views.EmailVerifyView",
    "auth.views.FaceLoginView",
    "hr.backend.api.checkin_views.CheckInView",
    "purchase.backend.api.views.IngestBillView",
    "purchase.backend.api.views.IngestBillStatusView",
    "documents.backend.api.email_views.EmailIngestView",
}

_HTTP_METHODS = ("get", "post", "put", "patch", "delete")


def _walk_urls(patterns, prefix=""):
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from _walk_urls(p.url_patterns, prefix + str(p.pattern))
        elif isinstance(p, URLPattern):
            yield prefix + str(p.pattern), p.callback


def test_every_api_view_has_explicit_permission_or_is_allowlisted():
    all_permission_codes = set(Permission.objects.values_list("code", flat=True))
    assert all_permission_codes, "Permission table must be populated by migrations"

    failures: list[str] = []
    seen: set[tuple[str, tuple[tuple[str, str], ...]]] = set()

    for path, cb in _walk_urls(get_resolver().url_patterns):
        cls = getattr(cb, "view_class", None) or getattr(cb, "cls", None)
        qualname = (
            f"{cls.__module__}.{cls.__name__}" if cls else f"{cb.__module__}.{cb.__name__}"
        )
        actions = getattr(cb, "actions", None) or {}
        key = (qualname, tuple(sorted(actions.items())))
        if key in seen:
            continue
        seen.add(key)

        if cls is APIRootView:
            continue
        if qualname in PUBLIC_OR_SERVICE_VIEWS:
            continue

        if cls is None:
            failures.append(f"{path}: bare Django view {qualname} is not in allowlist")
            continue

        perms = getattr(cls, "permission_classes", ())
        if HasPlatformPermission not in perms:
            failures.append(
                f"{path}: {qualname} does not include HasPlatformPermission in permission_classes"
            )
            continue

        required = getattr(cls, "required_permissions", None)
        if not required:
            failures.append(f"{path}: {qualname} has no required_permissions")
            continue

        allowed_methods = set(getattr(cls, "http_method_names", _HTTP_METHODS))
        if actions:
            for method, action_name in actions.items():
                if method.lower() not in allowed_methods:
                    continue
                code = HasPlatformPermission._resolve_code(required, action_name, method.upper())
                if code is None:
                    failures.append(
                        f"{path}: {qualname} missing permission for action={action_name!r} "
                        f"({method})"
                    )
                elif code is not PUBLIC_TO_AUTHENTICATED and code not in all_permission_codes:
                    failures.append(
                        f"{path}: {qualname} references unknown permission code {code!r}"
                    )
        else:
            for method in _HTTP_METHODS:
                if method not in allowed_methods:
                    continue
                if hasattr(cls, method):
                    code = HasPlatformPermission._resolve_code(required, None, method.upper())
                    if code is None:
                        failures.append(
                            f"{path}: {qualname} missing permission for method {method.upper()}"
                        )
                    elif code is not PUBLIC_TO_AUTHENTICATED and code not in all_permission_codes:
                        failures.append(
                            f"{path}: {qualname} references unknown permission code {code!r}"
                        )

    assert not failures, "Permission coverage gaps:\n" + "\n".join(failures)


def test_fail_closed_denies_view_without_required_permissions(
    make_user, tenant, grant, owner_role, caplog
):
    class UnprotectedView(APIView):
        permission_classes = [IsAuthenticated, HasPlatformPermission]

        def get(self, request):
            return Response({"ok": True})

    user = make_user(tenant=tenant)
    grant(user, owner_role)

    request = APIRequestFactory().get("/unprotected/")
    request.user = user
    view = UnprotectedView()

    with caplog.at_level(logging.WARNING, logger="platform.permissions"):
        allowed = HasPlatformPermission().has_permission(request, view)

    assert allowed is False
    assert "UnprotectedView" in caplog.text


def test_fail_closed_denies_unmapped_viewset_action(make_user, tenant, grant, owner_role, caplog):
    class PartialViewSet(ViewSet):
        permission_classes = [IsAuthenticated, HasPlatformPermission]
        required_permissions = {"list": "users.read"}
        action = "secret_action"

        def list(self, request):
            return Response([])

    user = make_user(tenant=tenant)
    grant(user, owner_role)

    request = APIRequestFactory().post("/partial/secret/")
    request.user = user
    view = PartialViewSet()

    with caplog.at_level(logging.WARNING, logger="platform.permissions"):
        allowed = HasPlatformPermission().has_permission(request, view)

    assert allowed is False
    assert "PartialViewSet" in caplog.text


def test_public_to_authenticated_sentinel_allows_signed_in_user(make_user, tenant):
    @api_view(["GET"])
    def open_view(request):
        return Response({"ok": True})

    open_view.view_class.required_permissions = PUBLIC_TO_AUTHENTICATED
    user = make_user(tenant=tenant)  # zero roles/permissions

    request = APIRequestFactory().get("/open/")
    request.user = user
    assert HasPlatformPermission().has_permission(request, open_view.view_class()) is True


def test_policy_chat_requires_hr_policy_read_permission(
    make_user, tenant, auth_client, grant, member_role, owner_role
):
    user = make_user(tenant=tenant)
    grant(user, member_role)
    resp = auth_client(user).post("/api/v1/hr/policy-chat/", {"question": "leave"}, format="json")
    assert resp.status_code == 403

    grant(user, owner_role)
    resp = auth_client(user).post("/api/v1/hr/policy-chat/", {"question": "leave"}, format="json")
    assert resp.status_code == 200
