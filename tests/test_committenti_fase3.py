"""Metodo v3, fase 3: impostazioni proprie di ogni cliente committente."""

import datetime as dt
from decimal import Decimal
from email.message import EmailMessage

import pytest
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.utils import timezone

from metodo.committenti import servizi as committenti
from metodo.committenti.models import Committente
from metodo.comunicazioni.models import EmailInUscita
from metodo.configurazione import servizi as config
from metodo.consegne import servizi as consegne
from metodo.core.permessi import applica_profilo
from metodo.importazione import posta
from metodo.importazione import servizi as importazione
from metodo.importazione.models import EsitoMessaggio, FileImportato, MessaggioEmail
from metodo.ordini.models import Ordine, RigaOrdine, StatoOrdine

from .aiuti import con_tutte_le_funzioni
from .test_importazione import file_txt, riga
from .test_posta import IMAP, FakeIMAP

OGGI = timezone.localdate()
BOLLA_ABB = "nome: ABB\nestensione: txt\nnome_file: BOLLA_ABB\n\n[riga]\n{riga.articolo};{riga.qta|intero}\n"


@pytest.fixture
def dmg(db):
    return Committente.objects.get(predefinito=True)


@pytest.fixture
def abb(db):
    return con_tutte_le_funzioni(Committente.objects.create(codice="ABB", nome="ABB", colore="#e30613"))


@pytest.fixture
def ufficio(db) -> User:
    u = User.objects.create_user("ufficio", password="password-di-test")
    applica_profilo(u, "Amministrazione")
    return User.objects.get(pk=u.pk)


def _in_spedizione(committente, numero="0000200"):
    o = Ordine.objects.create(
        committente=committente, serie="00040", numero=numero, anno=OGGI.year, stato=StatoOrdine.IN_SPEDIZIONE
    )
    RigaOrdine.objects.create(ordine=o, n_riga="0000001", articolo="P1", qta=Decimal(3), prezzo_unitario=Decimal(2))
    return o


# ----------------------------------------------------------------------------------------- lettura dei valori
def test_valori_propri_ereditati_e_riservati(dmg, abb):
    config.scrivi("consegna.tracciato_bolla", BOLLA_ABB.replace("ABB", "GEN"))
    config.scrivi("email.file_tecnico", "ddt@dmg.example")
    config.invalida_cache()
    # EREDITA: senza un valore suo vale il generale.
    assert "GEN" in config.leggi("consegna.tracciato_bolla", abb)
    # PROPRIO: gli indirizzi generali sono del predefinito, mai di ABB.
    assert config.leggi("email.file_tecnico", dmg) == ["ddt@dmg.example"]
    assert not config.leggi("email.file_tecnico", abb)
    config.scrivi_committente(abb, {"consegna.tracciato_bolla": BOLLA_ABB})
    assert config.leggi("consegna.tracciato_bolla", abb) == BOLLA_ABB
    assert config.leggi("consegna.tracciato_bolla", abb.pk) == BOLLA_ABB  # anche con l'id
    assert "GEN" in config.leggi("consegna.tracciato_bolla")
    config.scrivi_committente(abb, {"consegna.tracciato_bolla": None})  # vuoto: torna a ereditare
    assert "GEN" in config.leggi("consegna.tracciato_bolla", abb)
    with pytest.raises(ValidationError):
        config.scrivi_committente(abb, {"consegna.tracciato_bolla": "[sezione_sconosciuta]\n"})
    with pytest.raises(ValueError):
        config.scrivi_committente(abb, {"azienda.nome_fornitore": "X"})  # non si imposta per committente


def test_cambio_predefinito(dmg, abb, amministratore):
    config.scrivi("email.file_tecnico", "ddt@generale.example")
    config.invalida_cache()
    assert not config.leggi("email.file_tecnico", abb)
    committenti.imposta_predefinito(amministratore, abb.pk)
    config.invalida_cache()
    assert config.leggi("email.file_tecnico", abb) == ["ddt@generale.example"]
    assert not config.leggi("email.file_tecnico", dmg)


# ----------------------------------------------------------------------------------------- documenti
def test_bolla_file_tecnico_etichette_e_ddt_del_committente(ufficio, dmg, abb):
    config.scrivi_committente(
        abb,
        {
            "consegna.tracciato_bolla": BOLLA_ABB,
            "email.file_tecnico": "ddt@abb.example",
            "consegna.codice_fornitore_etichette": "F-ABB-77",
        },
    )
    o = _in_spedizione(abb)
    c = consegne.consegna(ufficio, ordini_ids=[o.pk])
    assert c.file_nome == "BOLLA_ABB.txt" and bytes(c.file_contenuto).startswith(b"P1;3")
    import io

    from openpyxl import load_workbook

    assert load_workbook(io.BytesIO(consegne.etichette_xlsx([o]))).active.cell(1, 9).value == "F-ABB-77"
    righe = list(c.righe.values_list("pk", flat=True))
    d = consegne.registra_ddt("A1", OGGI, righe, ufficio)
    assert d.email is not None and d.email.destinatari == ["ddt@abb.example"]


def test_email_delle_note_al_cliente_del_committente(abb, configura_email, operatore):
    from metodo.comunicazioni import servizi as note

    config.scrivi("note.notifica_email", True)
    config.scrivi_committente(abb, {"email.cliente": "note@abb.example"})
    config.invalida_cache()
    o = _in_spedizione(abb)
    note.aggiungi_nota(o, operatore, "Pronto domani", "CON")
    assert EmailInUscita.objects.filter(riferimento__startswith="nota:").get().destinatari == ["note@abb.example"]


# ----------------------------------------------------------------------------------------- ordini in arrivo
def _mail(mittente: str, message_id: str, numero="0004300") -> bytes:
    m = EmailMessage()
    m["From"], m["Subject"], m["Message-ID"] = mittente, "Ordine", message_id
    m.set_content("in allegato")
    m.add_attachment(file_txt(riga(ordine=numero)), maintype="text", subtype="plain", filename=f"OCL_{numero}_40.TXT")
    return m.as_bytes()


@pytest.mark.django_db(transaction=True)
@override_settings(ORDINI_IMAP=IMAP)
def test_casella_generale_smista_per_mittente():
    from metodo.committenti.models import predefinito_id
    from metodo.importazione.models import StatoCasella

    dmg = Committente.objects.get(pk=predefinito_id())  # anche dopo lo svuotamento dei test con transazioni
    abb = con_tutte_le_funzioni(Committente.objects.create(codice="ABB", nome="ABB"))
    StatoCasella.objects.create(  # casella già letta: si prendono i messaggi arrivati da ieri
        casella=f"{IMAP['USER']}@{IMAP['HOST']}/{IMAP['FOLDER']}", letto_fino_al=timezone.now() - dt.timedelta(days=1)
    )
    config.scrivi("casella.mittenti_ammessi", "ordini@dmg.example")
    config.scrivi_committente(abb, {"casella.mittenti_ammessi": "acquisti@abb.example"})
    config.invalida_cache()
    fake = FakeIMAP(
        {
            1: _mail("ordini@dmg.example", "<1@x>"),
            2: _mail("Acquisti <acquisti@abb.example>", "<2@x>"),  # stesso numero d'ordine, altro cliente
            3: _mail("spam@altro.example", "<3@x>"),
        }
    )
    esito = posta.leggi_casella(client_factory=lambda: fake)
    assert esito.file == 2
    assert set(Ordine.objects.values_list("committente__codice", "numero")) == {
        (dmg.codice, "0004300"),
        (abb.codice, "0004300"),
    }
    assert MessaggioEmail.objects.get(uid=3).esito == EsitoMessaggio.SCARTATO


def test_casella_propria_del_committente(dmg, abb):
    assert [c for c, _ in posta.caselle()] == []  # nessuna casella (né generale né di ABB)
    config.scrivi_committente(
        abb,
        {
            "casella.server": "imap.abb.example",
            "casella.utente": "ordini-abb",
            "casella.password": "segreta",
        },
    )
    elenco = posta.caselle()
    assert [c for c, _ in elenco] == [abb]
    assert elenco[0][1]["HOST"] == "imap.abb.example" and elenco[0][1]["PASSWORD"] == "segreta"
    assert config.leggi("casella.password") is None  # la password di ABB non è quella generale
    instrada = posta.instradamento_proprio(abb, [])
    assert instrada("chiunque@example.com") == abb.pk
    n = posta._elabora_messaggio("abb", 1, 1, _mail("x@abb.example", "<a@x>"), None, 10**6, instrada=instrada)
    assert n == 1 and Ordine.objects.get().committente == abb


def test_caricamento_manuale_per_committente(client, dmg, abb, amministratore):
    client.force_login(amministratore)
    from django.core.files.uploadedfile import SimpleUploadedFile

    file = SimpleUploadedFile("OCL_4300_40.TXT", file_txt(riga()))
    r = client.post("/importazione/", {"file": file, "committente": abb.pk})  # prima l'anteprima
    assert r.status_code == 200 and "Gli ordini saranno del cliente" in r.content.decode()
    assert not Ordine.objects.exists()
    token = client.session["importazione_in_attesa"]["token"]
    client.post("/utilita/importa-ordini/", {"azione": "conferma", "token": token, "scelto": ["0"]})
    assert Ordine.objects.get().committente == abb
    # Lo stesso file per l'altro committente non è un duplicato.
    f = importazione.importa(importazione.registra_file("OCL_4300_40.TXT", file_txt(riga()), "UPL", committente=dmg))
    assert f.ordini_creati == 1 and Ordine.objects.count() == 2
    assert FileImportato.objects.filter(committente=abb).count() == 1


# ----------------------------------------------------------------------------------------- pagina
def test_pagina_impostazioni_del_committente(client, dmg, abb, amministratore, ufficio):
    client.force_login(amministratore)
    url = f"/committenti/{abb.pk}/impostazioni/"
    pagina = client.get(url).content.decode()
    assert "Casella ordini" in pagina and "Dati fiscali" not in pagina
    r = client.post(
        url,
        {
            "gruppo": "CONSEGNA",
            "consegna-consegna.codice_fornitore_etichette": "F-77",
            "consegna-consegna.tracciato_bolla": "",
        },
    )
    assert r.status_code == 302
    assert config.leggi("consegna.codice_fornitore_etichette", abb) == "F-77"
    assert not config.ha_valore_proprio("consegna.tracciato_bolla", abb)
    r = client.post(url, {"gruppo": "CONSEGNA", "consegna-consegna.tracciato_bolla": "[sezione_sconosciuta]"})
    assert "da correggere" in r.content.decode()
    # Il predefinito ha i valori generali: casella compresa, e si salvano come generali.
    pagina = client.get(f"/committenti/{dmg.pk}/impostazioni/").content.decode()
    assert "Casella ordini" in pagina and "predefinito" in pagina
    r = client.post(
        f"/committenti/{dmg.pk}/impostazioni/",
        {
            "gruppo": "PRODUZIONE",
            "produzione-produzione.prezzo_resa_oraria": "50",
            "produzione-produzione.report_settimane": "9",
        },
    )
    assert r.status_code == 302
    config.invalida_cache()
    assert (
        config.leggi("produzione.prezzo_resa_oraria") == 50 and config.leggi("produzione.prezzo_resa_oraria", abb) == 50
    )
    pagina = client.get(url).content.decode()
    assert "Come DMG" in pagina or "Come " in pagina  # vuoto = come il predefinito
