"""Funzioni attivabili per cliente committente (Clienti committenti → Funzioni).

Ogni voce del menu delle sezioni Produzione, Spedizioni, Magazzino, Report e Utilità si accende o si spegne per
ciascun committente. Spenta per un cliente, la voce sparisce dal menu quando si lavora su quel cliente e le sue
pagine (l'indirizzo della voce e tutto quello che sta sotto) rispondono «funzione non attiva».

Con «Tutti i clienti» una funzione è disponibile se è attiva per almeno uno dei committenti dell'utente.

Funzioni solo per alcuni clienti: si aggiungono a ``SPECIFICHE`` con ``di_base=False`` (spente per tutti, si
accendono dalla pagina Funzioni per i clienti che le usano) e la loro voce di menu in ``core/menu.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import Any

from django.urls import NoReverseMatch, reverse

SEZIONI = ("Produzione", "Spedizioni", "Magazzino", "Report", "Utilità")
# Indispensabili: non si spengono (senza l'elenco ordini non si apre nemmeno un ordine).
SEMPRE_ATTIVE = {"ordini:lista"}


@dataclass(frozen=True)
class FunzioneCliente:
    codice: str  # nome dell'URL della voce di menu
    sezione: str
    etichetta: str
    di_base: bool = True  # attiva per i committenti che non hanno una scelta propria


# Funzioni fatte per alcuni clienti (spente di base). Esempio:
#   FunzioneCliente("report:report_abb", "Report", "Report qualità ABB", di_base=False)
SPECIFICHE: tuple[FunzioneCliente, ...] = ()


@cache
def registro() -> tuple[FunzioneCliente, ...]:
    from metodo.core.menu import MENU

    elenco = [
        FunzioneCliente(v.url, s.titolo, v.etichetta, di_base=_di_base(v.url))
        for s in MENU
        if s.titolo in SEZIONI
        for v in s.voci
        if v.url not in SEMPRE_ATTIVE
    ]
    visti = {f.codice for f in elenco}
    return (*elenco, *(f for f in SPECIFICHE if f.codice not in visti))


def _di_base(codice: str) -> bool:
    return next((f.di_base for f in SPECIFICHE if f.codice == codice), True)


@cache
def per_codice() -> dict[str, FunzioneCliente]:
    return {f.codice: f for f in registro()}


def attiva(committente: Any, codice: str) -> bool:
    f = per_codice().get(codice)
    if f is None:
        return True  # non è una funzione per cliente
    scelte = getattr(committente, "funzioni", None) or {}
    return bool(scelte.get(codice, f.di_base))


def attiva_per_qualcuno(committenti: list[Any], codice: str) -> bool:
    return codice not in per_codice() or any(attiva(c, codice) for c in committenti)


@cache
def _percorsi() -> list[tuple[str, str]]:
    """(indirizzo, codice) delle funzioni, dal più lungo: vince la voce più specifica."""
    out = []
    for f in registro():
        try:
            out.append((reverse(f.codice), f.codice))
        except NoReverseMatch:
            continue
    from metodo.core.menu import MENU

    for s in MENU:  # anche le voci sempre attive: un loro sotto-indirizzo non va attribuito ad altre voci
        for v in s.voci:
            if v.url in SEMPRE_ATTIVE:
                try:
                    out.append((reverse(v.url), v.url))
                except NoReverseMatch:
                    continue
    return sorted(out, key=lambda x: len(x[0]), reverse=True)


def funzione_del_percorso(percorso: str) -> str | None:
    return next((codice for url, codice in _percorsi() if percorso.startswith(url)), None)


def salva(committente: Any, attive: set[str]) -> None:
    """Le scelte della pagina Funzioni: si salvano solo quelle diverse dal valore di base."""
    committente.funzioni = {f.codice: f.codice in attive for f in registro() if (f.codice in attive) != f.di_base}
    committente.save(update_fields=["funzioni", "aggiornato_il"])


def ambito(request: Any) -> list[Any]:
    """I committenti su cui l'utente sta lavorando: quello scelto in alto, oppure tutti i suoi."""
    from . import servizi

    c = servizi.corrente(request)
    return [c] if c is not None else list(servizi.accessibili(request.user))


class FunzioniClienteMiddleware:
    """Le pagine di una funzione spenta per il cliente (o per tutti i clienti dell'utente) non si aprono."""

    def __init__(self, get_response: Any) -> None:
        self.get_response = get_response

    def __call__(self, request: Any) -> Any:
        if getattr(request, "user", None) is not None and request.user.is_authenticated:
            codice = funzione_del_percorso(request.path)
            if codice is not None and codice in per_codice():
                committenti = ambito(request)
                if committenti and not attiva_per_qualcuno(committenti, codice):
                    return _non_attiva(request, per_codice()[codice], committenti)
        return self.get_response(request)


def _non_attiva(request: Any, f: FunzioneCliente, committenti: list[Any]) -> Any:
    from django.http import HttpResponse
    from django.shortcuts import render

    nomi = ", ".join(c.nome for c in committenti)
    if getattr(request, "htmx", False):
        return HttpResponse(f"«{f.etichetta}» non è attiva per {nomi}.", status=403)
    return render(
        request, "committenti/funzione_non_attiva.html", {"funzione": f, "committenti": committenti}, status=403
    )


COOKIE_CLIENTE = "dm_cliente"


class ClienteCorrenteMiddleware:
    """Scrive in un cookie leggibile dalla pagina il cliente su cui si lavora (id, oppure «tutti»).

    Il cliente scelto vale per tutta la sessione, quindi per tutte le schede del browser o del client desktop:
    metodo.js confronta il cookie con il cliente della pagina e, se in un'altra scheda si è passati a un altro
    cliente, avvisa e blocca le azioni finché la pagina non viene ricaricata."""

    def __init__(self, get_response: Any) -> None:
        self.get_response = get_response

    def __call__(self, request: Any) -> Any:
        risposta = self.get_response(request)
        if getattr(request, "user", None) is None or not request.user.is_authenticated:
            return risposta
        from . import servizi

        if servizi.accessibili(request.user).count() <= 1:
            return risposta
        c = servizi.corrente(request)
        valore = str(c.pk) if c is not None else "tutti"
        if request.COOKIES.get(COOKIE_CLIENTE) != valore:
            risposta.set_cookie(COOKIE_CLIENTE, valore, samesite="Lax", secure=request.is_secure(), httponly=False)
        return risposta
