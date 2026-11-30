# ruff: noqa: F811  (fixture importata)
"""Prelievo e allineamento dei ticket del Metodo precedente (app Tickets)."""

from io import StringIO

import psycopg
import pytest
from django.core.management import call_command

from metodo.ticket.models import EventoTicket, Stato, Ticket

from .test_migrazione_tracciabilita import metodo_db  # noqa: F401  (fixture)

TICKET = """
CREATE TABLE "Tickets_ticket" (id int PRIMARY KEY, titolo varchar, corpo text, mittente varchar, destinatari text,
  cc text, oggetto_mail varchar, message_id varchar, stato varchar, data_inserimento timestamptz,
  data_lavorazione timestamptz, data_chiusura timestamptz, num_persone int, num_ore numeric, ordine varchar,
  created_by_id int, assigned_to_id int);
CREATE TABLE "Tickets_ticketreply" (id int PRIMARY KEY, ticket_id int, user_id int, from_email varchar, body text,
  data timestamptz, is_email boolean);
INSERT INTO "Tickets_ticket" VALUES
  (1,'Pulsante rotto','Il pulsante non scatta','','','','',null,'INS','2026-03-02 08:00+01',null,null,null,null,
   '00040.0004300.0.2024',1,null),
  (2,'Manca materiale','Mancano viti','cliente@x.it','','','Viti',null,'CLO','2026-03-01 09:00+01',
   '2026-03-01 10:00+01','2026-03-01 12:00+01',2,1.5,'99.123..2026',1,1);
INSERT INTO "Tickets_ticketreply" VALUES (1,1,1,'','Guardo io','2026-03-02 09:00+01',false),
  (2,2,null,'cliente@x.it','Grazie','2026-03-01 11:00+01',true);
"""


@pytest.fixture
def con_ticket(metodo_db):
    with psycopg.connect(metodo_db, autocommit=True) as c:
        c.execute(TICKET)
    return metodo_db


def _preleva(url, *extra):
    out = StringIO()
    call_command("preleva_da_metodo", "--db", url, "--pausa", "0", "--max-kb", "0", *extra, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_ticket_importati_e_allineati(con_ticket):
    _preleva(con_ticket, "--solo", "ordini")
    out = _preleva(con_ticket, "--solo", "ticket")
    assert "ticket: 2 in Metodo, 2 nuovi" in out
    t1 = Ticket.objects.get(titolo="Pulsante rotto")
    assert t1.stato == Stato.APERTO and t1.ordine is not None and t1.ordine.numero == "0004300"
    assert t1.aperto_da is not None and t1.aperto_da.username == "mario"
    t2 = Ticket.objects.get(titolo="Manca materiale")
    assert t2.stato == Stato.CHIUSO and t2.chiuso_il and t2.preso_in_carico_il
    assert "Da: cliente@x.it" in t2.descrizione and "Ordine in Metodo: 99.123..2026" in t2.descrizione
    assert "persone 2, ore 1.5" in t2.soluzione
    assert EventoTicket.objects.filter(tipo="COM").count() == 2
    assert "Email da cliente@x.it" in EventoTicket.objects.get(ticket=t2, tipo="COM").testo

    # In Metodo il ticket 1 va in lavorazione e poi si chiude, arriva una risposta nuova: si allinea.
    with psycopg.connect(con_ticket, autocommit=True) as c:
        c.execute(
            """UPDATE "Tickets_ticket" SET stato='CLO', data_lavorazione='2026-03-02 10:00+01',
               data_chiusura='2026-03-02 11:00+01' WHERE id=1;
               INSERT INTO "Tickets_ticketreply" VALUES (3,1,1,'','Fatto','2026-03-02 11:00+01',false);"""
        )
    out = _preleva(con_ticket, "--solo", "ticket")
    assert "0 nuovi, 1 aggiornati, 1 risposte" in out
    t1.refresh_from_db()
    assert t1.stato == Stato.CHIUSO and t1.chiuso_il is not None
    assert Ticket.objects.count() == 2 and EventoTicket.objects.filter(tipo="COM").count() == 3

    # Mai indietro: riaperto in Metodo v2, l'allineamento non lo richiude né lo duplica.
    Ticket.objects.filter(pk=t1.pk).update(stato=Stato.LAVORAZIONE)
    with psycopg.connect(con_ticket, autocommit=True) as c:
        c.execute("""UPDATE "Tickets_ticket" SET stato='INS' WHERE id=2""")
    out = _preleva(con_ticket, "--solo", "ticket")
    assert "0 nuovi, 1 aggiornati, 0 risposte" in out  # il ticket 1 è chiuso in Metodo: torna chiuso
    t2.refresh_from_db()
    assert t2.stato == Stato.CHIUSO


@pytest.mark.django_db
def test_reparto_eliminato_non_ricreato_dall_allineamento(metodo_db):
    from metodo.anagrafica.models import Articolo
    from metodo.core.models import Reparto, RepartoEliminato

    dest = Reparto.objects.create(codice="NUOVO", nome="Reparto unito")
    RepartoEliminato.objects.create(codice="GK01-PLS", nome="Pulsanti", sostituito_da=dest)
    _preleva(metodo_db, "--solo", "anagrafica")
    assert not Reparto.objects.filter(codice="GK01-PLS").exists()
    assert set(Articolo.objects.exclude(reparto=None).values_list("reparto__codice", flat=True)) <= {"NUOVO"}
    assert Articolo.objects.filter(reparto=dest).exists()
