"""Utilità «Reparto degli articoli»: per gli articoli senza reparto propone quello degli ordini che li contengono.

Il reparto di un ordine è quello impostato sull'ordine oppure, se manca, quello che si deduce dall'appendice
(CL = Conto lavoro, T = Pulsanti, R = Elettronica: come nel resto di Metodo v2). Il suggerimento è il reparto
più frequente tra gli ordini dell'articolo; l'utente lo accetta (o ne sceglie un altro) e solo allora viene
salvato nell'anagrafica.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from django.db import transaction
from django.db.models import Count

from metodo.anagrafica.models import Articolo
from metodo.core.models import Reparto
from metodo.core.permessi import F, ha_permesso
from metodo.ordini.models import Ordine, RigaOrdine, StatoRiga
from metodo.ordini.servizi import OperazioneNonConsentita


@dataclass
class Proposta:
    codice: str
    descrizione: str = ""
    in_anagrafica: bool = True
    ordini: int = 0
    conteggi: Counter[int] = field(default_factory=Counter)  # reparto → numero di ordini
    ultimo_ordine: Ordine | None = None

    @property
    def suggerito(self) -> int | None:
        return self.conteggi.most_common(1)[0][0] if self.conteggi else None

    @property
    def unanime(self) -> bool:
        return len(self.conteggi) == 1 and sum(self.conteggi.values()) == self.ordini

    @property
    def concordi(self) -> int:
        return self.conteggi.most_common(1)[0][1] if self.conteggi else 0


def reparto_da_appendice(appendice: str, per_nome: dict[str, int]) -> int | None:
    nome = Ordine(appendice=appendice or "").reparto_da_appendice
    return per_nome.get(nome.lower()) if nome else None


def codici_senza_reparto(cerca: str = "") -> list[tuple[str, str, bool]]:
    """(codice, descrizione, in anagrafica) degli articoli senza reparto: quelli in anagrafica e i codici usati
    nelle righe d'ordine che in anagrafica non ci sono ancora."""
    anagrafica = Articolo.objects.filter(reparto__isnull=True)
    righe = RigaOrdine.objects.filter(stato=StatoRiga.ATTIVA).exclude(articolo__in=Articolo.objects.values("codice"))
    if cerca:
        anagrafica = anagrafica.filter(codice__icontains=cerca)
        righe = righe.filter(articolo__icontains=cerca)
    elenco = [(c, d, True) for c, d in anagrafica.values_list("codice", "descrizione")]
    elenco += [(c, "", False) for c in righe.values_list("articolo", flat=True).distinct() if c and c != "?"]
    return sorted(elenco)


def proposte(codici: list[tuple[str, str, bool]]) -> list[Proposta]:
    """Il reparto suggerito per ogni codice, dagli ordini (non annullati) che lo contengono."""
    per_codice = {c: Proposta(c, d, a) for c, d, a in codici}
    if not per_codice:
        return []
    per_nome = {n.lower(): pk for pk, n in Reparto.objects.filter(attivo=True).values_list("pk", "nome")}
    ordini_per_codice: dict[str, set[int]] = defaultdict(set)
    ultimo: dict[str, int] = {}
    for r in (
        RigaOrdine.objects.filter(articolo__in=list(per_codice), stato=StatoRiga.ATTIVA)
        .values("articolo", "ordine_id", "ordine__reparto_id", "ordine__appendice")
        .distinct()
    ):
        p = per_codice[r["articolo"]]
        if r["ordine_id"] in ordini_per_codice[p.codice]:
            continue
        ordini_per_codice[p.codice].add(r["ordine_id"])
        p.ordini += 1
        ultimo[p.codice] = max(ultimo.get(p.codice, 0), r["ordine_id"])
        reparto = r["ordine__reparto_id"] or reparto_da_appendice(r["ordine__appendice"], per_nome)
        if reparto:
            p.conteggi[reparto] += 1
    ordini = Ordine.objects.in_bulk(list(ultimo.values()))
    for codice, pk in ultimo.items():
        per_codice[codice].ultimo_ordine = ordini.get(pk)
    return list(per_codice.values())


@transaction.atomic
def assegna(utente: Any, scelte: dict[str, int]) -> int:
    """Salva il reparto scelto per ogni codice (creando l'articolo in anagrafica se manca). Solo gli articoli
    ancora senza reparto: se nel frattempo qualcuno l'ha assegnato, non si sovrascrive."""
    if not ha_permesso(utente, F.UTILITA_REPARTI_ARTICOLI):
        raise OperazioneNonConsentita("Non hai i permessi per assegnare i reparti agli articoli.")
    reparti = Reparto.objects.in_bulk(list(set(scelte.values())))
    if any(pk not in reparti for pk in scelte.values()):
        raise OperazioneNonConsentita("Reparto non valido: ricarica la pagina.")
    fatti = 0
    esistenti = {a.codice: a for a in Articolo.objects.select_for_update().filter(codice__in=list(scelte))}
    for codice, pk in scelte.items():
        articolo = esistenti.get(codice)
        if articolo is None:
            Articolo.objects.create(codice=codice[:50], reparto=reparti[pk])
            fatti += 1
        elif articolo.reparto_id is None:
            articolo.reparto = reparti[pk]
            articolo.save(update_fields=["reparto", "aggiornato_il"])
            fatti += 1
    return fatti


def conteggio_senza_reparto() -> int:
    return Articolo.objects.filter(reparto__isnull=True).aggregate(n=Count("pk"))["n"]
