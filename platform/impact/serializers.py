from __future__ import annotations

from rest_framework import serializers

from impact.models import ImpactBaseline


class ImpactBaselineSerializer(serializers.ModelSerializer):
    has_any = serializers.BooleanField(read_only=True)

    class Meta:
        model = ImpactBaseline
        fields = (
            "bill_minutes",
            "invoice_minutes",
            "attendance_minutes",
            "payroll_minutes",
            "has_any",
            "updated_at",
        )
        read_only_fields = ("has_any", "updated_at")
