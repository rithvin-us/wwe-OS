from django.db import migrations


def scrub_secrets(apps, schema_editor):
    Tenant = apps.get_model("tenancy", "Tenant")
    for tenant in Tenant.objects.all():
        cfg = tenant.config
        if not isinstance(cfg, dict):
            continue
        cleaned = {
            k: v
            for k, v in cfg.items()
            if not any(
                s in str(k).lower() for s in ("_api_key", "_secret", "_token", "_password")
            )
        }
        if cleaned != cfg:
            tenant.config = cleaned
            tenant.save(update_fields=["config"])


class Migration(migrations.Migration):
    dependencies = [
        ("tenancy", "0002_tenant_config"),
    ]

    operations = [
        migrations.RunPython(scrub_secrets, migrations.RunPython.noop),
    ]
