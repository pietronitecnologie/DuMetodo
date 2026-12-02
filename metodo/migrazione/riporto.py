"""Allineamento al contrario: da Metodo v3 al vecchio Metodo (v1), dopo il passaggio in produzione a v3.

Da quel momento v3 è l'unico che vale e il vecchio Metodo resta solo in consultazione: questo modulo gli riporta
quello che cambia in v3, perché chi lo consulta lo trovi aggiornato.

- **Ordini** del committente predefinito (quello per cui si lavorava in Metodo): stato, urgenza, tipo, reparto,
  scadenza e consegna; gli ordini nati in v3 vengono creati in Metodo.
- **Righe** degli ordini: articolo, quantità, prezzo, sconto, date, evasione, bolla, blocco, righe annullate o
  sostituite; le righe nate in v3 vengono create (le divisioni «0/2» diventano «D0», come in Metodo).
- **Note** condivise scritte in v3 e **storico delle scadenze**: si aggiungono (mai modificate o cancellate).

Si confronta ogni ordine e riga con quello che c'è in Metodo e si scrive solo la differenza: rilanciato non cambia
niente. Cosa corrisponde a cosa resta in ``Corrispondenza`` (le stesse del prelievo da Metodo): un ordine o una
riga creati qui non vengono creati di nuovo. Con ``prova`` tutto avviene in una transazione annullata alla fine.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from decimal import Decimal
from typing import Any

import psycopg
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from psycopg import sql
from psycopg.rows import dict_row

from metodo.committenti.models import predefinito_id
from metodo.comunicazioni.models import Nota, Visibilita
from metodo.ordini.models import Ordine, RigaOrdine, StatoOrdine, StatoRiga, StoricoScadenza

from .importatore import Report, _appendice, _testo, valori_ordine, valori_riga
from .models import Avanzamento, Corrispondenza

PASSO = "riporto_v1"
GIORNI = 60
BLOCCO = 200
# Ordini già creati in Metodo da una riga (ordine mancante in Metodo): non hanno un Prod_ordine, vanno creati.
TABELLA_ORDINI = "Prod_ordine"
CAMPI_ORDINE = ("stato", "urgenza", "tipo", "data_scadenza", "data_consegna")
CAMPI_RIGA = (
    "articolo",
    "variante",
    "qta",
    "prezzo_unitario",
    "sconto",
    "cliente",
    "magazzino",
    "data_scadenza",
    "data_consegna",
    "stato",
    "bloccata",
    "in_evasione",
    "bolla_emessa",
    "scorporata",
)


class RiportoNonPossibile(Exception):
    pass


def riporto_attivo() -> bool:
    """True se v3 è già diventato il riferimento (è stato fatto almeno un riporto verso Metodo)."""
    return Avanzamento.objects.filter(passo=PASSO, completato_il__isnull=False).exists()


def _numero(valore: Decimal | None, decimali: int) -> str | None:
    """Prezzo e sconto come li scrive Metodo: testo con la virgola («0,2596»), senza zeri inutili."""
    if valore is None:
        return None
    testo = f"{valore.quantize(Decimal(1).scaleb(-decimali)):f}".rstrip("0").rstrip(".")
    return testo.replace(".", ",") or "0"


def _n_riga_metodo(n_riga: str) -> str:
    """Le righe divise in v3 si chiamano «0/2», «0/3»…; in Metodo tutte «D0»."""
    return "D" + n_riga.split("/")[0] if "/" in n_riga else n_riga


class Riporto:
    def __init__(
        self,
        url: str,
        *,
        prova: bool = False,
        dal_anno: int | None = None,
        giorni: int = GIORNI,
        scrivi: Callable[[str], None] = print,
        adesso: dt.datetime | None = None,
    ) -> None:
        self.url, self.prova, self.giorni, self.scrivi = url, prova, giorni, scrivi
        self.adesso = adesso or timezone.now()
        self.dal_anno = dal_anno
        self.c: Counter[str] = Counter()
        self.r = Report()
        self.db: psycopg.Connection[Any] | None = None

    # ------------------------------------------------------------------------------------------------ Metodo
    def _q(self, query: Any, parametri: Any = None) -> list[dict[str, Any]]:
        assert self.db is not None
        with self.db.cursor(row_factory=dict_row) as cur:
            cur.execute(query, parametri)
            return cur.fetchall() if cur.description else []

    def _tab(self, nome: str) -> sql.Identifier:
        return sql.Identifier(nome)

    def _per_id(self, tabella: str, ids: Iterable[int]) -> dict[int, dict[str, Any]]:
        ids = sorted(set(ids))
        if not ids:
            return {}
        righe = self._q(sql.SQL("SELECT * FROM {} WHERE id = ANY(%s)").format(self._tab(tabella)), (ids,))
        return {r["id"]: r for r in righe}

    def _inserisci(self, tabella: str, valori: dict[str, Any]) -> int:
        """INSERT con l'id dato da Metodo (sequenza o identity); se la tabella non ne ha, il primo libero."""
        if tabella not in self._con_sequenza:
            self._q(sql.SQL("LOCK TABLE {} IN EXCLUSIVE MODE").format(self._tab(tabella)))
            valori = {
                "id": self._q(sql.SQL("SELECT COALESCE(MAX(id), 0) + 1 AS id FROM {}").format(self._tab(tabella)))[0][
                    "id"
                ],
                **valori,
            }
        colonne = [c for c in valori if c in self._colonne[tabella]]
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
            self._tab(tabella),
            sql.SQL(", ").join(map(sql.Identifier, colonne)),
            sql.SQL(", ").join(sql.Placeholder() * len(colonne)),
        )
        return self._q(query, [valori[c] for c in colonne])[0]["id"]

    def _aggiorna(self, tabella: str, id_: int, valori: dict[str, Any]) -> None:
        colonne = [c for c in valori if c in self._colonne[tabella]]
        if not colonne:
            return
        query = sql.SQL("UPDATE {} SET {} WHERE id = %s").format(
            self._tab(tabella), sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(c)) for c in colonne)
        )
        self._q(query, [*(valori[c] for c in colonne), id_])

    def _prepara(self) -> None:
        tabelle = ["Prod_ordine", "Prod_linea", "Prod_note", "Prod_ordine_note", "Prod_storicoscadenza"]
        righe = self._q(
            "SELECT table_name, column_name, column_default, is_identity FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = ANY(%s)",
            (tabelle,),
        )
        self._colonne: dict[str, set[str]] = defaultdict(set)
        self._con_sequenza: set[str] = set()
        for r in righe:
            self._colonne[r["table_name"]].add(r["column_name"])
            if r["column_name"] == "id" and (r["column_default"] or r["is_identity"] == "YES"):
                self._con_sequenza.add(r["table_name"])
        mancanti = [t for t in tabelle if t not in self._colonne]
        if mancanti:
            raise RiportoNonPossibile(f"Nel database di Metodo mancano le tabelle: {', '.join(mancanti)}.")
        # Reparti: il codice di Metodo è il percorso del luogo (Plan_locpath.code), come nel prelievo.
        percorsi = {p["id"]: _testo(p["code"]) for p in self._q('SELECT id, code FROM "Plan_locpath"')}
        self.luoghi_per_codice: dict[str, int] = {}
        self.luoghi_per_nome: dict[str, int] = {}
        for loc in self._q('SELECT id, area, path_id FROM "Plan_location" ORDER BY id'):
            codice = percorsi.get(loc.get("path_id")) or f"LOC-{loc['id']}"
            self.luoghi_per_codice.setdefault(codice[:30], loc["id"])
            self.luoghi_per_nome.setdefault(_testo(loc["area"]).lower(), loc["id"])
        self.utenti = {u["username"]: u["id"] for u in self._q("SELECT id, username FROM auth_user")}
        amministratore = self._q("SELECT id FROM auth_user WHERE is_superuser ORDER BY id LIMIT 1")
        self.utente_riserva = amministratore[0]["id"] if amministratore else None
        # Come Metodo scrive anno («2025» o «25») e appendice vuota («0», «» o NULL): si imita l'uso più recente.
        recenti = self._q('SELECT anno, appendice FROM "Prod_ordine" ORDER BY id DESC LIMIT 200')
        self.anno_breve = bool(recenti) and sum(len(_testo(o["anno"])) == 2 for o in recenti) > len(recenti) / 2
        vuote = Counter(o["appendice"] for o in recenti if not _appendice(o["appendice"]))
        self.appendice_vuota = vuote.most_common(1)[0][0] if vuote else "0"

    def _anno(self, anno: int) -> str:
        return f"{anno % 100:02d}" if self.anno_breve else str(anno)

    def _chiave_metodo(self, o: Ordine) -> dict[str, Any]:
        return {
            "rif_ordine": o.numero,
            "anno": self._anno(o.anno),
            "serie": o.serie,
            "appendice": o.appendice or self.appendice_vuota,
        }

    def _luogo(self, o: Ordine) -> int | None:
        if o.reparto is None:
            return None
        return self.luoghi_per_codice.get(o.reparto.codice) or self.luoghi_per_nome.get(o.reparto.nome.lower())

    # --------------------------------------------------------------------------------------------- esecuzione
    def esegui(self) -> Counter[str]:
        try:
            self.db = psycopg.connect(self.url, autocommit=False, connect_timeout=15)
        except psycopg.OperationalError as exc:
            raise RiportoNonPossibile(f"Metodo non raggiungibile: {exc}") from exc
        try:
            self._prepara()
            av, _ = Avanzamento.objects.get_or_create(passo=PASSO)
            ordini = self._ordini_da_controllare(av)
            self.scrivi(f"Ordini di v3 da confrontare con Metodo: {len(ordini)}")
            for n in range(0, len(ordini), BLOCCO):
                blocco = ordini[n : n + BLOCCO]
                with transaction.atomic():
                    self._blocco(blocco)
                    if self.prova:
                        transaction.set_rollback(True)
                if self.prova:
                    self.db.rollback()
                else:
                    self.db.commit()
                self.scrivi(f"  {min(n + BLOCCO, len(ordini))}/{len(ordini)} ordini confrontati")
            if not self.prova:
                av.completato_il = av.completato_il or self.adesso
                av.dati = {**av.dati, "dal": self.adesso.isoformat()}
                av.elaborati += len(ordini)
                av.save()
        except psycopg.errors.InsufficientPrivilege as exc:
            raise RiportoNonPossibile(
                "L'utente del database di Metodo non può scrivere: per l'allineamento verso Metodo servono i permessi "
                "di INSERT e UPDATE sulle tabelle degli ordini (vedi README di MetodoConsole)."
            ) from exc
        finally:
            if self.db is not None:
                self.db.rollback()
                self.db.close()
        return self.c

    def _ordini_da_controllare(self, av: Avanzamento) -> list[Ordine]:
        """Ordini cambiati in v3 dall'ultimo riporto (ordine, righe, note o scadenze) più quelli vivi: aperti o con
        date negli ultimi giorni. La prima volta: tutti quelli dell'anno in corso (o da ``dal_anno``)."""
        base = Ordine.objects.filter(committente_id=predefinito_id())
        anno = self.dal_anno or self.adesso.year
        dal_testo = av.dati.get("dal")
        dal = dt.datetime.fromisoformat(dal_testo) - dt.timedelta(hours=1) if dal_testo else None
        oggi = timezone.localdate(self.adesso)
        recenti = oggi - dt.timedelta(days=self.giorni)
        vivi = Q(anno__gte=anno) & (
            ~Q(stato__in=[StatoOrdine.CONSEGNATO, StatoOrdine.ANNULLATO])
            | Q(creato_il__date__gte=recenti)
            | Q(data_scadenza__gte=recenti)
            | Q(data_consegna__gte=recenti)
        )
        if dal is None:
            filtro = Q(anno__gte=anno)
        else:
            cambiati = (
                Q(aggiornato_il__gte=dal)
                | Q(righe__aggiornato_il__gte=dal)
                | Q(note__creata_il__gte=dal)
                | Q(storico_scadenze__creato_il__gte=dal)
            )
            filtro = vivi | cambiati
        return list(base.filter(filtro).select_related("reparto").distinct().order_by("pk"))

    # ------------------------------------------------------------------------------------------------- ordini
    def _blocco(self, ordini: list[Ordine]) -> None:
        pks = [o.pk for o in ordini]
        mappa: dict[int, list[int]] = defaultdict(list)
        for id_metodo, pk in Corrispondenza.objects.filter(tabella=TABELLA_ORDINI, id_locale__in=pks).values_list(
            "id_metodo", "id_locale"
        ):
            mappa[pk].append(id_metodo)
        record = self._per_id("Prod_ordine", [i for ids in mappa.values() for i in ids])
        senza = [o for o in ordini if not any(i in record for i in mappa.get(o.pk, []))]
        per_chiave = self._ordini_metodo_per_chiave(senza)
        id_ordine: dict[int, int] = {}
        nuove_mappe: list[Corrispondenza] = []
        for o in ordini:
            candidati = [record[i] for i in mappa.get(o.pk, []) if i in record]
            if not candidati and (k := (o.serie, o.numero, o.appendice, o.anno)) in per_chiave:
                candidati = [per_chiave[k]]
                nuove_mappe.append(Corrispondenza(tabella=TABELLA_ORDINI, id_metodo=candidati[0]["id"], id_locale=o.pk))
                self.c["ordini già in Metodo collegati"] += 1
            if candidati:
                # Più record di Metodo per lo stesso ordine (duplicati): si aggiorna quello che vale.
                principale = max(candidati, key=lambda r: (r["stato"] != StatoOrdine.ANNULLATO, r["id"]))
                id_ordine[o.pk] = principale["id"]
                self._aggiorna_ordine(o, principale)
            else:
                nuovo = self._inserisci(
                    "Prod_ordine",
                    {
                        **self._chiave_metodo(o),
                        **self._valori_ordine(o),
                        "data_inserimento": o.creato_il,
                    },
                )
                id_ordine[o.pk] = nuovo
                nuove_mappe.append(Corrispondenza(tabella=TABELLA_ORDINI, id_metodo=nuovo, id_locale=o.pk))
                self.c["ordini creati in Metodo"] += 1
        Corrispondenza.objects.bulk_create(nuove_mappe, ignore_conflicts=True)
        righe_metodo = self._righe(ordini, id_ordine)
        self._note(ordini, id_ordine)
        self._storico(ordini, id_ordine, righe_metodo)

    def _ordini_metodo_per_chiave(self, ordini: list[Ordine]) -> dict[tuple[str, str, str, int], dict[str, Any]]:
        """Ordini già in Metodo con la stessa chiave ma non ancora collegati (es. arrivati a tutti e due)."""
        if not ordini:
            return {}
        trovati: dict[tuple[str, str, str, int], dict[str, Any]] = {}
        query = 'SELECT * FROM "Prod_ordine" WHERE rif_ordine = ANY(%s) ORDER BY id'
        for r in self._q(query, ([o.numero for o in ordini],)):
            k = self._chiave_record(r)
            if k is not None and (k not in trovati or r["stato"] != StatoOrdine.ANNULLATO):
                trovati[k] = r
        return trovati

    @staticmethod
    def _chiave_record(r: dict[str, Any]) -> tuple[str, str, str, int] | None:
        from .importatore import _anno

        anno = _anno(r.get("anno"))
        numero, serie = _testo(r.get("rif_ordine")), _testo(r.get("serie"))
        if anno is None or not numero or not serie:
            return None
        return (serie[:5], numero[:30], _appendice(r.get("appendice"))[:10], anno)

    def _valori_ordine(self, o: Ordine) -> dict[str, Any]:
        valori = {c: getattr(o, c) for c in CAMPI_ORDINE}
        luogo = self._luogo(o)
        if luogo is not None:
            valori["location_id"] = luogo
        return valori

    def _aggiorna_ordine(self, o: Ordine, r: dict[str, Any]) -> None:
        letto = valori_ordine(r, (o.serie, o.numero, o.appendice, o.anno), {}, self.r)
        voluto = self._valori_ordine(o)
        diversi = {c: voluto[c] for c in CAMPI_ORDINE if letto[c] != voluto[c]}
        if "location_id" in voluto and r.get("location_id") != voluto["location_id"]:
            diversi["location_id"] = voluto["location_id"]
        if diversi:
            self._aggiorna("Prod_ordine", r["id"], diversi)
            self.c["ordini aggiornati in Metodo"] += 1
            if "stato" in diversi:
                self.c[f"stato → {StatoOrdine(o.stato).label}"] += 1

    # -------------------------------------------------------------------------------------------------- righe
    def _valori_riga(self, riga: RigaOrdine) -> dict[str, Any]:
        return {
            "articolo": riga.articolo,
            "variante": riga.variante or None,
            "qta": float(riga.qta),
            "prezzo_ea": _numero(riga.prezzo_unitario, 4),
            "sconto_uni": _numero(riga.sconto, 4),
            "cliente": riga.cliente or None,
            "magazzino": riga.magazzino or None,
            "data_scadenza": riga.data_scadenza,
            "data_consegna": riga.data_consegna,
            "evasione_parziale": riga.in_evasione,
            "emessa_bolla": riga.bolla_emessa,
            "blocca_linea": riga.bloccata,
            "duplicata": riga.stato == StatoRiga.SOSTITUITA,
            "annullata": riga.stato == StatoRiga.ANNULLATA,
            "scorporato": riga.scorporata,
        }

    _COLONNA = {
        "articolo": ("articolo",),
        "variante": ("variante",),
        "qta": ("qta",),
        "prezzo_unitario": ("prezzo_ea",),
        "sconto": ("sconto_uni",),
        "cliente": ("cliente",),
        "magazzino": ("magazzino",),
        "data_scadenza": ("data_scadenza",),
        "data_consegna": ("data_consegna",),
        "stato": ("duplicata", "annullata"),
        "bloccata": ("blocca_linea", "emessa_bolla"),
        "in_evasione": ("evasione_parziale", "emessa_bolla", "blocca_linea"),
        "bolla_emessa": ("emessa_bolla",),
        "scorporata": ("scorporato",),
    }

    def _righe(self, ordini: list[Ordine], id_ordine: dict[int, int]) -> dict[int, int]:
        """Allinea le righe; restituisce riga v3 -> id della Linea in Metodo."""
        per_ordine = {o.pk: o for o in ordini}
        righe = list(RigaOrdine.objects.filter(ordine_id__in=per_ordine).order_by("pk"))
        mappa = dict(
            Corrispondenza.objects.filter(tabella="Prod_linea", id_locale__in=[r.pk for r in righe]).values_list(
                "id_locale", "id_metodo"
            )
        )
        lette = self._per_id("Prod_linea", mappa.values())
        senza = [r for r in righe if mappa.get(r.pk) not in lette]
        libere = self._linee_libere(senza, per_ordine, set(mappa.values()))
        nuove_mappe: list[Corrispondenza] = []
        risultato: dict[int, int] = {}
        for riga in righe:
            o = per_ordine[riga.ordine_id]
            voluto = self._valori_riga(riga)
            r = lette.get(mappa.get(riga.pk, 0))
            if r is None:
                k = (riga.ordine_id, _n_riga_metodo(riga.n_riga), riga.articolo)
                if libere.get(k):
                    r = libere[k].pop(0)
                    nuove_mappe.append(Corrispondenza(tabella="Prod_linea", id_metodo=r["id"], id_locale=riga.pk))
                    self.c["righe già in Metodo collegate"] += 1
            if r is None:
                nuovo = self._inserisci(
                    "Prod_linea",
                    {
                        **self._chiave_metodo(o),
                        "n_riga": _n_riga_metodo(riga.n_riga),
                        "data_inserimento": riga.creato_il,
                        **voluto,
                    },
                )
                nuove_mappe.append(Corrispondenza(tabella="Prod_linea", id_metodo=nuovo, id_locale=riga.pk))
                risultato[riga.pk] = nuovo
                self.c["righe create in Metodo"] += 1
                continue
            risultato[riga.pk] = r["id"]
            letto = valori_riga(r, self.r)
            colonne: set[str] = set()
            for campo in CAMPI_RIGA:
                if letto[campo] != getattr(riga, campo):
                    colonne.update(self._COLONNA[campo])
            if colonne:
                self._aggiorna("Prod_linea", r["id"], {c: voluto[c] for c in colonne})
                self.c["righe aggiornate in Metodo"] += 1
        Corrispondenza.objects.bulk_create(nuove_mappe, ignore_conflicts=True)
        return risultato

    def _linee_libere(
        self, righe: list[RigaOrdine], per_ordine: dict[int, Ordine], collegate: set[int]
    ) -> dict[tuple[int, str, str], list[dict[str, Any]]]:
        """Linee di Metodo degli stessi ordini non ancora collegate a una riga di v3, per (ordine, numero, articolo)."""
        if not righe:
            return {}
        ordini = {per_ordine[r.ordine_id] for r in righe}
        per_chiave = {(o.serie, o.numero, o.appendice, o.anno): o.pk for o in ordini}
        libere: dict[tuple[int, str, str], list[dict[str, Any]]] = defaultdict(list)
        for ln in self._q(
            'SELECT * FROM "Prod_linea" WHERE rif_ordine = ANY(%s) ORDER BY id', ([o.numero for o in ordini],)
        ):
            pk = per_chiave.get(self._chiave_record(ln))  # type: ignore[arg-type]
            if pk is not None and ln["id"] not in collegate:
                libere[(pk, _testo(ln.get("n_riga")), _testo(ln.get("articolo")))].append(ln)
        return libere

    # ------------------------------------------------------------------------------------------- note e storico
    def _utente(self, user: Any) -> int | None:
        return self.utenti.get(user.get_username()) if user is not None else None

    def _note(self, ordini: list[Ordine], id_ordine: dict[int, int]) -> None:
        note = list(
            Nota.objects.filter(
                ordine_id__in=[o.pk for o in ordini], visibilita=Visibilita.CONDIVISA, eliminata_il__isnull=True
            )
            .select_related("autore")
            .order_by("creata_il", "pk")
        )
        if not note:
            return
        gia = set(
            Corrispondenza.objects.filter(tabella="Prod_note", id_locale__in=[n.pk for n in note]).values_list(
                "id_locale", flat=True
            )
        )
        # Una nota di Metodo su più ordini è diventata una nota per ordine in v3, ma la corrispondenza è una sola:
        # le copie (stesso testo e stessa ora di una nota venuta da Metodo) non si riportano.
        da_metodo = set(
            Nota.objects.filter(
                pk__in=Corrispondenza.objects.filter(tabella="Prod_note").values("id_locale"),
                creata_il__in={n.creata_il for n in note},
            ).values_list("testo", "creata_il")
        )
        mappe = []
        for n in note:
            if n.pk in gia or (n.testo, n.creata_il) in da_metodo:
                continue
            utente = self._utente(n.autore)
            testo = n.testo if utente else f"[{n.autore_nome or 'v3'}] {n.testo}"
            utente = utente or self.utente_riserva
            if utente is None:
                self.c["note non riportate (nessun utente in Metodo)"] += 1
                continue
            id_nota = self._inserisci("Prod_note", {"user_id": utente, "data": n.creata_il, "testo": testo})
            self._inserisci("Prod_ordine_note", {"ordine_id": id_ordine[n.ordine_id], "note_id": id_nota})
            mappe.append(Corrispondenza(tabella="Prod_note", id_metodo=id_nota, id_locale=n.pk))
            self.c["note aggiunte in Metodo"] += 1
        Corrispondenza.objects.bulk_create(mappe, ignore_conflicts=True)

    def _storico(self, ordini: list[Ordine], id_ordine: dict[int, int], righe: dict[int, int]) -> None:
        voci = list(
            StoricoScadenza.objects.filter(ordine_id__in=[o.pk for o in ordini])
            .exclude(precedente__isnull=True)
            .exclude(nuova__isnull=True)
            .select_related("utente")
            .order_by("creato_il", "pk")
        )
        if not voci:
            return
        gia = set(
            Corrispondenza.objects.filter(
                tabella="Prod_storicoscadenza", id_locale__in=[v.pk for v in voci]
            ).values_list("id_locale", flat=True)
        )
        mappe = []
        for v in voci:
            if v.pk in gia:
                continue
            nuovo = self._inserisci(
                "Prod_storicoscadenza",
                {
                    "ordine_id": id_ordine[v.ordine_id],
                    "linea_id": righe.get(v.riga_id) if v.riga_id else None,
                    "data_scadenza_precedente": v.precedente,
                    "data_scadenza_nuova": v.nuova,
                    "data_modifica": v.creato_il,
                    "utente_id": self._utente(v.utente),
                    "motivo": v.motivo or None,
                },
            )
            mappe.append(Corrispondenza(tabella="Prod_storicoscadenza", id_metodo=nuovo, id_locale=v.pk))
            self.c["storico scadenze aggiunto in Metodo"] += 1
        Corrispondenza.objects.bulk_create(mappe, ignore_conflicts=True)
