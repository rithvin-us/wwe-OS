from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _sync_permissions(sender, **kwargs) -> None:
    """Idempotently upsert this module's permissions into the shared registry.

    Reuses the platform's Permission model and sync pattern — see
    platform/permissions/apps.py. The platform owns the mechanism; the module
    owns its own vocabulary. Must run before `roles` seeds the Owner role
    (see the MODULE_APPS placement note in config/settings.py) so Owner picks
    these up automatically.
    """
    from permissions.models import Permission

    from purchase.backend.permissions.registry import PURCHASE_PERMISSIONS

    for definition in PURCHASE_PERMISSIONS:
        Permission.objects.update_or_create(
            code=definition.code,
            defaults={"name": definition.name, "category": definition.category},
        )


class PurchaseConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "purchase.backend"
    label = "purchase"
    verbose_name = "Module · Purchase"

    def ready(self) -> None:
        post_migrate.connect(_sync_permissions, sender=self)

        from purchase.backend import sample

        sample.register()

        # In-memory registrations (safe at import; no DB access).
        from purchase.backend.approvals import register_approvals
        from purchase.backend.collectible import register_collectible
        from purchase.backend.deadlines import register_deadlines
        from purchase.backend.document_types import register_document_types
        from purchase.backend.ingest_port import register_ingest_port
        from purchase.backend.metadata_provider import register_metadata_provider_for_purchase
        from purchase.backend.reports import register_reports
        from purchase.backend.search.adapter import register_search

        register_search()
        register_reports()
        register_collectible()
        register_document_types()
        register_metadata_provider_for_purchase()
        register_ingest_port()
        register_approvals()
        register_deadlines()

        # Subscribe to this module's own events. Modules may import platform
        # capabilities (audit, notifications) — never the reverse, and never
        # another module directly. This keeps platform/ fully generic.
        from purchase.backend.events import subscribers  # noqa: F401
