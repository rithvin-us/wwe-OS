"""One DC number per company.

Before the constraint is added, any number already used twice is kept on the
oldest challan and the later copies are renamed `<number> (duplicate 2)`,
`(duplicate 3)` and so on, so the migration cannot fail on existing data and
nothing is deleted. Each rename is printed so the operator can review it; the
stored PDFs keep the number they were printed with.
"""

from django.db import migrations, models
from django.db.models import Count


def rename_duplicates(apps, schema_editor):
    challan = apps.get_model("assets", "DeliveryChallan")
    dupes = (
        challan.objects.values("tenant_id", "dc_number")
        .annotate(n=Count("id"))
        .filter(n__gt=1)
    )
    for row in dupes:
        copies = challan.objects.filter(
            tenant_id=row["tenant_id"], dc_number=row["dc_number"]
        ).order_by("created_at", "id")
        for index, dc in enumerate(copies[1:], start=2):
            new_number = f"{row['dc_number']} (duplicate {index})"[:120]
            print(f"  DC {dc.id}: renamed duplicate {row['dc_number']!r} to {new_number!r}")
            dc.dc_number = new_number
            dc.save(update_fields=["dc_number"])


class Migration(migrations.Migration):
    dependencies = [
        ("assets", "0005_deliverychallan_verification_hash"),
    ]

    operations = [
        migrations.RunPython(rename_duplicates, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="deliverychallan",
            constraint=models.UniqueConstraint(
                fields=("tenant", "dc_number"), name="uniq_assets_dc_number_per_tenant"
            ),
        ),
    ]
