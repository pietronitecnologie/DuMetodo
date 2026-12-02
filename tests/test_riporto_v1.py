# ruff: noqa: F811  (fixture importata)
"""Allineamento verso il vecchio Metodo (v1) dopo il passaggio a v3: v3 vale, Metodo resta in consultazione."""

import datetime as dt
from decimal import Decimal
from io import StringIO

import psycopg
import pytest
from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from psycopg.rows import dict_row

from metodo.comunicazioni.models import Lato, Nota, Visibilita
from metodo.migrazione.riporto import riporto_attivo
from metodo.ordini.models import Ordine, RigaOrdine, StatoOrdine, StatoRiga, StoricoScadenza

from .test_migrazione import metodo_db  # noqa: F401  (fixture)


def _preleva(url):
    call_command("preleva_da_metodo", "--db", url, "--pausa", "0", "--max-kb", "0", stdout=StringIO())


def _riporta(url, *extra):
    out = StringIO()
    call_command("allinea_metodo_v1", "--db", url, "--dal-anno", "2024", *extra, stdout=out)
    return out.getvalue()


def _v1(url, query, *parametri):
    with psycopg.connect(url, row_factory=dict_row) as c:
        return c.execute(query, parametri).fetchall()


@pytest.mark.django_db(transaction=True)
def test_riporto_di_ordini_righe_note_e_scadenze_in_metodo(metodo_db):
    _preleva(metodo_db)
    o4300 = Ordine.objects.get(numero="0004300")
    # La prima volta serve la conferma (o la prova).
    with pytest.raises(CommandError, match="--conferma"):
        _riporta(metodo_db)
    # Prova: dice cosa cambierebbe, ma non scrive niente né in Metodo né in v3.
    o4300.stato, o4300.data_scadenza = StatoOrdine.IN_SPEDIZIONE, dt.date(2024, 5, 20)
    o4300.save()
    out = _riporta(metodo_db, "--prova")
    assert "ordini aggiornati in Metodo: 1" in out and "niente è stato scritto" in out
    assert _v1(metodo_db, 'SELECT stato FROM "Prod_ordine" WHERE id = 11')[0]["stato"] == "LAV"
    assert not riporto_attivo()

    # Cambi in v3: stato e scadenza dell'ordine, una riga modificata, una annullata, una nuova, un ordine nuovo,
    # una nota condivisa, una interna e una variazione di scadenza.
    mario = User.objects.get(username="mario")
    riga = RigaOrdine.objects.get(ordine=o4300, n_riga="0000001", stato=StatoRiga.ATTIVA)
    riga.qta, riga.prezzo_unitario, riga.bolla_emessa = Decimal("7"), Decimal("1.25"), True
    riga.save()
    RigaOrdine.objects.filter(ordine=o4300, n_riga="0000002").update(stato=StatoRiga.ANNULLATA)
    RigaOrdine.objects.create(ordine=o4300, n_riga="0/2", articolo="ART-N", qta=Decimal("2"))
    nuovo = Ordine.objects.create(serie="00040", numero="0005000", anno=2024, stato=StatoOrdine.INSERITO)
    RigaOrdine.objects.create(
        ordine=nuovo, n_riga="0000001", articolo="ART-X", qta=Decimal("3"), prezzo_unitario=Decimal("0.5")
    )
    Nota.objects.create(
        ordine=o4300, autore=mario, autore_nome="Mario Rossi", lato=Lato.FORNITORE, testo="Spedito oggi"
    )
    Nota.objects.create(
        ordine=o4300, autore=mario, lato=Lato.FORNITORE, visibilita=Visibilita.INTERNA, testo="Solo per noi"
    )
    StoricoScadenza.objects.create(
        ordine=o4300,
        precedente=dt.date(2024, 4, 2),
        nuova=dt.date(2024, 5, 20),
        origine="UTE",
        utente=mario,
        motivo="materiale in ritardo",
    )
    out = _riporta(metodo_db, "--conferma")
    assert "Metodo (v1) allineato" in out and riporto_attivo()

    o = _v1(metodo_db, 'SELECT * FROM "Prod_ordine" WHERE id = 11')[0]
    assert (o["stato"], o["data_scadenza"]) == ("SPE", dt.date(2024, 5, 20))
    ln = _v1(metodo_db, 'SELECT * FROM "Prod_linea" WHERE id = 101')[0]
    assert (ln["qta"], ln["prezzo_ea"], ln["emessa_bolla"]) == (7.0, "1,25", True)
    assert _v1(metodo_db, 'SELECT annullata FROM "Prod_linea" WHERE id = 102')[0]["annullata"] is True
    [divisa] = _v1(metodo_db, """SELECT * FROM "Prod_linea" WHERE articolo = 'ART-N'""")
    assert (divisa["n_riga"], divisa["rif_ordine"], divisa["anno"], divisa["serie"]) == (
        "D0",
        "0004300",
        "2024",
        "00040",
    )
    [o5000] = _v1(metodo_db, """SELECT * FROM "Prod_ordine" WHERE rif_ordine = '0005000'""")
    assert (o5000["stato"], o5000["anno"], o5000["appendice"]) == ("INS", "2024", "0")
    [x] = _v1(metodo_db, """SELECT * FROM "Prod_linea" WHERE articolo = 'ART-X'""")
    assert (x["rif_ordine"], x["qta"], x["prezzo_ea"]) == ("0005000", 3.0, "0,5")
    note = _v1(
        metodo_db,
        'SELECT n.testo, n.user_id, o.ordine_id FROM "Prod_note" n JOIN "Prod_ordine_note" o ON o.note_id = n.id '
        "WHERE n.testo LIKE 'Spedito%%' OR n.testo LIKE 'Solo%%'",
    )
    assert note == [{"testo": "Spedito oggi", "user_id": 1, "ordine_id": 11}]  # la nota interna non va in Metodo
    # le note venute da Metodo (una su due ordini) non tornano indietro
    assert _v1(metodo_db, 'SELECT count(*) AS n FROM "Prod_note"')[0]["n"] == 3
    [s] = _v1(metodo_db, """SELECT * FROM "Prod_storicoscadenza" WHERE motivo = 'materiale in ritardo'""")
    assert (s["ordine_id"], s["utente_id"], s["data_scadenza_nuova"]) == (11, 1, dt.date(2024, 5, 20))
    assert _v1(metodo_db, 'SELECT count(*) AS n FROM "Prod_storicoscadenza"')[0]["n"] == 2

    # Rilanciato: nessuna differenza, niente doppioni.
    out = _riporta(metodo_db)
    assert "creati" not in out and "aggiunt" not in out and "aggiornat" not in out
    assert len(_v1(metodo_db, """SELECT id FROM "Prod_ordine" WHERE rif_ordine = '0005000'""")) == 1

    # Da qui l'allineamento da Metodo verso v3 è bloccato (riporterebbe i dati vecchi).
    with pytest.raises(CommandError, match="--forza"):
        _preleva(metodo_db)
