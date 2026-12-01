"""Metodo v3: produzione, importazione, note, email, file tecnico e flusso si impostano per cliente."""

import datetime as dt
from decimal import Decimal

import pytest
from django.utils import timezone

from metodo.anagrafica.models import Articolo
from metodo.committenti.models import Committente
from metodo.configurazione import servizi as config
from metodo.core.models import Reparto
from metodo.ordini.models import Ordine, RigaOrdine, StatoOrdine
from metodo.ordini.servizi import ore_teoriche
from metodo.pianificazione import piano
from metodo.report import servizi as report

from .aiuti import con_tutte_le_funzioni

OGGI = timezone.localdate()


@pytest.fixture
def due(db):
    dmg = Committente.objects.get(predefinito=True)
    abb = con_tutte_le_funzioni(Committente.objects.create(codice="ABB", nome="ABB", colore="#e30613"))
    config.scrivi("produzione.prezzo_resa_oraria", "10")  # predefinito (valore generale)
    config.scrivi_committente(abb, {"produzione.prezzo_resa_oraria": "20"})
    config.invalida_cache()
    rep = Reparto.objects.create(codice="PLS", nome="Pulsanti", soglia_ore_settimanali=Decimal(100))
    Articolo.objects.create(codice="P1", reparto=rep, prezzo_riferimento=Decimal("1"))
    return dmg, abb


def _ordine(committente, numero, valore, **kw):
    o = Ordine.objects.create(
        committente=committente,
        serie="00040",
        numero=numero,
        appendice="T1",
        anno=OGGI.year,
        data_scadenza=OGGI,
        stato=kw.pop("stato", StatoOrdine.INSERITO),
    )
    RigaOrdine.objects.create(
        ordine=o,
        n_riga="0000001",
        articolo="P1",
        qta=Decimal(valore),
        prezzo_unitario=Decimal(1),
        data_scadenza=OGGI,
        **kw,
    )
    return o


def test_resa_oraria_del_cliente_riga_per_riga(due):
    dmg, abb = due
    o_dmg, o_abb = _ordine(dmg, "0000001", 100), _ordine(abb, "0000002", 100)
    assert ore_teoriche(o_dmg) == Decimal("10.00") and ore_teoriche(o_abb) == Decimal("5.00")
    p = piano.calcola()
    carico = sum((c.ore for r in p.righe for c in [r.arretrato, *r.settimane]), Decimal(0))
    assert carico == Decimal("15.00")  # 100/10 + 100/20
    assert config.resa_configurata([abb.pk]) and not p.resa_mancante
    # Report: arretrato e ore a scadenza, ognuno con la resa del suo cliente.
    lun = OGGI - dt.timedelta(days=OGGI.weekday())
    righe, _ = report.materiale_per_reparto([lun])
    assert righe[0]["tot_scadenza"] == Decimal("15.00")
    righe, _ = report.materiale_per_reparto([lun], [abb.pk])
    assert righe[0]["tot_scadenza"] == Decimal("5.00")


def test_consegnato_con_la_resa_del_cliente(due):
    dmg, abb = due
    for c, n in ((dmg, "0000003"), (abb, "0000004")):
        _ordine(c, n, 40, stato=StatoOrdine.CONSEGNATO, bolla_emessa=True, data_consegna=OGGI)
    lun = OGGI - dt.timedelta(days=OGGI.weekday())
    (s,) = report.produttivita([lun])
    assert s.valore == Decimal(80) and s.ore_teoriche == Decimal("6.00")  # 40/10 + 40/20


def test_report_di_pianificazione_per_cliente(due, django_capture_on_commit_callbacks):
    from metodo.comunicazioni.models import EmailInUscita
    from metodo.pianificazione.tasks import invia_report_pianificazione

    dmg, abb = due
    config.scrivi_molti({"pianificazione.report_automatico": True, "email.mittente": "metodo@x.it"})
    config.scrivi("email.report_produzione_to", "capo@dmg.it")  # predefinito
    config.scrivi_committente(abb, {"email.report_produzione_to": "capo@abb.it"})
    config.invalida_cache()
    _ordine(dmg, "0000005", 10)
    with django_capture_on_commit_callbacks():
        esito = invia_report_pianificazione()
    assert "ABB" in esito and dmg.codice in esito
    destinatari = sorted(tuple(e.destinatari) for e in EmailInUscita.objects.all())
    assert destinatari == [("capo@abb.it",), ("capo@dmg.it",)]
    assert EmailInUscita.objects.get(destinatari=["capo@abb.it"]).oggetto.endswith("ABB")


def test_lettura_casella_e_note_per_cliente(due):
    from metodo.importazione import posta

    dmg, abb = due
    config.scrivi("importazione.lettura_mail_attiva", False)  # spenta per il predefinito
    config.invalida_cache()
    assert config.leggi("importazione.lettura_mail_attiva", abb) is False  # vuoto = come il predefinito
    config.scrivi_committente(abb, {"importazione.lettura_mail_attiva": True, "note.notifica_email": False})
    config.invalida_cache()
    assert config.leggi("importazione.lettura_mail_attiva", abb) is True
    assert config.leggi("note.notifica_email", abb) is False and config.leggi("note.notifica_email", dmg) is True
    assert posta.leggi_casella().motivo in ("casella IMAP non configurata", "lettura automatica disattivata")


def test_configurazione_solo_impostazioni_comuni(client, due, amministratore):
    dmg, abb = due
    client.force_login(amministratore)
    html = client.get("/configurazione/").content.decode()
    for campo in (
        "produzione.prezzo_resa_oraria",
        "flusso.consegna_parziale",
        "consegna.tracciato_bolla",
        "note.notifica_email",
        "importazione.notifica_errori",
        "email.file_tecnico",
        "email.cliente",
    ):
        assert f'name="{campo.split(".")[0]}-{campo}"' not in html, campo
    assert 'name="email-email.mittente"' in html and 'name="ordini-ordini.serie_fast"' not in html
    assert 'name="azienda-azienda.nome_cliente"' not in html
    assert f"/committenti/{abb.pk}/impostazioni/" in html and f"/committenti/{dmg.pk}/impostazioni/" in html
    html = client.get(f"/committenti/{abb.pk}/impostazioni/").content.decode()
    for gruppo in (
        "Produzione",
        "Importazione ordini",
        "Note e comunicazioni",
        "Bolla, file tecnico ed etichette",
        "Flusso produttivo",
        "Indirizzi email",
    ):
        assert gruppo in html, gruppo
    assert f"Come {dmg.nome}" in html


def test_serie_fast_express_solo_del_cliente(due):
    from metodo.ordini.forms import FiltriOrdiniForm as FiltroOrdini

    dmg, abb = due
    config.scrivi_molti({"ordini.serie_fast": "43", "ordini.serie_express": "42"})  # DMG (predefinito)
    config.invalida_cache()
    assert config.leggi("ordini.serie_fast", abb) == ""  # non ereditata: ABB non ha ordini Fast
    f_dmg = Ordine.objects.create(committente=dmg, serie="00043", numero="1", anno=2026)
    f_abb = Ordine.objects.create(committente=abb, serie="00043", numero="1", anno=2026)
    form = FiltroOrdini({"categoria": "fast"})
    assert form.is_valid()
    assert list(form.filtra(Ordine.objects.all())) == [f_dmg]
    form = FiltroOrdini({"categoria": "standard"})
    assert form.is_valid() and list(form.filtra(Ordine.objects.all())) == [f_abb]


def test_ore_lavorate_dalle_aree_del_cliente(due):
    """Ore di un cliente = timbrate nelle sue aree (da chiunque); area condivisa divisa per ore prodotte."""
    from metodo.report import servizi as report
    from metodo.timbrature.models import Lavoratore, Timbratura

    dmg, abb = due
    pls = Reparto.objects.get(codice="PLS")  # di tutti (area condivisa)
    solo_abb = Reparto.objects.create(codice="ABB-CAB", nome="Cablaggi ABB")
    solo_abb.committenti.add(abb)
    lun = OGGI - dt.timedelta(days=OGGI.weekday())
    if lun + dt.timedelta(days=1) > OGGI:
        lun -= dt.timedelta(days=7)
    giorno = lun + dt.timedelta(days=1)
    mario = Lavoratore.objects.create(nome="Mario", cognome="Rossi", matricola="1", committente=dmg)

    def t(h, tipo, rep=None):
        momento = timezone.make_aware(dt.datetime.combine(giorno, dt.time(h)))
        Timbratura.objects.create(lavoratore=mario, tipo=tipo, momento=momento, reparto=rep)

    # Mario (lavoratore di DMG): 2 ore nell'area di ABB, 4 ore nell'area condivisa, poi esce.
    t(8, "ENT"), t(8, "IRP", solo_abb), t(10, "IRP", pls), t(14, "USC")
    # Nell'area condivisa DMG ha prodotto 3 volte ABB: 3 ore a DMG, 1 ad ABB.
    for c, n, valore in ((dmg, "0000020", 30), (abb, "0000021", 20)):
        _ordine(c, n, valore, stato=StatoOrdine.CONSEGNATO, bolla_emessa=True, data_consegna=giorno)
    ore = report.ore_lavorate([lun], [abb.pk])[lun]
    assert ore["usate"] == Decimal("3.00")  # 2 nella sua area + 1 della condivisa
    assert report.ore_lavorate([lun], [dmg.pk])[lun]["usate"] == Decimal("3.00")
    assert report.ore_lavorate([lun])[lun]["usate"] == Decimal("6.00")
    (s,) = report.produttivita([lun], [abb.pk])
    assert s.pezzi_ora == Decimal("6.67") and s.ore_teoriche == Decimal("1.00")  # 20 pezzi, 20 € / 20 €/h
