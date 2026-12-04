from __future__ import annotations

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from shared.exceptions import ValidationError
from shared.permissions import HasPlatformPermission
from shared.views import ReadOnlyModelViewSet
from storage.services import StorageService

from audit.models import AuditLog
from audit.serializers import AuditLogSerializer
from audit.services import AuditService

VOICE_NOTE_ALLOWED_TYPES = {"audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav"}


class AuditLogViewSet(ReadOnlyModelViewSet):
    """Read-only audit trail. Archive is the only mutation permitted."""

    serializer_class = AuditLogSerializer
    permission_classes = ReadOnlyModelViewSet.permission_classes + [HasPlatformPermission]
    required_permissions = {
        "list": "audit.view",
        "retrieve": "audit.view",
        "export": "audit.view",
        "archive": "audit.archive",
    }
    search_fields = ("action", "module", "object_type", "object_id")
    ordering_fields = ("created_at", "action", "module")
    filterset_fields = {
        "module": ["exact", "in"],
        "action": ["exact"],
        "archived": ["exact"],
        "actor": ["exact"],
        # Cross-reference: every entry for one record, e.g. all activity on
        # a single purchase bill (object_type=PurchaseBill&object_id=<id>).
        "object_type": ["exact"],
        "object_id": ["exact"],
        "created_at": ["gte", "lte"],
    }

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AuditLog.objects.none()
        user = self.request.user
        qs = AuditLog.objects.select_related("actor").all()
        if not user.is_superuser and user.tenant_id is not None:
            qs = qs.filter(tenant_id=user.tenant_id)
        return qs

    @action(detail=True, methods=["post"])
    def archive(self, request: Request, pk=None) -> Response:
        entry = self.get_object()
        entry.archive()
        return Response({"detail": "Audit record archived."})

    @action(detail=False, methods=["get"])
    def export(self, request: Request) -> HttpResponse:
        from reporting.models import ExportFormat
        from reporting.services import ReportService
        from tenancy.services import TenancyService

        from audit.reports import build_audit_report_spec

        export_format = (request.query_params.get("export_format") or ExportFormat.CSV).lower()
        if export_format not in (ExportFormat.CSV, ExportFormat.XLSX):
            raise ValidationError(detail={"export_format": ["Must be 'csv' or 'xlsx'."]})

        tenant = (
            getattr(request.user, "tenant", None)
            or TenancyService().resolve_existing_default_tenant()
        )
        filters = {
            "module": request.query_params.get("module") or "",
            "action": request.query_params.get("action") or "",
            "archived": request.query_params.get("archived") or "",
            "date_from": request.query_params.get("date_from") or "",
            "date_to": request.query_params.get("date_to") or "",
        }
        spec = build_audit_report_spec(tenant, filters)
        payload, content_type, filename = ReportService().render(
            spec, export_format, tenant=tenant, actor=request.user
        )
        response = HttpResponse(payload, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class VoiceNoteView(APIView):
    """Log a spoken quick-note to the Business Timeline.

    Stores the clip via the storage capability, then writes a plain audit
    entry describing it — the same feed /timeline and the dashboard's
    "Recent activity" already read, so a voice note shows up there like any
    other business event with no separate surface to build.
    """

    permission_classes = [IsAuthenticated, HasPlatformPermission]
    required_permissions = "audit.write"
    parser_classes = [MultiPartParser]

    @extend_schema(
        tags=["audit"],
        request=OpenApiTypes.BINARY,
        responses={201: OpenApiTypes.OBJECT},
    )
    def post(self, request: Request) -> Response:
        audio = request.FILES.get("audio")
        if not audio:
            raise ValidationError(detail={"audio": ["An audio file is required."]})

        stored = StorageService().store(
            data=audio.read(),
            filename=audio.name or "voice-note.webm",
            content_type=audio.content_type or "audio/webm",
            module="audit",
            category="voice-note",
            uploaded_by=request.user,
            allowed_types=VOICE_NOTE_ALLOWED_TYPES,
        )
        audio_url = StorageService().signed_url(stored, expires_seconds=3600)

        duration_ms = int(request.data.get("duration_ms") or 0)
        minutes, seconds = divmod(duration_ms // 1000, 60)

        entry = AuditService().record(
            action="note.voice_logged",
            module="notes",
            object_type="VoiceNote",
            object_id=str(stored.id),
            changes={
                "title": f"Voice note ({minutes}:{seconds:02d})",
                "audio_key": stored.key,
                "duration_ms": duration_ms,
            },
            actor=request.user,
        )
        return Response({**AuditLogSerializer(entry).data, "audio_url": audio_url}, status=201)
