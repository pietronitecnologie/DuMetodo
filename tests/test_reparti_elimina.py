"""Eliminazione dei reparti: mai usato si elimina, usato si unisce a un altro reparto."""

import datetime as dt
from decimal import Decimal

import pytest
from django.utils import timezone

from metodo.anagrafica.models import Articolo
from metodo.configurazione import servizi as config
from metodo.core import reparti
from metodo.core.models import Reparto, RepartoEliminato
from metodo.ordini.models import Ordine
from metodo.ordini.servizi import OperazioneNonConsentita
from metodo.timbrature.models import Lavoratore, Postazione, Timbratura


@pytest.fixture
def dati(db):
    pls = Reparto.objects.create(codice="GK01-PLS", nome="Pulsanti")
    ett = Reparto.objects.create(codice="GK01-ETT", nome="Elettronica")
    vuoto = Reparto.objects.create(codice="GK01-XX", nome="Vuoto")
    return pls, ett, vuoto


def test_reparto_mai_usato(dati, amministratore):
    _, _, vuoto = dati
    assert reparti.usi(vuoto) == []
    assert reparti.elimina(amministratore, vuoto.pk) == "Reparto Vuoto eliminato."
    assert not Reparto.objects.filter(codice="GK01-XX").exists()
    assert RepartoEliminato.objects.get(codice="GK01-XX").sostituito_da is None


def test_reparto_usato_si_unisce(dati, amministratore, operatore):
    pls, ett, _ = dati
    o = Ordine.objects.create(serie="00040", numero="1", anno=2026, reparto=pls)
    art = Articolo.objects.create(codice="P1", reparto=pls)
    lav = Lavoratore.objects.create(nome="M", cognome="R", matricola="1", reparto=pls)
    pos = Postazione.objects.create(nome="Banco", token="t", reparto=pls)
    t = Timbratura.objects.create(
        lavoratore=lav, tipo="IRP", momento=timezone.now() - dt.timedelta(hours=1), reparto=pls
    )
    config.scrivi_molti(
        {"anagrafica.reparto_nuovi_articoli": "GK01-PLS", "magazzino.reparti_richieste": "GK01-PLS, GK01-ETT"}
    )
    assert {u["etichetta"] for u in reparti.usi(pls)} >= {
        "ordini",
        "timbrature",
        "articoli",
        "postazioni di timbratura",
    }
    with pytest.raises(OperazioneNonConsentita, match="scegli il reparto"):
        reparti.elimina(amministratore, pls.pk)
    with pytest.raises(OperazioneNonConsentita, match="un altro"):
        reparti.elimina(amministratore, pls.pk, pls.pk)
    with pytest.raises(OperazioneNonConsentita, match="permesso"):
        reparti.elimina(operatore, pls.pk, ett.pk)
    msg = reparti.elimina(amministratore, pls.pk, ett.pk)
    assert msg.startswith("Reparto Pulsanti eliminato: spostati in Elettronica")
    for x in (o, art, lav, pos, t):
        x.refresh_from_db()
        assert x.reparto == ett
    config.invalida_cache()
    assert config.leggi("anagrafica.reparto_nuovi_articoli") == "GK01-ETT"
    assert config.leggi("magazzino.reparti_richieste") == "GK01-ETT"
    assert RepartoEliminato.objects.get(codice="GK01-PLS").sostituito_da == ett


def test_solo_articoli_senza_destinazione(dati, amministratore):
    pls, _, _ = dati
    art = Articolo.objects.create(codice="P2", reparto=pls, prezzo_riferimento=Decimal(1))
    assert "Rimasti senza reparto: 1 articoli" in reparti.elimina(amministratore, pls.pk)
    art.refresh_from_db()
    assert art.reparto is None


def test_pagine(client, dati, amministratore):
    pls, ett, vuoto = dati
    Ordine.objects.create(serie="00040", numero="2", anno=2026, reparto=pls)
    client.force_login(amministratore)
    assert f"/reparti/{vuoto.pk}/elimina/" in client.get("/reparti/").content.decode()
    html = client.get(f"/reparti/{pls.pk}/elimina/").content.decode()
    assert "1</b> ordini" in html and "Sposta tutto nel reparto" in html
    r = client.post(f"/reparti/{pls.pk}/elimina/", {"destinazione": ""}, follow=True)
    assert "scegli il reparto" in r.content.decode() and Reparto.objects.filter(pk=pls.pk).exists()
    r = client.post(f"/reparti/{pls.pk}/elimina/", {"destinazione": ett.pk}, follow=True)
    assert "spostati in Elettronica" in r.content.decode() and not Reparto.objects.filter(pk=pls.pk).exists()


def test_lista_reparti_con_articoli_e_ordini(client, dati, amministratore):
    pls, ett, _ = dati
    Articolo.objects.create(codice="A1", reparto=pls)
    Articolo.objects.create(codice="A2", reparto=pls)
    Ordine.objects.create(serie="00040", numero="10", anno=2026, reparto=pls)
    Ordine.objects.create(serie="00040", numero="11", anno=2026, reparto=pls, stato="CON")
    client.force_login(amministratore)
    html = client.get("/reparti/").content.decode()
    assert f'href="/magazzino/articoli/?reparto={pls.pk}"' in html and ">2</a>" in html
    assert f'href="/ordini/?reparto={pls.pk}&amp;aperti=on"' in html and f'href="/ordini/?reparto={pls.pk}"' in html
    # L'elenco ordini filtrato per reparto, con l'etichetta del filtro.
    html = client.get("/ordini/", {"reparto": pls.pk}).content.decode()
    assert "Reparto: Pulsanti" in html
    r = client.get("/ordini/", {"reparto": pls.pk, "aperti": "on"})
    assert list(r.context["pagina"].object_list) == list(Ordine.objects.filter(numero="10"))
    r = client.get("/ordini/", {"reparto": ett.pk})
    assert not list(r.context["pagina"].object_list)
