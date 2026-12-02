"""Bolle (DDT) emesse da Metodo: numerazioni configurabili, intestazioni dalle anagrafiche, stampa.

Le righe sono quelle segnate come consegnate (Spedizioni → Consegna) e non ancora in un DDT. Il mittente è
l'anagrafica del Fornitore (Configurazione → Azienda), il destinatario quella del cliente committente (Clienti
committenti): all'emissione vengono fotografate nel DDT, così una bolla ristampata resta identica.
Il file tecnico e il suo invio sono gli stessi dei DDT registrati con il numero del gestionale esterno.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from metodo.anagrafica.models import Articolo
from metodo.committenti.models import Committente
from metodo.configurazione import servizi as config
from metodo.core.permessi import F, ha_permesso
from metodo.ordini.servizi import OperazioneNonConsentita

from . import servizi
from .models import DDT, ContatoreBolle, NumerazioneBolle, OrigineDDT, RigaConsegnata

CAUSALI = ("Vendita", "Conto lavorazione", "Reso da lavorazione", "Reso", "Conto visione", "Omaggio")
PORTI = ("Franco", "Assegnato", "Franco con addebito in fattura")
A_CURA = ("Mittente", "Destinatario", "Vettore")
CAMPI_TRASPORTO = ("causale", "porto", "trasporto_a_cura", "vettore", "aspetto")
CAMPI_FORNITORE = (
    "ragione_sociale",
    "indirizzo",
    "cap",
    "citta",
    "provincia",
    "partita_iva",
    "codice_fiscale",
    "telefono",
    "email",
)


def _richiedi(utente: Any, codice: str) -> None:
    if not ha_permesso(utente, codice):
        raise OperazioneNonConsentita("Non hai i permessi per questa operazione.")


# ------------------------------------------------------------------------------------------- anagrafiche
def mittente() -> dict[str, str]:
    """Anagrafica del Fornitore (Configurazione → Azienda)."""
    dati = {c: config.leggi(f"azienda.{c}") or "" for c in CAMPI_FORNITORE}
    dati["ragione_sociale"] = dati["ragione_sociale"] or config.leggi("azienda.nome_fornitore") or ""
    return dati


def mancanze(committente: Committente) -> list[str]:
    """Cosa manca nelle anagrafiche per emettere una bolla per questo cliente."""
    m = mittente()
    out = []
    if not (m["indirizzo"] and m["citta"] and m["partita_iva"]):
        out.append("anagrafica del Fornitore incompleta (Configurazione → Azienda: indirizzo, città, partita IVA)")
    if not (committente.indirizzo and committente.citta):
        out.append(f"anagrafica di {committente} incompleta (Clienti committenti: indirizzo e città)")
    return out


# ------------------------------------------------------------------------------------------- numerazioni
def numerazioni_per(committente_id: int) -> QuerySet[NumerazioneBolle]:
    """Numerazioni attive utilizzabili per un cliente: le sue e quelle per tutti; prima la predefinita."""
    return (
        NumerazioneBolle.objects.filter(attiva=True)
        .filter(Q(committente_id=committente_id) | Q(committente__isnull=True))
        .order_by("committente_id", "-predefinita", "nome")
    )


def predefinita_per(committente_id: int) -> NumerazioneBolle | None:
    qs = numerazioni_per(committente_id)
    return (
        qs.filter(committente_id=committente_id, predefinita=True).first()
        or qs.filter(committente__isnull=True, predefinita=True).first()
        or qs.first()
    )


def prossimo_numero(numerazione: NumerazioneBolle, anno: int) -> str:
    c = ContatoreBolle.objects.filter(numerazione=numerazione, anno=anno).first()
    return numerazione.numero((c.ultimo if c else 0) + 1, anno)


@transaction.atomic
def salva_numerazione(utente: Any, numerazione_id: int | None, dati: dict[str, Any]) -> NumerazioneBolle:
    _richiedi(utente, F.DDT_NUMERAZIONI)
    n = NumerazioneBolle.objects.get(pk=numerazione_id) if numerazione_id else NumerazioneBolle()
    n.nome = (dati.get("nome") or "").strip()[:60]
    n.formato = (dati.get("formato") or "{numero}").strip()[:30]
    if not n.nome:
        raise OperazioneNonConsentita("Indica il nome della numerazione.")
    if "{numero}" not in n.formato:
        raise OperazioneNonConsentita("Il formato deve contenere {numero}.")
    prova = n.numero(1, 2026)
    if len(n.numero(999999, 2026)) > 20 or not servizi._RE_NUMERO_DDT.match(prova):
        raise OperazioneNonConsentita("Formato non valido: lettere, cifre, / - _ e al massimo 20 caratteri.")
    c = str(dati.get("committente") or "")
    n.committente_id = int(c) if c.isdigit() else None
    n.attiva = bool(dati.get("attiva", True))
    n.predefinita = bool(dati.get("predefinita")) and n.attiva
    if NumerazioneBolle.objects.filter(nome__iexact=n.nome).exclude(pk=n.pk).exists():
        raise OperazioneNonConsentita(f"Esiste già una numerazione «{n.nome}».")
    if NumerazioneBolle.objects.filter(formato=n.formato).exclude(pk=n.pk).exists():
        raise OperazioneNonConsentita("Un'altra numerazione ha lo stesso formato: i numeri si sovrapporrebbero.")
    if n.predefinita:  # una sola predefinita per cliente (e una per tutti)
        NumerazioneBolle.objects.filter(committente_id=n.committente_id, predefinita=True).exclude(pk=n.pk).update(
            predefinita=False
        )
    n.save()
    return n


@transaction.atomic
def imposta_ultimo(utente: Any, numerazione_id: int, anno: int, ultimo: int) -> ContatoreBolle:
    """Ultimo numero usato nell'anno (la prossima bolla avrà ultimo + 1). Non si può tornare indietro sotto una
    bolla già emessa con questa numerazione."""
    _richiedi(utente, F.DDT_NUMERAZIONI)
    if not 2000 <= anno <= 2100 or ultimo < 0:
        raise OperazioneNonConsentita("Anno o numero non validi.")
    c, _ = ContatoreBolle.objects.select_for_update().get_or_create(numerazione_id=numerazione_id, anno=anno)
    massimo = DDT.objects.filter(numerazione_id=numerazione_id, anno=anno).order_by("-progressivo").first()
    if massimo is not None and massimo.progressivo and ultimo < massimo.progressivo:
        raise OperazioneNonConsentita(
            f"Nel {anno} è già stata emessa la bolla {massimo.numero}: l'ultimo numero non può essere più basso."
        )
    c.ultimo = ultimo
    c.save()
    return c


# ---------------------------------------------------------------------------------------------- emissione
def dati_trasporto_proposti(committente_id: int) -> dict[str, Any]:
    """Proposte per la bolla: i dati di trasporto dell'ultima bolla dello stesso cliente."""
    ultima = (
        DDT.objects.filter(committente_id=committente_id, origine=OrigineDDT.INTERNO, annullato_il__isnull=True)
        .defer("file_contenuto")
        .order_by("-creato_il")
        .first()
    )
    base = {"causale": "Conto lavorazione", "porto": "Franco", "trasporto_a_cura": "Mittente", "aspetto": "Scatole"}
    if ultima is None:
        return {**base, "vettore": ""}
    return {c: getattr(ultima, c) or base.get(c, "") for c in CAMPI_TRASPORTO}


def _decimale(v: Any) -> Decimal | None:
    t = str(v or "").strip().replace(",", ".")
    if not t:
        return None
    try:
        d = Decimal(t)
    except InvalidOperation:
        raise OperazioneNonConsentita(f"Valore non valido: {v}") from None
    if d < 0:
        raise OperazioneNonConsentita(f"Valore non valido: {v}")
    return d


@transaction.atomic
def emetti(
    utente: Any,
    righe_ids: Sequence[int],
    numerazione_id: int,
    data: dt.date,
    trasporto: dict[str, Any] | None = None,
) -> DDT:
    """Emette la bolla sulle righe consegnate scelte: numero dalla numerazione (contatore bloccato: niente buchi
    né doppi), intestazioni dalle anagrafiche, file tecnico come per gli altri DDT."""
    _richiedi(utente, F.DDT)
    trasporto = trasporto or {}
    ids = list(dict.fromkeys(int(i) for i in righe_ids))
    if not ids:
        raise OperazioneNonConsentita("Seleziona almeno una riga.")
    committenti = set(
        RigaConsegnata.objects.filter(pk__in=ids).values_list("riga__ordine__committente_id", flat=True).distinct()
    )
    if len(committenti) != 1:
        raise OperazioneNonConsentita("Una bolla è di un solo cliente committente: scegli righe dello stesso cliente.")
    cliente = Committente.objects.get(pk=committenti.pop())
    problemi = mancanze(cliente)
    if problemi:
        raise OperazioneNonConsentita("Bolla non emessa: " + "; ".join(problemi) + ".")
    numerazione = numerazioni_per(cliente.pk).filter(pk=numerazione_id).first()
    if numerazione is None:
        raise OperazioneNonConsentita("Numerazione non disponibile per questo cliente.")
    if data > timezone.localdate() + dt.timedelta(days=7):
        raise OperazioneNonConsentita("La data della bolla è troppo avanti nel tempo.")
    colli = str(trasporto.get("colli") or "").strip()
    if colli and not colli.isdigit():
        raise OperazioneNonConsentita("Numero di colli non valido.")
    inizio = str(trasporto.get("inizio_trasporto") or "").strip()
    try:
        inizio_dt = timezone.make_aware(dt.datetime.fromisoformat(inizio)) if inizio else None
    except ValueError:
        raise OperazioneNonConsentita("Data e ora di inizio del trasporto non valide.") from None
    contatore, _ = ContatoreBolle.objects.select_for_update().get_or_create(numerazione=numerazione, anno=data.year)
    progressivo = contatore.ultimo + 1
    numero = numerazione.numero(progressivo, data.year)
    ddt = servizi.crea_ddt(
        numero,
        data,
        ids,
        utente,
        origine=OrigineDDT.INTERNO,
        numerazione=numerazione,
        progressivo=progressivo,
        mittente=mittente(),
        destinatario=cliente.anagrafica(),
        destinazione=cliente.destinazione(),
        colli=int(colli) if colli else None,
        peso=_decimale(trasporto.get("peso")),
        inizio_trasporto=inizio_dt,
        note=str(trasporto.get("note") or "").strip()[:2000],
        **{c: str(trasporto.get(c) or "").strip()[:120] for c in CAMPI_TRASPORTO},
    )
    contatore.ultimo = progressivo
    contatore.save(update_fields=["ultimo"])
    ddt.righe_bolla = righe_bolla(ddt)
    ddt.save(update_fields=["righe_bolla"])
    return ddt


@transaction.atomic
def annulla(utente: Any, ddt_id: int, motivo: str) -> DDT:
    """Annulla una bolla emessa da Metodo: le righe tornano da mettere in un DDT; il numero non si riusa."""
    _richiedi(utente, F.DDT)
    ddt = DDT.objects.select_for_update().get(pk=ddt_id)
    if ddt.origine != OrigineDDT.INTERNO:
        raise OperazioneNonConsentita("Si annullano qui solo le bolle emesse da Metodo.")
    if ddt.annullato:
        raise OperazioneNonConsentita("Bolla già annullata.")
    motivo = (motivo or "").strip()
    if not motivo:
        raise OperazioneNonConsentita("Indica il motivo dell'annullamento.")
    ddt.annullato_il, ddt.annullato_da, ddt.motivo_annullamento = timezone.now(), utente, motivo[:200]
    ddt.save(update_fields=["annullato_il", "annullato_da", "motivo_annullamento"])
    RigaConsegnata.objects.filter(ddt=ddt).update(ddt=None)
    return ddt


# -------------------------------------------------------------------------------------------------- stampa
def righe_bolla(ddt: DDT) -> list[dict[str, str]]:
    """Righe della bolla come vanno stampate, con descrizione e unità di misura dall'anagrafica articoli."""
    righe = list(
        RigaConsegnata.objects.filter(ddt=ddt)
        .select_related("riga__ordine")
        .order_by("riga__ordine__serie", "riga__ordine__numero", "riga__ordine__appendice", "riga__n_riga")
    )
    articoli = {a.codice: a for a in Articolo.objects.filter(codice__in={rc.riga.articolo for rc in righe})}
    out = []
    for rc in righe:
        a = articoli.get(rc.riga.articolo)
        descrizione = a.descrizione.strip().splitlines()[0][:120] if a and a.descrizione.strip() else ""
        out.append(
            {
                "ordine": rc.riga.ordine.codice_breve,
                "n_riga": rc.riga.n_riga,
                "articolo": rc.riga.articolo,
                "variante": rc.riga.variante,
                "descrizione": descrizione,
                "um": a.get_um_display() if a else "Pezzi",
                "qta": f"{rc.qta.normalize():f}",
            }
        )
    return out
