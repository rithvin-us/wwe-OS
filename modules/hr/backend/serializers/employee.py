"""Employee request/response shaping."""

from __future__ import annotations

from rest_framework import serializers

from hr.backend.models import Employee

_SENSITIVE_TEXT_FIELDS = ("pf_number", "uan", "esic_number", "bank_account", "ifsc_code")


def _mask_value(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 4:
        return "XXXX"
    return f"XXXX{value[-4:]}"


class EmployeeSerializer(serializers.ModelSerializer):
    """Read shape. Age and the Form XXVI age/gender string are derived, never
    stored, so they can never go stale."""

    salary = serializers.FloatField(allow_null=True, read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    age = serializers.IntegerField(read_only=True, allow_null=True)
    age_gender_display = serializers.CharField(read_only=True)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        can_view_sensitive = bool(
            user is not None
            and getattr(user, "is_authenticated", False)
            and (
                getattr(user, "is_superuser", False)
                or user.has_platform_permission("hr.employee.view_sensitive")
            )
        )
        if not can_view_sensitive:
            data["salary"] = None
            for field in _SENSITIVE_TEXT_FIELDS:
                if data.get(field):
                    data[field] = _mask_value(str(data[field]))
        return data

    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_code",
            "employee_name",
            "father_husband_name",
            "gender",
            "dob",
            "address",
            "phone",
            "designation",
            "department",
            "date_of_joining",
            "date_of_leaving",
            "salary",
            "pf_number",
            "uan",
            "esic_number",
            "bank_name",
            "bank_account",
            "ifsc_code",
            "status",
            "skill_category",
            "location",
            "shift",
            "enrolled_at",
            "is_active",
            "age",
            "age_gender_display",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "enrolled_at", "created_at", "updated_at"]
        # face_embedding is deliberately never exposed: it is biometric data.


class EmployeeWriteSerializer(serializers.ModelSerializer):
    salary = serializers.FloatField(required=False, default=0.0)

    class Meta:
        model = Employee
        fields = [
            "employee_code",
            "employee_name",
            "father_husband_name",
            "gender",
            "dob",
            "address",
            "phone",
            "designation",
            "department",
            "date_of_joining",
            "salary",
            "pf_number",
            "uan",
            "esic_number",
            "bank_name",
            "bank_account",
            "ifsc_code",
            "skill_category",
            "location",
            "shift",
        ]


class OffboardEmployeeSerializer(serializers.Serializer):
    """Offboarding takes a leaving date; the employee row itself is kept."""

    date_of_leaving = serializers.DateField()
