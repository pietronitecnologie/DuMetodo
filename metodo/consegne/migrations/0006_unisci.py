"""Metodo v3: unisce il committente su bolle e DDT con l'eliminazione del Gestionale.

Le migrazioni del Gestionale sono identiche a quelle di Metodo v2, così una base dati v2 (Gestionale già
eliminato) passa a v3 senza problemi; quelle v3 del committente si applicano dopo, in qualunque ordine.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("consegne", "0005_committente"),
        ("consegne", "0005_senza_gestionale"),
    ]

    operations = []
