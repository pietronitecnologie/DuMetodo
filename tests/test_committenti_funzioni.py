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
    # Di base ABB non ha le funzioni specifiche di DMG (scorporazione); si spegne anche «Controllo prezzi».
    funzioni.salva(abb, {f.codice for f in funzioni.registro() if not f.del_predefinito} - {"report:prezzi"})
    abb.refresh_from_db()
    assert abb.funzioni == {"report:prezzi": False}  # solo le differenze dal valore di base
    assert not funzioni.attiva(abb, "utilita:scorporazione") and funzioni.attiva(dmg, "utilita:scorporazione")
    client.force_login(amministratore)
    # «Tutti i clienti»: attiva per DMG, quindi disponibile.
    assert client.get("/utilita/scorporazione/").status_code == 200
    client.post("/committenti/scegli/", {"committente": abb.pk, "torna": "/"})
    r = client.get("/utilita/scorporazione/")
    assert r.status_code == 403 and "non è attiva" in r.content.decode()
    menu = client.get("/ordini/").content.decode()
    # Menu diviso per cliente: la voce c'è nella colonna di DMG, non in quella di ABB.
    assert f"/committenti/{dmg.pk}/apri/?a=%2Futilita%2Fscorporazione%2F" in menu
    assert f"/committenti/{abb.pk}/apri/?a=%2Futilita%2Fscorporazione%2F" not in menu
    assert f"/committenti/{abb.pk}/apri/?a=%2Futilita%2Fcambia-ordine%2F" in menu
    assert client.get("/report/prezzi/").status_code == 403
    client.post("/committenti/scegli/", {"committente": dmg.pk, "torna": "/"})
    assert client.get("/utilita/scorporazione/").status_code == 200
    # Utente che vede solo ABB: la funzione per lui non c'è.
    profilo(amministratore).committenti.add(abb)
    client.force_login(User.objects.get(pk=amministratore.pk))
    assert client.get("/utilita/scorporazione/").status_code == 403


def test_funzioni_specifiche_di_dmg(due):
    dmg, abb = due
    specifiche = {f.codice for f in funzioni.registro() if f.del_predefinito}
    assert {"consegne:pagina", "consegne:ddt", "magazzino:richieste", "utilita:scorporazione"} <= specifiche
    assert not {"utilita:registro", "utilita:annunci", "report:produttivita", "pianificazione:agenda"} & specifiche
    assert all(funzioni.attiva(dmg, c) for c in specifiche) and not any(funzioni.attiva(abb, c) for c in specifiche)
    funzioni.salva(abb, {f.codice for f in funzioni.registro() if not f.del_predefinito} | {"consegne:ddt"})
    abb.refresh_from_db()
    assert abb.funzioni == {"consegne:ddt": True} and funzioni.attiva(abb, "consegne:ddt")


def test_pagina_funzioni_e_clienti(client, due, amministratore):
    dmg, abb = due
    client.force_login(amministratore)
    assert client.get(f"/committenti/{abb.pk}/funzioni/")["Location"] == f"/committenti/funzioni/#cliente-{abb.pk}"
    html = client.get("/committenti/funzioni/").content.decode()
    assert "Scorporazione di massa" in html and f"specifica di {dmg.nome}" in html and "Funzioni e clienti" in html
    assert f'value="utilita:scorporazione@{dmg.pk}" data-cliente="{dmg.pk}" checked' in html
    assert f'value="utilita:scorporazione@{abb.pk}" data-cliente="{abb.pk}" aria' in html  # ABB: non spuntata
    # Si assegnano i clienti alle funzioni: DDT anche ad ABB, Inventario a nessuno.
    assegna = [f"{f.codice}@{dmg.pk}" for f in funzioni.registro() if f.codice != "magazzino:inventario"]
    assegna += [f"{f.codice}@{abb.pk}" for f in funzioni.registro() if not f.del_predefinito] + [
        f"consegne:ddt@{abb.pk}"
    ]
    assert client.post("/committenti/funzioni/", {"assegna": assegna}).status_code == 302
    dmg.refresh_from_db(), abb.refresh_from_db()
    assert dmg.funzioni == {"magazzino:inventario": False} and abb.funzioni == {"consegne:ddt": True}
    # Nel menu nessun segno «DMG» accanto alle voci.
    assert f"specifica di {dmg.nome}" not in client.get("/ordini/").content.decode()


def test_menu_diviso_per_cliente(client, due, amministratore):
    dmg, abb = due
    client.force_login(amministratore)
    html = client.get("/ordini/").content.decode()
    assert "dm-menu-clienti" in html and abb.nome in html
    # La voce di un cliente passa a quel cliente e apre la pagina.
    r = client.get(f"/committenti/{abb.pk}/apri/", {"a": "/report/"})
    assert r.status_code == 302 and r["Location"] == "/report/"
    assert client.session["committente"] == abb.pk
    html = client.get("/ordini/").content.decode()
    assert 'class="dropdown-item active"' in html  # «Elenco ordini» di ABB è la voce attiva
    assert client.get(f"/committenti/{abb.pk}/apri/", {"a": "https://altro.example/"})["Location"] == "/"
    # Utente con un solo cliente: menu normale, senza colonne.
    profilo(amministratore).committenti.add(dmg)
    client.force_login(User.objects.get(pk=amministratore.pk))
    html = client.get("/ordini/").content.decode()
    assert "dm-menu-clienti" not in html and 'href="/utilita/scorporazione/"' in html
    assert client.get(f"/committenti/{abb.pk}/apri/", {"a": "/"}).status_code == 404


def test_cliente_corrente_in_cookie_e_titolo(client, due, amministratore):
    dmg, abb = due
    client.force_login(amministratore)
    r = client.get("/ordini/")
    assert r.cookies["dm_cliente"].value == "tutti" and 'data-dm-cliente="tutti"' in r.content.decode()
    client.post("/committenti/scegli/", {"committente": abb.pk, "torna": "/"})
    r = client.get("/ordini/")
    html = r.content.decode()
    assert client.cookies["dm_cliente"].value == str(abb.pk) and f'data-dm-cliente="{abb.pk}"' in html
    assert "<title>Ordini · ABB · Metodo ·" in html  # nella scheda del client: «Ordini · ABB»
    # Utente con un solo cliente: niente cookie, niente controllo.
    profilo(amministratore).committenti.add(dmg)
    client.force_login(User.objects.get(pk=amministratore.pk))
    client.cookies.pop("dm_cliente", None)
    r = client.get("/ordini/")
    assert "dm_cliente" not in r.cookies and "data-dm-cliente" not in r.content.decode()
