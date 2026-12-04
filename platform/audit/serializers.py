from rest_framework import serializers

from audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "tenant",
            "actor",
            "actor_name",
            "action",
            "module",
            "object_type",
            "object_id",
            "ip_address",
            "user_agent",
            "changes",
            "archived",
            "created_at",
        )
        read_only_fields = fields

    def get_actor_name(self, obj: AuditLog) -> str:
        if obj.actor is None:
            approved_by = (
                obj.changes.get("approved_by", {}) if isinstance(obj.changes, dict) else {}
            )
            if isinstance(approved_by, dict) and approved_by.get("to") == "Automatic":
                return "Automatic"
            return "System"
        first = getattr(obj.actor, "first_name", "") or ""
        last = getattr(obj.actor, "last_name", "") or ""
        full = f"{first} {last}".strip()
        return full or obj.actor.username or obj.actor.email
