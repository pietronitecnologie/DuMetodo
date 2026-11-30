"""Firma HTML delle email in uscita (Configurazione → Email)."""

import pytest
from django.core import mail

from metodo.comunicazioni import email
from metodo.comunicazioni.models import EmailInUscita
from metodo.configurazione import servizi as config

FIRMA = (
    '<p><b>Mario Rossi</b><br>Ufficio produzione</p><p><a href="https://esempio.it">esempio.it</a> · '
    '<a href="javascript:alert(1)" onclick="x()">clic</a></p><script>alert(1)</script>'
)


@pytest.mark.django_db
def test_firma_ripulita_e_aggiunta(django_capture_on_commit_callbacks):
    config.scrivi("email.firma_html", FIRMA)
    config.invalida_cache()
    salvata = config.leggi("email.firma_html")
    assert "<script" not in salvata and "javascript:" not in salvata and "onclick" not in salvata
    assert "<b>Mario Rossi</b>" in salvata and 'href="https://esempio.it"' in salvata
    with django_capture_on_commit_callbacks(execute=True):
        e = email.accoda(oggetto="Prova", corpo_testo="Ciao", mittente="m@x.it", destinatari=["a@x.it"])
    e = EmailInUscita.objects.get(pk=e.pk)
    assert e.corpo_testo.startswith("Ciao\n\n-- \nMario Rossi\nUfficio produzione")
    assert e.corpo_html.endswith(f'<br><div class="firma">{salvata}</div>') and "Ciao" in e.corpo_html
    inviata = mail.outbox[-1]
    assert "Mario Rossi" in inviata.body and "<b>Mario Rossi</b>" in inviata.alternatives[0][0]
    # Senza firma (o con firma=False) il messaggio resta com'era.
    e2 = email.accoda(oggetto="X", corpo_testo="T", mittente="m@x.it", destinatari=["a@x.it"], firma=False)
    assert (e2.corpo_testo, e2.corpo_html) == ("T", "")


@pytest.mark.django_db
def test_firma_nella_pagina_configurazione(client, amministratore):
    client.force_login(amministratore)
    r = client.post(
        "/configurazione/",
        {
            "gruppo": "EMAIL",
            "email-email.firma_html": FIRMA,
            "email-email.smtp_porta": "587",
            "email-email.smtp_sicurezza": "starttls",
        },
    )
    assert r.status_code == 302
    config.invalida_cache()  # nei test la transazione non arriva al commit
    html = client.get("/configurazione/?aperto=EMAIL").content.decode()
    assert "Anteprima della firma salvata" in html and "<script>alert(1)</script>" not in html


@pytest.mark.django_db
def test_prova_invio_con_la_firma(client, amministratore):
    config.scrivi("email.firma_html", "<p><b>Firma salvata</b></p>")
    config.invalida_cache()
    client.force_login(amministratore)
    # Senza il campo nella richiesta: la firma salvata.
    r = client.post("/configurazione/email/prova/", {"prova_a": "io@esempio.it"})
    assert "spedita" in r.content.decode()
    m = mail.outbox[-1]
    assert "Firma salvata" in m.body and "<b>Firma salvata</b>" in m.alternatives[0][0]
    # Con la firma scritta nella pagina (non ancora salvata): quella, ripulita.
    client.post(
        "/configurazione/email/prova/",
        {"prova_a": "io@esempio.it", "email-email.firma_html": "<i>Nuova</i><script>x()</script>"},
    )
    html = mail.outbox[-1].alternatives[0][0]
    assert "<i>Nuova</i>" in html and "<script" not in html and "Firma salvata" not in html
