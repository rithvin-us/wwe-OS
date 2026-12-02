from __future__ import annotations

from typing import Any

from rest_framework import serializers

from tenancy.models import CompanyProfile, Tenant

SECRET_CONFIG_KEYS = frozenset(
    {
        "gemini_api_key",
        "openai_api_key",
        "anthropic_api_key",
        "telegram_bot_token",
        "smtp_password",
        "email_ingest_webhook_secret",
        "face_ai_api_key",
    }
)


def is_secret_config_key(key: str) -> bool:
    low = key.lower()
    return low in SECRET_CONFIG_KEYS or any(
        suffix in low for suffix in ("_api_key", "_secret", "_token", "_password")
    )


def scrub_secret_config(config: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(config, dict):
        return {}
    return {k: v for k, v in config.items() if not is_secret_config_key(str(k))}


class TenantSettingsSerializer(serializers.ModelSerializer):
    """The company basics the operator may edit — never slug/status/is_active,
    which are lifecycle-controlled, and never plaintext secrets."""

    class Meta:
        model = Tenant
        fields = ("id", "name", "timezone", "currency", "locale", "status", "created_at", "config")
        read_only_fields = ("id", "status", "created_at")

    def validate_config(self, value: Any) -> dict[str, Any]:
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("Config must be a JSON object.")
        rejected = sorted(str(k) for k in value if is_secret_config_key(str(k)) and value.get(k))
        if rejected:
            raise serializers.ValidationError(
                "Secrets must use environment variables, not tenant config: " + ", ".join(rejected)
            )
        return scrub_secret_config(value)

    def to_representation(self, instance: Tenant) -> dict[str, Any]:
        data = super().to_representation(instance)
        data["config"] = scrub_secret_config(data.get("config"))
        return data


class CompanyProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyProfile
        fields = (
            "id",
            "tenant",
            "legal_name",
            "registration_number",
            "contact_email",
            "phone",
            "address_line1",
            "address_line2",
            "city",
            "state",
            "postal_code",
            "country",
            "branding",
        )
        # tenant is fixed by the view (the caller's own) — never reassignable
        # through the request body.
        read_only_fields = ("id", "tenant")
