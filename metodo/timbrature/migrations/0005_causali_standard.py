"""Causali di assenza più usate (si modificano o si aggiungono da Timbrature → Causali di assenza)."""

from django.db import migrations

CAUSALI = [
    # codice, nome, retribuita
    ("FER", "Ferie", True),
    ("ROL", "Permesso ROL", True),
    ("EXF", "Ex festività", True),
    ("BOR", "Banca ore", True),
    ("RIP", "Riposo compensativo", True),
    ("MAL", "Malattia", True),
    ("MAF", "Malattia del figlio", False),
    ("INF", "Infortunio", True),
    ("H104", "Permesso legge 104", True),
    ("MAT", "Maternità / paternità obbligatoria", True),
    ("CPA", "Congedo parentale", False),
    ("CMA", "Congedo matrimoniale", True),
    ("LUT", "Lutto / grave infermità familiare", True),
    ("DON", "Donazione sangue", True),
    ("VIS", "Visita medica", True),
    ("STU", "Diritto allo studio (150 ore)", True),
    ("SIN", "Permesso sindacale", True),
    ("ELE", "Permesso elettorale / seggio", True),
    ("FOR", "Formazione", True),
    ("TRA", "Trasferta", True),
    ("CIG", "Cassa integrazione", False),
    ("SCI", "Sciopero", False),
    ("ASP", "Aspettativa non retribuita", False),
    ("PNR", "Permesso non retribuito", False),
    ("AIN", "Assenza ingiustificata", False),
]


def crea(apps, schema_editor):
    Causale = apps.get_model("timbrature", "Causale")
    for i, (codice, nome, retribuita) in enumerate(CAUSALI):
        Causale.objects.get_or_create(codice=codice, defaults={"nome": nome, "retribuita": retribuita, "ordine": i})


class Migration(migrations.Migration):
    dependencies = [("timbrature", "0004_giustificativi")]
    operations = [migrations.RunPython(crea, migrations.RunPython.noop)]
