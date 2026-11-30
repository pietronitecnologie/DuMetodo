"""Metodo v3: funzioni di Produzione, Spedizioni, Magazzino, Report e Utilità attivabili per committente."""

import pytest
from django.contrib.auth.models import User

from metodo.committenti import funzioni
from metodo.committenti.models import Committente
from metodo.core.utenti import profilo


@pytest.fixture
def due(db):
    dmg = Committente.objects.get(predefinito=True)
    abb = Committente.objects.create(codice="ABB", nome="ABB", colore="#e30613")
    return dmg, abb


def test_registro_delle_funzioni():
    codici = {f.codice for f in funzioni.registro()}
    assert {"utilita:scorporazione", "report:produttivita", "magazzino:inventario", "consegne:ddt"} <= codici
    assert "pianificazione:agenda" in codici and "ordini:lista" not in codici  # l'elenco ordini è sempre attivo
    assert not any(f.sezione in ("Timbrature", "Amministrazione") for f in funzioni.registro())
    assert funzioni.funzione_del_percorso("/utilita/scorporazione/") == "utilita:scorporazione"
    assert funzioni.funzione_del_percorso("/importazione/problemi/") == "importazione:problemi"


def test_spenta_per_un_cliente(client, due, amministratore):
    dmg, abb = due
    funzioni.salva(abb, {f.codice for f in funzioni.registro()} - {"utilita:scorporazione", "report:prezzi"})
    abb.refresh_from_db()
    assert abb.funzioni == {"utilita:scorporazione": False, "report:prezzi": False}  # solo le differenze
    assert not funzioni.attiva(abb, "utilita:scorporazione") and funzioni.attiva(dmg, "utilita:scorporazione")
    client.force_login(amministratore)
    # «Tutti i clienti»: attiva per DMG, quindi disponibile.
    assert client.get("/utilita/scorporazione/").status_code == 200
    client.post("/committenti/scegli/", {"committente": abb.pk, "torna": "/"})
    r = client.get("/utilita/scorporazione/")
    assert r.status_code == 403 and "non è attiva" in r.content.decode()
    menu = client.get("/ordini/").content.decode()
    assert "Scorporazione di massa" not in menu and "Cambia ordine" in menu
    assert client.get("/report/prezzi/").status_code == 403
    client.post("/committenti/scegli/", {"committente": dmg.pk, "torna": "/"})
    assert client.get("/utilita/scorporazione/").status_code == 200
    # Utente che vede solo ABB: la funzione per lui non c'è.
    profilo(amministratore).committenti.add(abb)
    client.force_login(User.objects.get(pk=amministratore.pk))
    assert client.get("/utilita/scorporazione/").status_code == 403


def test_pagina_funzioni(client, due, amministratore):
    _, abb = due
    client.force_login(amministratore)
    html = client.get(f"/committenti/{abb.pk}/funzioni/").content.decode()
    assert "Produzione" in html and "Utilità" in html and "Scorporazione di massa" in html
    attive = [f.codice for f in funzioni.registro() if f.codice != "magazzino:inventario"]
    r = client.post(f"/committenti/{abb.pk}/funzioni/", {"funzione": attive})
    assert r.status_code == 302
    abb.refresh_from_db()
    assert abb.funzioni == {"magazzino:inventario": False}
    assert "Funzioni" in client.get("/committenti/").content.decode()
