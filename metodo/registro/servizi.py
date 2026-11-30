"""Scrivere nel registro delle attività. Non deve mai far fallire l'operazione che registra."""

from __future__ import annotations

import datetime as dt
import logging

from django.db import transaction
from django.utils import timezone

from .models import Area, Attivita, Livello

logger = logging.getLogger(__name__)
CONSERVA_GIORNI = 90


def registra(
    area: str,
    livello: str,
    titolo: str,
    dettaglio: str = "",
    *,
    lavoro: str = "",
    durata: float | None = None,
    collegamento: str = "",
) -> Attivita | None:
    """Aggiunge una riga al registro. Un errore di scrittura finisce nel log del server, mai all'operazione."""
    try:
        with transaction.atomic():  # un errore qui annulla solo questa riga, non la transazione di chi chiama
            return Attivita.objects.create(
                area=area,
                livello=livello,
                titolo=titolo[:300],
                dettaglio=(dettaglio or "")[:20000],
                lavoro=lavoro[:150],
                durata=durata,
                collegamento=collegamento[:300],
            )
    except Exception:
        logger.exception("Registro delle attività: riga non scritta (%s)", titolo)
        return None


def pulisci(giorni: int = CONSERVA_GIORNI) -> int:
    """Toglie le righe più vecchie di ``giorni`` giorni (gli errori si tengono il doppio)."""
    adesso = timezone.now()
    vecchie = Attivita.objects.filter(momento__lt=adesso - dt.timedelta(days=giorni)).exclude(livello=Livello.ERRORE)
    n, _ = vecchie.delete()
    m, _ = Attivita.objects.filter(momento__lt=adesso - dt.timedelta(days=giorni * 2)).delete()
    return n + m


__all__ = ["Area", "Livello", "pulisci", "registra"]
