"""Metodo v3: unisce i reparti eliminati (da Metodo v2) con i flussi per committente."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0007_reparti_eliminati"),
        ("core", "0008_flusso_committenti"),
    ]

    operations = []
