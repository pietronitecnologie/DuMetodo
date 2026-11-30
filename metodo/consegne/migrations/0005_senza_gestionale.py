"""Sezione Gestionale eliminata: il DDT torna a essere solo il numero del gestionale esterno + file tecnico."""

from django.db import migrations

CAMPI = (
    "numerazione",
    "progressivo",
    "documento",
    "causale",
    "aspetto_beni",
    "colli",
    "peso_kg",
    "trasporto_a_cura",
    "vettore",
    "vettore_indirizzo",
    "porto",
    "inizio_trasporto",
    "note",
)


class Migration(migrations.Migration):
    dependencies = [
        ("consegne", "0004_nome_metodo_v2"),
        ("gestionale", "0005_archivio"),
    ]

    operations = [migrations.RemoveField(model_name="ddt", name=c) for c in CAMPI]
