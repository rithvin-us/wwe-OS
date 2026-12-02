"""View bases wiring the platform conventions into DRF viewsets."""

from __future__ import annotations

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from shared.permissions import HasPlatformPermission


def tenant_scoped_queryset(qs, user):
    """Fail-closed tenant scoping for ViewSet querysets.

    Superusers see across tenants; authenticated non-superusers without a
    `tenant_id` receive an empty queryset rather than leaking all tenants.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return qs.none()
    if getattr(user, "is_superuser", False):
        return qs
    tenant_id = getattr(user, "tenant_id", None)
    if tenant_id is None:
        return qs.none()
    return qs.filter(tenant_id=tenant_id)


class BaseModelViewSet(viewsets.ModelViewSet):
    """ModelViewSet with platform permission enforcement.

    Subclasses set `required_permissions` (see HasPlatformPermission) and a
    queryset; tenant scoping and soft delete come from the model's manager.
    """

    permission_classes = [IsAuthenticated, HasPlatformPermission]


class ReadOnlyModelViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated, HasPlatformPermission]
