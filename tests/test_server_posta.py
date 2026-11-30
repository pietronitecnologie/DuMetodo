"""Server di posta in uscita (SMTP) configurabile da Configurazione → Email."""

import pytest
from django.core import mail

from metodo.comunicazioni import email
from metodo.configurazione import servizi as config
from metodo.configurazione.models import SegretoParametro, ValoreParametro


@pytest.mark.django_db
def test_parametri_smtp_e_connessione(settings):
    assert email.parametri_smtp() is None  # nessun server: vale il .env
    config.scrivi_molti(
        {
            "email.smtp_server": "smtp.esempio.it",
            "email.smtp_porta": "465",
            "email.smtp_sicurezza": "ssl",
            "email.smtp_utente": "metodo@esempio.it",
            "email.smtp_password": "Segreta-1",
        }
    )
    config.invalida_cache()
    p = email.parametri_smtp()
    assert (p["host"], p["port"], p["username"], p["password"], p["use_ssl"], p["use_tls"]) == (
        "smtp.esempio.it",
        465,
        "metodo@esempio.it",
        "Segreta-1",
        True,
        False,
    )
    assert not ValoreParametro.objects.filter(chiave="email.smtp_password").exists()
    assert "Segreta-1" not in SegretoParametro.objects.get(chiave="email.smtp_password").cifrato
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    c = email.connessione()
    assert (c.host, c.port, c.use_ssl, c.username) == ("smtp.esempio.it", 465, True, "metodo@esempio.it")
    # Valori scritti nella pagina (prova prima di salvare): prevalgono, password vuota = quella salvata.
    c = email.connessione(
        {"email.smtp_server": "altro.it", "email.smtp_porta": "587", "email.smtp_sicurezza": "starttls"}
    )
    assert (c.host, c.port, c.use_tls, c.password) == ("altro.it", 587, True, "Segreta-1")


@pytest.mark.django_db
def test_prova_invio_dalla_pagina(client, amministratore):
    client.force_login(amministratore)
    html = client.get("/configurazione/").content.decode()
    assert 'name="email-email.smtp_server"' in html and "Prova invio" in html
    r = client.post(
        "/configurazione/email/prova/", {"prova_a": "io@esempio.it", "email-email.mittente": "m@esempio.it"}
    )
    assert "spedita a io@esempio.it" in r.content.decode()
    assert mail.outbox[-1].to == ["io@esempio.it"] and mail.outbox[-1].from_email == "m@esempio.it"
    r = client.post("/configurazione/email/prova/", {"prova_a": "non-valido"})
    assert "indirizzo valido" in r.content.decode()
