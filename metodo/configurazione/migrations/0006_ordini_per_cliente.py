"""Metodo v3: le serie Fast (43) ed Express (42) sono del cliente predefinito (DMG), non più valori di base per
tutti; il nome del Cliente in Azienda non serve più (ogni cliente committente ha il suo nome)."""

from django.db import migrations

SERIE = {"ordini.serie_fast": "43", "ordini.serie_express": "42"}


def avanti(apps, schema_editor):
    ValoreParametro = apps.get_model("configurazione", "ValoreParametro")
    for chiave, valore in SERIE.items():
        # Chi non le aveva cambiate usava il vecchio valore di base: lo si scrive, così resta al predefinito.
        ValoreParametro.objects.get_or_create(chiave=chiave, defaults={"valore": valore})
    ValoreParametro.objects.filter(chiave="azienda.nome_cliente").delete()


class Migration(migrations.Migration):
    dependencies = [("configurazione", "0005_parametri_committente")]

    operations = [migrations.RunPython(avanti, migrations.RunPython.noop)]
