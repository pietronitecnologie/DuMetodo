"""Eliminazione delle tabelle e dei dati fiscali della sezione Gestionale (archiviati dalla 0005)."""

from django.db import migrations


def togli_parametri(apps, schema_editor):
    apps.get_model("configurazione", "ValoreParametro").objects.filter(chiave__startswith="gestionale.").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("gestionale", "0005_archivio"),
        ("consegne", "0005_senza_gestionale"),
    ]

    operations = [
        migrations.RunPython(togli_parametri, migrations.RunPython.noop),
        migrations.DeleteModel(name="RigaFattura"),
        migrations.DeleteModel(name="Fattura"),
        migrations.DeleteModel(name="Numeratore"),
        migrations.DeleteModel(name="Numerazione"),
    ]
