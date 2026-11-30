"""Prima di eliminare la sezione Gestionale: copia di sicurezza dei dati in un file JSON.

Fatture, righe, numerazioni, DDT emessi da Metodo v2 (con i dati di legge) e dati fiscali della configurazione
finiscono in ``MEDIA_ROOT/archivio/gestionale-AAAAMMGG-HHMMSS.json``. Se non c'è niente, nessun file.
"""

import datetime as dt
import json
from pathlib import Path

from django.conf import settings
from django.db import migrations


def archivia(apps, schema_editor):
    dati = {
        "numerazioni": list(apps.get_model("gestionale", "Numerazione").objects.values()),
        "numeratori": list(apps.get_model("gestionale", "Numeratore").objects.values()),
        "fatture": list(apps.get_model("gestionale", "Fattura").objects.values()),
        "righe_fattura": list(apps.get_model("gestionale", "RigaFattura").objects.values()),
        "ddt_emessi_da_metodo_v2": list(
            apps.get_model("consegne", "DDT").objects.filter(origine="DUM").defer("file_contenuto").values(
                *[
                    f.name if not f.is_relation else f.attname
                    for f in apps.get_model("consegne", "DDT")._meta.concrete_fields
                    if f.name != "file_contenuto"
                ]
            )
        ),
        "dati_fiscali": list(
            apps.get_model("configurazione", "ValoreParametro")
            .objects.filter(chiave__startswith="gestionale.")
            .values("chiave", "valore")
        ),
    }
    if not dati["fatture"] and not dati["ddt_emessi_da_metodo_v2"] and not dati["dati_fiscali"]:
        return
    cartella = Path(settings.MEDIA_ROOT) / "archivio"
    cartella.mkdir(parents=True, exist_ok=True)
    nome = cartella / f"gestionale-{dt.datetime.now():%Y%m%d-%H%M%S}.json"
    nome.write_text(json.dumps(dati, default=str, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n  Gestionale eliminato: dati archiviati in {nome}")


class Migration(migrations.Migration):
    dependencies = [
        ("gestionale", "0005_committente"),  # Metodo v3: dopo il committente su fatture e DDT
        ("consegne", "0005_committente"),
        ("configurazione", "0004_parametri_segreti"),
    ]

    operations = [migrations.RunPython(archivia, migrations.RunPython.noop)]
