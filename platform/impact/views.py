from __future__ import annotations

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from shared.permissions import HasPlatformPermission
from tenancy.services import TenancyService

from impact.serializers import ImpactBaselineSerializer
from impact.services import ImpactService


def _tenant_for(request: Request):
    return (
        getattr(request.user, "tenant", None)
        or TenancyService().resolve_existing_default_tenant()
    )


@extend_schema(tags=["impact"], responses={200: OpenApiTypes.OBJECT})
class ImpactSummaryView(APIView):
    permission_classes = [IsAuthenticated, HasPlatformPermission]
    required_permissions = "impact.view"

    def get(self, request: Request) -> Response:
        try:
            days = int(request.query_params.get("days") or 30)
        except (TypeError, ValueError):
            days = 30
        days = min(max(days, 1), 365)
        return Response(ImpactService().summary(tenant=_tenant_for(request), days=days))


@extend_schema(tags=["impact"], responses={200: OpenApiTypes.OBJECT})
class ImpactInsightView(APIView):
    permission_classes = [IsAuthenticated, HasPlatformPermission]
    required_permissions = "impact.view"

    def get(self, request: Request) -> Response:
        try:
            days = int(request.query_params.get("days") or 30)
        except (TypeError, ValueError):
            days = 30
        days = min(max(days, 1), 365)
        text = ImpactService().insight(tenant=_tenant_for(request), days=days)
        return Response({"insight": text})


@extend_schema(
    tags=["impact"],
    request=ImpactBaselineSerializer,
    responses={200: ImpactBaselineSerializer},
)
class ImpactBaselineView(APIView):
    permission_classes = [IsAuthenticated, HasPlatformPermission]
    required_permissions = {"GET": "impact.view", "PATCH": "impact.manage"}

    def get(self, request: Request) -> Response:
        baseline = ImpactService().get_or_create_baseline(_tenant_for(request))
        return Response(ImpactBaselineSerializer(baseline).data)

    def patch(self, request: Request) -> Response:
        serializer = ImpactBaselineSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        baseline = ImpactService().update_baseline(
            _tenant_for(request), serializer.validated_data
        )
        return Response(ImpactBaselineSerializer(baseline).data)
