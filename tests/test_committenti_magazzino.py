"""Metodo v3: richieste materiali e DDT in ingresso di un cliente, con la sua configurazione di magazzino."""

import pytest
from django.contrib.auth.models import User

from metodo.committenti.models import Committente
from metodo.comunicazioni.models import EmailInUscita
from metodo.configurazione import servizi as config
from metodo.core.models import Reparto
from metodo.core.utenti import profilo
from metodo.magazzino import servizi
from metodo.magazzino.models import DDTIngresso, RichiestaMateriale
from metodo.ordini.servizi import OperazioneNonConsentita

from .aiuti import con_tutte_le_funzioni
from .test_magazzino import CSV


@pytest.fixture
def due(db):
    dmg = Committente.objects.get(predefinito=True)
    abb = con_tutte_le_funzioni(Committente.objects.create(codice="ABB", nome="ABB", colore="#e30613"))
    pls = Reparto.objects.create(codice="GK01-PLS", nome="Pulsanti")
    ett = Reparto.objects.create(codice="GK01-ETT", nome="Elettronica")
    config.scrivi_molti({"email.magazzino_cliente": "mag@dmg.it", "magazzino.reparti_richieste": "GK01-PLS"})
    config.scrivi_committente(abb, {"email.magazzino_cliente": "mag@abb.it", "magazzino.reparti_richieste": "GK01-ETT"})
    config.invalida_cache()
    return dmg, abb, pls, ett


def test_richieste_per_cliente(due, amministratore, django_capture_on_commit_callbacks):
    dmg, abb, pls, ett = due
    assert servizi.reparti_richieste(dmg) == [pls] and servizi.reparti_richieste(abb) == [ett]
    r_dmg, _ = servizi.richiedi_materiale(amministratore, pls, "X1", committente=dmg)
    r_abb, creata = servizi.richiedi_materiale(amministratore, pls, "X1", committente=abb)
    assert creata and r_abb.pk != r_dmg.pk  # stessa richiesta, clienti diversi: due richieste
    assert list(servizi.richieste_aperte(pls, abb)) == [r_abb]
    assert pls in servizi.reparti_richieste(abb)  # ha una richiesta aperta di ABB
    with django_capture_on_commit_callbacks():
        m = servizi.invia_email_richieste(amministratore, pls, "MANCANTE", tutte_da_comunicare=True, committente=abb)
    assert m.destinatari == ["mag@abb.it"] and [r.pk for r in m.richieste] == [r_abb.pk]
    assert EmailInUscita.objects.get().destinatari == ["mag@abb.it"]
    # Un cliente senza destinatari suoi non usa quelli del predefinito.
    altro = con_tutte_le_funzioni(Committente.objects.create(codice="ALT", nome="Altro"))
    servizi.richiedi_materiale(amministratore, pls, "X2", committente=altro)
    with pytest.raises(OperazioneNonConsentita, match="impostazioni del cliente"):
        servizi.invia_email_richieste(amministratore, pls, "MANCANTE", tutte_da_comunicare=True, committente=altro)


def test_ddt_in_ingresso_per_cliente(due, amministratore):
    dmg, abb, pls, _ = due
    r_dmg, _ = servizi.richiedi_materiale(amministratore, pls, "18140075BR", committente=dmg)
    r_abb, _ = servizi.richiedi_materiale(amministratore, pls, "18140075BR", committente=abb)
    esito = servizi.importa_file_ddt(amministratore, "ddt.csv", CSV.encode("cp1252"), abb)
    assert all(d.committente == abb for d in esito.ddt) and esito.richieste_chiuse == 1
    r_dmg.refresh_from_db(), r_abb.refresh_from_db()
    assert r_abb.ricevuta and not r_dmg.ricevuta  # chiude solo le richieste fatte ad ABB
    # Lo stesso documento per l'altro cliente è un altro DDT.
    servizi.importa_file_ddt(amministratore, "ddt.csv", CSV.encode("cp1252"), dmg)
    assert DDTIngresso.objects.filter(numero="33").count() == 2
    config.scrivi_committente(abb, {"magazzino.dimensione_massima_file_ddt_mb": "1"})
    config.invalida_cache()
    assert (
        servizi.dimensione_massima_file(abb) == 1024 * 1024 and servizi.dimensione_massima_file(dmg) == 5 * 1024 * 1024
    )


def test_pagine_magazzino_per_cliente(client, due, amministratore):
    dmg, abb, pls, ett = due
    servizi.richiedi_materiale(amministratore, pls, "X1", committente=dmg)
    r_abb, _ = servizi.richiedi_materiale(amministratore, ett, "Y1", committente=abb)
    client.force_login(amministratore)
    # Con «Tutti i clienti» si chiede di scegliere il cliente.
    assert "Scegli in alto il cliente" in client.get("/magazzino/richieste/", follow=True).content.decode()
    client.post("/committenti/scegli/", {"committente": abb.pk, "torna": "/"})
    html = client.get("/magazzino/richieste/").content.decode()
    assert "Elettronica" in html
    html = client.get(f"/magazzino/richieste/reparto/{ett.codice}/").content.decode()
    assert "Y1" in html and "X1" not in html
    client.post(f"/magazzino/richieste/reparto/{pls.codice}/aggiungi/", {"codice": "Z9"})
    assert RichiestaMateriale.objects.get(codice="Z9").committente == abb
    # Utente che vede solo DMG non tocca le richieste di ABB.
    profilo(amministratore).committenti.add(dmg)
    client.force_login(User.objects.get(pk=amministratore.pk))
    assert client.post(f"/magazzino/richieste/{r_abb.pk}/elimina/").status_code == 404
    # Configurazione: il magazzino non c'è più, è nelle impostazioni del cliente.
    assert 'name="magazzino-magazzino.reparti_richieste"' not in client.get("/configurazione/").content.decode()
    assert "magazzino.reparti_richieste" in client.get(f"/committenti/{dmg.pk}/impostazioni/").content.decode()
