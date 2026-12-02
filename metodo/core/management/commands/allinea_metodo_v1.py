"""Allineamento verso il vecchio Metodo (v1): dopo il passaggio a v3, v3 è il riferimento e Metodo resta in
consultazione. Riporta in Metodo ordini, righe, note condivise e storico delle scadenze cambiati in v3.

    export METODO_DB_URL='postgres://utente:password@host:5432/metodo'   # utente con permesso di scrittura
    python manage.py allinea_metodo_v1 --prova       # mostra cosa cambierebbe, senza scrivere niente
    python manage.py allinea_metodo_v1 --conferma    # la prima volta: v3 diventa il riferimento
    python manage.py allinea_metodo_v1               # le volte successive
    python manage.py allinea_metodo_v1 --dal-anno 2025

Dopo il primo allineamento verso Metodo, l'allineamento da Metodo (preleva_da_metodo) si rifiuta: riporterebbe in
v3 i dati vecchi di Metodo.
"""

import os
import time
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from metodo.migrazione.riporto import GIORNI, Riporto, RiportoNonPossibile, riporto_attivo

from .preleva_da_metodo import _nel_registro, controlla_url


class Command(BaseCommand):
    help = "Allinea il vecchio Metodo (v1) con v3: ordini, righe, note e storico scadenze cambiati in v3."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--db", default=os.environ.get("METODO_DB_URL", ""), help="URL PostgreSQL di Metodo")
        parser.add_argument("--prova", action="store_true", help="Mostra cosa cambierebbe senza scrivere niente")
        parser.add_argument(
            "--conferma",
            action="store_true",
            help="Necessario la prima volta: da qui in poi vale v3 e l'allineamento da Metodo viene bloccato",
        )
        parser.add_argument(
            "--giorni", type=int, default=GIORNI, help=f"Ordini degli ultimi N giorni (default {GIORNI})"
        )
        parser.add_argument("--dal-anno", type=int, help="Anche gli ordini degli anni precedenti, da questo anno")

    def handle(self, *args: Any, **opts: Any) -> None:
        if not opts["db"]:
            raise CommandError("Indica il database di Metodo con --db o con la variabile METODO_DB_URL.")
        controlla_url(opts["db"])
        prima_volta = not riporto_attivo()
        if prima_volta and not (opts["prova"] or opts["conferma"]):
            raise CommandError(
                "È il primo allineamento verso Metodo: da qui in poi vale v3 e Metodo resta in consultazione "
                "(l'allineamento da Metodo verso v3 verrà bloccato). Prova prima con --prova, poi conferma con "
                "--conferma."
            )
        if opts["prova"]:
            self.stdout.write(self.style.WARNING("PROVA: nessuna modifica verrà salvata, né in Metodo né in v3."))
        inizio = time.monotonic()
        riporto = Riporto(
            opts["db"],
            prova=opts["prova"],
            dal_anno=opts["dal_anno"],
            giorni=max(opts["giorni"], 0),
            scrivi=lambda m: self.stdout.write(f"[{timezone.localtime():%H:%M:%S}] {m}"),
        )
        try:
            conteggi = riporto.esegui()
        except RiportoNonPossibile as exc:
            if not opts["prova"]:
                _nel_registro("Allineamento verso Metodo v1: non riuscito", str(exc), errore=True)
            raise CommandError(str(exc)) from exc
        except Exception:
            import traceback

            if not opts["prova"]:
                _nel_registro("Allineamento verso Metodo v1: errore", traceback.format_exc(), errore=True)
            raise
        riassunto = "\n".join(f"  {k}: {v}" for k, v in sorted(conteggi.items())) or "  nessuna differenza"
        self.stdout.write(riassunto)
        if opts["prova"]:
            self.stdout.write(self.style.WARNING("Prova finita: niente è stato scritto."))
            return
        _nel_registro(
            f"Allineamento verso Metodo v1 completato: {conteggi.get('ordini aggiornati in Metodo', 0)} ordini "
            f"aggiornati, {conteggi.get('ordini creati in Metodo', 0)} creati",
            riassunto,
            durata=time.monotonic() - inizio,
        )
        self.stdout.write(self.style.SUCCESS("Metodo (v1) allineato con v3."))
