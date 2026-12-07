from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _sync_permissions(sender, **kwargs) -> None:
    """Idempotently upsert this module's permissions into the shared registry.

    Reuses the platform's Permission model and sync pattern — see
    platform/permissions/apps.py and modules/purchase/backend/apps.py. The
    platform owns the mechanism; the module owns its own vocabulary. Must run
    before `roles` seeds the Owner role (see the MODULE_APPS placement note in
    config/settings.py) so Owner picks these up automatically.
    """
    from permissions.models import Permission

    from hr.backend.permissions.registry import HR_PERMISSIONS

    for definition in HR_PERMISSIONS:
        Permission.objects.update_or_create(
            code=definition.code,
            defaults={"name": definition.name, "category": definition.category},
        )


class HrConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "hr.backend"
    label = "hr"
    verbose_name = "Module · HR"

    def ready(self) -> None:
        post_migrate.connect(_sync_permissions, sender=self)

        from hr.backend import sample

        sample.register()

        # In-memory registration (safe at import; no DB access).
        from audit.redaction import register_redacted_fields

        from hr.backend.approvals import register_approvals
        from hr.backend.search.adapter import register_search

        register_redacted_fields(
            [
                "salary",
                "bank_account",
                "ifsc",
                "ifsc_code",
                "uan",
                "pf_number",
                "esi_number",
                "esic_number",
                "pan",
                "aadhaar",
                "face_embedding",
                "face_embeddings",
                "embedding",
            ]
        )
        register_search()
        register_approvals()
