from __future__ import annotations

from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _sync_permissions(sender, **kwargs) -> None:
    from permissions.models import Permission

    for code, name in (
        ("impact.view", "View operations impact metrics and reports"),
        ("impact.manage", "Configure operations impact baselines"),
    ):
        Permission.objects.update_or_create(
            code=code,
            defaults={"name": name, "category": "Impact"},
        )


class ImpactConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "impact"
    verbose_name = "Platform · Impact"

    def ready(self) -> None:
        post_migrate.connect(_sync_permissions, sender=self)
        from impact.reports import register_reports
        from impact.subscribers import register_subscribers

        register_subscribers()
        register_reports()
