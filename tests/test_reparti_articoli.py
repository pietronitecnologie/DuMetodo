"""Utilità «Reparto degli articoli»: suggerimento dagli ordini, conferma dell'utente."""

from decimal import Decimal

import pytest
from django.contrib.auth.models import User

from metodo.anagrafica.models import Articolo
from metodo.core.models import Reparto
from metodo.core.permessi import applica_profilo
from metodo.ordini.models import Ordine, RigaOrdine
from metodo.utilita import reparti_articoli as ra

pytestmark = pytest.mark.django_db


@pytest.fixture
def dati():
    cl = Reparto.objects.create(codice="CL", nome="Conto lavoro")
    pls = Reparto.objects.create(codice="PLS", nome="Pulsanti")
    Reparto.objects.create(codice="ELT", nome="Elettronica")

    def ordine(numero, appendice="", reparto=None, articoli=()):
        o = Ordine.objects.create(serie="00001", numero=numero, appendice=appendice, anno=2026, reparto=reparto)
        for i, a in enumerate(articoli):
            RigaOrdine.objects.create(ordine=o, n_riga=str(i), articolo=a, qta=Decimal(1))
        return o

    for codice in ("ART-A", "ART-B", "ART-C"):
        Articolo.objects.create(codice=codice)
    Articolo.objects.create(codice="ART-OK", reparto=pls)
    ordine("1", "CL", articoli=["ART-A", "ART-B"])
    ordine("2", "CL", articoli=["ART-A", "ART-NUOVO"])
    ordine("3", "", reparto=pls, articoli=["ART-B"])
    ordine("4", "T1", articoli=["ART-B", "ART-OK"])
    return {"cl": cl, "pls": pls}


def test_suggerimenti(dati):
    p = {x.codice: x for x in ra.proposte(ra.codici_senza_reparto())}
    assert set(p) == {"ART-A", "ART-B", "ART-C", "ART-NUOVO"}  # ART-OK ha già il reparto
    assert p["ART-A"].suggerito == dati["cl"].pk and p["ART-A"].unanime and p["ART-A"].ordini == 2
    assert p["ART-B"].suggerito == dati["pls"].pk and not p["ART-B"].unanime  # 2 Pulsanti (reparto, T) su 3
    assert p["ART-B"].concordi == 2 and p["ART-B"].ordini == 3
    assert p["ART-C"].suggerito is None and p["ART-C"].ordini == 0
    assert not p["ART-NUOVO"].in_anagrafica and p["ART-NUOVO"].suggerito == dati["cl"].pk


def test_pagina_e_conferma(client, dati):
    u = User.objects.create_user("capo")
    applica_profilo(u, "Amministratore")
    client.force_login(u)
    pagina = client.get("/utilita/reparti-articoli/").content.decode()
    assert "ART-A" in pagina and "tutti i 2 ordini" in pagina and "2 ordini su 3" in pagina
    assert "ART-C" not in pagina  # di base solo quelli con un suggerimento
    assert "ART-C" in client.get("/utilita/reparti-articoli/", {"filtro": "senza"}).content.decode()
    r = client.post(
        "/utilita/reparti-articoli/",
        {
            "accetta": ["ART-A", "ART-NUOVO"],
            "reparto_ART-A": dati["cl"].pk,
            "reparto_ART-NUOVO": dati["pls"].pk,  # l'utente cambia il suggerimento
            "reparto_ART-B": dati["pls"].pk,  # proposto ma non accettato: non si salva
        },
    )
    assert r.status_code == 302
    assert Articolo.objects.get(codice="ART-A").reparto == dati["cl"]
    assert Articolo.objects.get(codice="ART-NUOVO").reparto == dati["pls"]  # creato in anagrafica
    assert Articolo.objects.get(codice="ART-B").reparto is None
    assert "Reparto degli articoli" in client.get("/utilita/").content.decode()


def test_non_sovrascrive_e_permessi(client, dati):
    capo = User.objects.create_user("capo")
    applica_profilo(capo, "Amministratore")
    assert ra.assegna(capo, {"ART-OK": dati["cl"].pk}) == 0  # aveva già un reparto
    assert Articolo.objects.get(codice="ART-OK").reparto == dati["pls"]
    operatore = User.objects.create_user("op")
    applica_profilo(operatore, "Operatore")
    client.force_login(operatore)
    assert client.get("/utilita/reparti-articoli/").status_code == 403
    with pytest.raises(ra.OperazioneNonConsentita):
        ra.assegna(operatore, {"ART-A": dati["cl"].pk})
