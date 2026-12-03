"""Eliminazione delle utenze: protezioni, conferma, dati che restano."""

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from metodo.comunicazioni.models import Lato, Nota
from metodo.core.permessi import applica_profilo
from metodo.core.utenti import OperazioneUtenti, elimina_utente


def test_elimina_utente_dalla_scheda(client, amministratore, operatore, ordine):
    nota = Nota.objects.create(
        ordine=ordine, autore=operatore, autore_nome="Op Eratore", lato=Lato.FORNITORE, testo="ok"
    )
    client.force_login(amministratore)
    html = client.get(f"/utenti/{operatore.pk}/").content.decode()
    assert "Elimina utenza" in html
    # Senza la conferma giusta non succede niente.
    client.post(f"/utenti/{operatore.pk}/", {"azione": "elimina", "conferma": "altro"})
    assert User.objects.filter(pk=operatore.pk).exists()
    r = client.post(f"/utenti/{operatore.pk}/", {"azione": "elimina", "conferma": operatore.username})
    assert r.status_code == 302 and r["Location"] == "/utenti/"
    assert not User.objects.filter(pk=operatore.pk).exists()
    nota.refresh_from_db()  # la nota resta, con il nome di chi l'ha scritta
    assert nota.autore is None and nota.autore_nome == "Op Eratore"
    # Nella propria scheda il riquadro non c'è.
    assert "Elimina utenza" not in client.get(f"/utenti/{amministratore.pk}/").content.decode()


def test_protezioni(amministratore, operatore, caporeparto):
    with pytest.raises(OperazioneUtenti, match="tua utenza"):
        elimina_utente(amministratore, amministratore, amministratore.username)
    with pytest.raises(OperazioneUtenti, match="permesso"):
        elimina_utente(operatore, caporeparto, caporeparto.username)
    # Chi gestisce gli utenti ma ha meno permessi non elimina un amministratore.
    gestore = User.objects.create_user("gestore")
    applica_profilo(gestore, "Operatore")
    from metodo.core.permessi import F, permessi_di

    gestore.user_permissions.add(*permessi_di([F.UTENTI_VEDERE, F.UTENTI_GESTIRE]))
    gestore = User.objects.get(pk=gestore.pk)
    with pytest.raises(OperazioneUtenti, match="permessi che tu non hai"):
        elimina_utente(gestore, amministratore, amministratore.username)
    # Ultimo superuser attivo.
    capo = User.objects.create_superuser("capo", password="x")
    altro = User.objects.create_superuser("altro", password="x")
    elimina_utente(capo, altro, "altro")
    with pytest.raises(OperazioneUtenti, match="tua utenza"):
        elimina_utente(capo, capo, "capo")


def test_chi_ha_tracciature_si_disattiva(amministratore, operatore):
    from metodo.tracciatura.models import Modello, Tracciatura

    m = Modello.objects.create(nome="Collaudo")
    Tracciatura.objects.create(modello=m, momento=timezone.now(), operatore=operatore)
    with pytest.raises(OperazioneUtenti, match="tracciature"):
        elimina_utente(amministratore, operatore, operatore.username)
    assert User.objects.filter(pk=operatore.pk).exists()
