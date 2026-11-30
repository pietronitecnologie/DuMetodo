"""Eliminazione dei reparti: un reparto mai usato si elimina; uno usato si unisce a un altro reparto.

Ordini, timbrature, richieste materiali e postazioni sono storico (o funzionano solo con un reparto): per eliminare
un reparto che li ha serve un reparto di destinazione, in cui si sposta tutto. Articoli e lavoratori senza
destinazione restano senza reparto. Il codice eliminato si ricorda (``RepartoEliminato``): l'allineamento con il
vecchio Metodo non lo ricrea e manda i suoi dati al reparto di destinazione.
"""

from __future__ import annotations

from typing import Any

from django.db import transaction

from metodo.ordini.servizi import OperazioneNonConsentita

from .models import Reparto, RepartoEliminato
from .permessi import F, ha_permesso


def _usi() -> list[tuple[str, Any, str, bool]]:
    """(etichetta, modello, campo, serve una destinazione)."""
    from metodo.anagrafica.models import Articolo
    from metodo.magazzino.models import RichiestaMateriale
    from metodo.ordini.models import Ordine
    from metodo.timbrature.models import Lavoratore, Postazione, Timbratura

    return [
        ("ordini", Ordine, "reparto", True),
        ("timbrature", Timbratura, "reparto", True),
        ("richieste materiali", RichiestaMateriale, "reparto", True),
        ("postazioni di timbratura", Postazione, "reparto", True),
        ("articoli", Articolo, "reparto", False),
        ("lavoratori (reparto abituale)", Lavoratore, "reparto", False),
    ]


def usi(reparto: Reparto) -> list[dict[str, Any]]:
    """Dove è usato il reparto: solo le voci con almeno un record."""
    out = []
    for etichetta, modello, campo, obbligatoria in _usi():
        n = modello.objects.filter(**{campo: reparto}).count()
        if n:
            out.append({"etichetta": etichetta, "n": n, "serve_destinazione": obbligatoria})
    return out


@transaction.atomic
def elimina(utente: Any, reparto_id: int, destinazione_id: int | None = None) -> str:
    if not ha_permesso(utente, F.REPARTI):
        raise OperazioneNonConsentita("Non hai il permesso di gestire i reparti.")
    reparto = Reparto.objects.select_for_update().get(pk=reparto_id)
    destinazione = None
    if destinazione_id:
        if destinazione_id == reparto.pk:
            raise OperazioneNonConsentita("Il reparto di destinazione deve essere un altro.")
        destinazione = Reparto.objects.filter(pk=destinazione_id).first()
        if destinazione is None:
            raise OperazioneNonConsentita("Reparto di destinazione non valido.")
    bloccanti = [u for u in usi(reparto) if u["serve_destinazione"]]
    if bloccanti and destinazione is None:
        elenco = ", ".join(f"{u['n']} {u['etichetta']}" for u in bloccanti)
        raise OperazioneNonConsentita(
            f"Il reparto {reparto.nome} è usato da {elenco}: scegli il reparto in cui spostarli, oppure disattivalo."
        )
    spostati = []
    for etichetta, modello, campo, _ in _usi():
        n = modello.objects.filter(**{campo: reparto}).update(**{campo: destinazione})
        if n:
            spostati.append(f"{n} {etichetta}")
    if destinazione is not None:
        # Le aree dei clienti (Metodo v3) e la capacità non si sommano: restano quelle della destinazione.
        RepartoEliminato.objects.filter(sostituito_da=reparto).update(sostituito_da=destinazione)
    RepartoEliminato.objects.update_or_create(
        codice=reparto.codice,
        defaults={"nome": reparto.nome, "sostituito_da": destinazione, "eliminato_da": utente},
    )
    _aggiorna_configurazione(reparto.codice, destinazione.codice if destinazione else None, utente)
    nome = reparto.nome
    reparto.delete()
    if destinazione is None:
        return f"Reparto {nome} eliminato." + (f" Rimasti senza reparto: {', '.join(spostati)}." if spostati else "")
    return f"Reparto {nome} eliminato" + (
        f": spostati in {destinazione.nome} {', '.join(spostati)}." if spostati else "."
    )


def _nuovi_valori(leggi: Any, codice: str, nuovo: str | None) -> dict[str, Any]:
    valori: dict[str, Any] = {}
    if (leggi("anagrafica.reparto_nuovi_articoli") or "").strip().upper() == codice.upper():
        valori["anagrafica.reparto_nuovi_articoli"] = nuovo or ""
    codici = [c.strip() for c in (leggi("magazzino.reparti_richieste") or "").split(",") if c.strip()]
    if any(c.upper() == codice.upper() for c in codici):
        sostituiti = [nuovo if c.upper() == codice.upper() else c for c in codici]
        valori["magazzino.reparti_richieste"] = ", ".join(dict.fromkeys(c for c in sostituiti if c))
    return valori


def _aggiorna_configurazione(codice: str, nuovo: str | None, utente: Any) -> None:
    """I parametri che indicano reparti per codice passano al reparto di destinazione (o lo perdono): quelli
    generali (del predefinito) e quelli propri di ogni cliente committente."""
    from metodo.committenti.models import Committente
    from metodo.configurazione import servizi as config

    valori = _nuovi_valori(config.leggi, codice, nuovo)
    if valori:
        config.scrivi_molti(valori, utente)
    for c in Committente.objects.all():
        propri = {
            k: v
            for k, v in _nuovi_valori(lambda k, c=c: config.leggi(k, c), codice, nuovo).items()
            if config.ha_valore_proprio(k, c)
        }
        if propri:
            config.scrivi_committente(c, propri, utente)
