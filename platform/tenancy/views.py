from __future__ import annotations

from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from shared import context
from shared.exceptions import NotFoundError
from shared.permissions import HasPlatformPermission

from tenancy.models import CompanyProfile
from tenancy.sample import SampleCompanyService
from tenancy.serializers import CompanyProfileSerializer, TenantSettingsSerializer


class CurrentTenantView(RetrieveUpdateAPIView):
    """Read or update the calling tenant's basics (name, timezone, currency, config)."""

    serializer_class = TenantSettingsSerializer
    permission_classes = [IsAuthenticated, HasPlatformPermission]
    required_permissions = {"GET": "settings.view", "default": "settings.manage"}

    def get_object(self):
        user = getattr(self.request, "user", None)
        tenant = getattr(user, "tenant", None) if user and user.is_authenticated else None
        if tenant is None:
            from tenancy.models import Tenant

            tenant = Tenant.objects.first()
            if tenant is None:
                raise NotFoundError("No company is associated with this account.")
        return tenant


class CurrentCompanyProfileView(RetrieveUpdateAPIView):
    """Read or update the calling tenant's company profile."""

    serializer_class = CompanyProfileSerializer
    permission_classes = [IsAuthenticated, HasPlatformPermission]
    required_permissions = {"GET": "settings.view", "default": "settings.manage"}

    def get_object(self) -> CompanyProfile:
        tenant = getattr(self.request.user, "tenant", None)
        if tenant is None:
            raise NotFoundError("No tenant is associated with this account.")
        profile, _ = CompanyProfile.objects.get_or_create(tenant=tenant)
        return profile


class SampleCompanyView(APIView):
    """POST: open the sample company (seeding it if needed) and return a
    token pair for its sample-only user. The web app parks the real session
    while sample data is on and restores it when the switch goes off."""

    permission_classes = [IsAuthenticated, HasPlatformPermission]
    required_permissions = "settings.view"

    def post(self, request: Request) -> Response:
        ctx = context.get_context()
        tokens = SampleCompanyService().enter(
            user=request.user, ip=ctx.ip_address, user_agent=ctx.user_agent or ""
        )
        return Response(tokens)
