"""Moves the invoice number counters into the platform `sequences` capability.

Each `finance_invoice_sequence` row becomes a `sequences_sequence` row keyed
`finance.invoice/<financial year>`, then the old table is dropped. Numbering
also reconciles against the highest invoice saved, so even a lost counter
could not hand out a number twice.
"""

from django.db import migrations


def copy_counters(apps, schema_editor):
    Old = apps.get_model("finance", "InvoiceNumberSequence")
    Sequence = apps.get_model("sequences", "Sequence")
    for row in Old._base_manager.all():
        seq, _created = Sequence._base_manager.get_or_create(
            tenant_id=row.tenant_id,
            key=f"finance.invoice/{row.financial_year}",
            defaults={"last_number": row.last_number},
        )
        if seq.last_number < row.last_number:
            seq.last_number = row.last_number
            seq.save(update_fields=["last_number"])


def copy_counters_back(apps, schema_editor):
    Old = apps.get_model("finance", "InvoiceNumberSequence")
    Sequence = apps.get_model("sequences", "Sequence")
    for seq in Sequence._base_manager.filter(key__startswith="finance.invoice/"):
        Old._base_manager.update_or_create(
            tenant_id=seq.tenant_id,
            financial_year=seq.key.removeprefix("finance.invoice/"),
            defaults={"last_number": seq.last_number},
        )


class Migration(migrations.Migration):
    dependencies = [
        ("finance", "0004_invoice_source_invoice_source_file_and_more"),
        ("sequences", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(copy_counters, copy_counters_back),
        migrations.RemoveConstraint(
            model_name="invoicenumbersequence",
            name="uniq_finance_sequence_per_year",
        ),
        migrations.DeleteModel(
            name="InvoiceNumberSequence",
        ),
    ]
