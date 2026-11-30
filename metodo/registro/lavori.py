"""Ogni esecuzione dei lavori programmati (Celery) finisce nel registro: quando, quanto è durata, com'è andata
(il valore che il lavoro restituisce) o l'errore completo. Funziona da sola per tutti i lavori, anche futuri."""

from __future__ import annotations

import threading
import time
from typing import Any

from .models import Area, Livello

# Nomi leggibili dei lavori (gli altri compaiono con il nome tecnico).
NOMI = {
    "metodo.importazione.tasks.leggi_casella_ordini": "Lettura casella ordini",
    "metodo.comunicazioni.tasks.ritenta_email_in_coda": "Invio email in coda",
    "metodo.pianificazione.tasks.invia_report_pianificazione": "Report pianificazione",
    "metodo.registro.tasks.pulisci_registro": "Pulizia del registro",
}
# Cosa fa ogni lavoro, e l'interruttore in Configurazione che va tenuto allineato con l'attivazione del lavoro.
DESCRIZIONI = {
    "metodo.importazione.tasks.leggi_casella_ordini": (
        "Legge la casella email degli ordini e importa i file d'ordine allegati.",
        "importazione.lettura_mail_attiva",
    ),
    "metodo.comunicazioni.tasks.ritenta_email_in_coda": (
        "Invia le email rimaste in coda o non partite (notifiche, DDT, report).",
        "",
    ),
    "metodo.pianificazione.tasks.invia_report_pianificazione": (
        "Invia per email il report di pianificazione della produzione ai destinatari configurati "
        "(Clienti committenti → Impostazioni → Indirizzi email; un report per cliente).",
        "pianificazione.report_automatico",
    ),
    "metodo.registro.tasks.pulisci_registro": (
        "Toglie dal registro delle attività le righe più vecchie di 90 giorni (gli errori dopo 180).",
        "",
    ),
}
# Lavori non registrati a ogni giro: l'invio di una singola email (gli errori li registra l'invio stesso).
IGNORATI = {"metodo.comunicazioni.tasks.invia_email"}
# Lavori molto frequenti registrati solo quando hanno fatto qualcosa (risultato diverso da 0) o sono falliti.
SOLO_SE_UTILI = {"metodo.comunicazioni.tasks.ritenta_email_in_coda"}

_inizi: dict[str, float] = {}
_errori: dict[str, str] = {}
_lock = threading.Lock()


def nome(task: str) -> str:
    return NOMI.get(task, task)


def _prima(task_id: str | None = None, task: Any = None, **_: Any) -> None:
    if task is None or task.name in IGNORATI or not task_id:
        return
    with _lock:
        _inizi[task_id] = time.monotonic()


def _errore(task_id: str | None = None, exception: BaseException | None = None, einfo: Any = None, **_: Any) -> None:
    if task_id:
        with _lock:
            _errori[task_id] = str(einfo) if einfo is not None else repr(exception)


def _dopo(task_id: str | None = None, task: Any = None, retval: Any = None, state: str | None = None, **_: Any) -> None:
    if task is None or task.name in IGNORATI or not task_id:
        return
    with _lock:
        inizio = _inizi.pop(task_id, None)
        traccia = _errori.pop(task_id, "")
    durata = time.monotonic() - inizio if inizio is not None else None
    from .servizi import registra

    if state == "FAILURE":
        registra(
            Area.LAVORI,
            Livello.ERRORE,
            f"{nome(task.name)}: non riuscito — {retval!s}"[:300],
            traccia,
            lavoro=task.name,
            durata=durata,
        )
        return
    if task.name in SOLO_SE_UTILI and not retval:
        return
    testo = "" if retval is None else str(retval)
    livello = Livello.INFO if testo.startswith(("saltata", "disattivato")) else Livello.OK
    registra(Area.LAVORI, livello, f"{nome(task.name)}: {testo or 'eseguito'}", lavoro=task.name, durata=durata)


def collega_segnali() -> None:
    try:
        from celery.signals import task_failure, task_postrun, task_prerun
    except ImportError:  # installazione senza Celery
        return
    task_prerun.connect(_prima, weak=False, dispatch_uid="registro_prima")
    task_failure.connect(_errore, weak=False, dispatch_uid="registro_errore")
    task_postrun.connect(_dopo, weak=False, dispatch_uid="registro_dopo")
