import datetime as dt

from django import forms
from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from metodo.committenti import servizi as committenti
from metodo.consegne.servizi import etichette_xlsx
from metodo.core.permessi import F, ha_permesso, is_fornitore, richiede_permesso
from metodo.ordini.models import Ordine, RigaOrdine
from metodo.ordini.selezione import CampoOrdine
from metodo.ordini.servizi import OperazioneNonConsentita

from . import servizi
from .models import Annuncio


class SceltaOrdineForm(forms.Form):
    ordine = CampoOrdine(required=False)


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FUNZIONI_UTILITA = (
    F.UTILITA_ERRORI_IMPORTAZIONE,
    F.UTILITA_RISTAMPA_ETICHETTE,
    F.UTILITA_ANNUNCI,
    F.UTILITA_SCORPORAZIONE,
    F.UTILITA_CAMBIA_ORDINE,
    F.UTILITA_REPARTI_ARTICOLI,
    F.UTILITA_REGISTRO,
    F.IMPORTAZIONE,
)


def _data(v: str | None, default: dt.date | None = None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(v) if v else default
    except ValueError:
        return default


@require_GET
@richiede_permesso(*FUNZIONI_UTILITA)
def indice(request: HttpRequest) -> HttpResponse:
    return render(request, "utilita/indice.html")


# ----------------------------------------------------------------------------------------- annunci
@richiede_permesso(F.UTILITA_ANNUNCI)
def annunci(request: HttpRequest) -> HttpResponse:
    return render(request, "utilita/annunci.html", {"annunci": Annuncio.objects.select_related("creato_da")[:100]})


@richiede_permesso(F.UTILITA_ANNUNCI)
def annuncio(request: HttpRequest, pk: int | None = None) -> HttpResponse:
    a = get_object_or_404(Annuncio, pk=pk) if pk else None
    if request.method == "POST":
        try:
            servizi.salva_annuncio(
                request.user,
                a,
                data=_data(request.POST.get("data"), timezone.localdate()),
                testo=request.POST.get("testo", ""),
                attivo=request.POST.get("attivo") == "on",
                permanente=request.POST.get("permanente") == "on",
            )
            messages.success(request, "Annuncio salvato.")
            return redirect("utilita:annunci")
        except OperazioneNonConsentita as exc:
            messages.error(request, str(exc))
    return render(request, "utilita/annuncio.html", {"annuncio": a, "oggi": timezone.localdate()})


@require_POST
@richiede_permesso(F.UTILITA_ANNUNCI)
def annuncio_attiva(request: HttpRequest, pk: int) -> HttpResponse:
    a = servizi.attiva_disattiva(request.user, pk)
    messages.success(request, f"Annuncio {'attivato' if a.attivo else 'disattivato'}.")
    return redirect("utilita:annunci")


@require_GET
def annunci_attivi(request: HttpRequest) -> HttpResponse:
    """Frammento HTMX con gli annunci visibili: solo per gli utenti del Fornitore (come in Metodo)."""
    if not is_fornitore(request.user):
        return HttpResponse("")
    return render(request, "utilita/_annunci_attivi.html", {"annunci": Annuncio.objects.visibili()})


# ----------------------------------------------------------------------------------------- ristampa etichette
@richiede_permesso(F.UTILITA_RISTAMPA_ETICHETTE)
def ristampa_etichette(request: HttpRequest) -> HttpResponse:
    dati = request.POST if request.method == "POST" else request.GET
    numero = dati.get("numero", "").strip()
    anno = int(dati["anno"]) if dati.get("anno", "").isdigit() else timezone.localdate().year
    ordini = servizi.ordini_per_ddt(numero, anno, committenti.ids(request)) if numero else Ordine.objects.none()
    if request.method == "POST":
        scelti = ordini.filter(pk__in=servizi.ids_da_post(request.POST.getlist("ordine")))
        if scelti.exists():
            r = HttpResponse(etichette_xlsx(scelti), content_type=XLSX)
            r["Content-Disposition"] = f'attachment; filename="Etichette_DDT_{numero}_{anno}.xlsx"'
            return r
        messages.error(request, "Seleziona almeno un ordine.")
    altri_anni = [a for a in servizi.anni_del_ddt(numero) if a != anno] if numero and not ordini else []
    return render(
        request,
        "utilita/ristampa_etichette.html",
        {"numero": numero, "anno": anno, "ordini": ordini, "altri_anni": altri_anni},
    )


# ----------------------------------------------------------------------------------------- scorporazione
@richiede_permesso(F.UTILITA_SCORPORAZIONE)
def scorporazione(request: HttpRequest) -> HttpResponse:
    dati = request.POST if request.method == "POST" else request.GET
    oggi = timezone.localdate()
    dal = _data(dati.get("dal"), oggi - dt.timedelta(days=30))
    al = _data(dati.get("al"), oggi)
    articolo, variante = dati.get("articolo", ""), dati.get("variante", "")
    if request.method == "POST":
        try:
            visualizzate = committenti.controlla_ids(
                request,
                RigaOrdine.objects.all(),
                servizi.ids_da_post(request.POST.getlist("visualizzata")),
                "ordine__committente",
            )
            n = servizi.scorpora_massa(
                request.user,
                visualizzate,
                servizi.ids_da_post(request.POST.getlist("scorpora")),
            )
            messages.success(request, f"Aggiornate {n} righe." if n else "Nessuna modifica da salvare.")
        except OperazioneNonConsentita as exc:
            messages.error(request, str(exc))
    righe = (
        servizi.righe_consegnate(articolo, variante, dal, al, committenti.ids(request)) if articolo.strip() else None
    )
    return render(
        request,
        "utilita/scorporazione.html",
        {
            "righe": righe[:500] if righe is not None else None,
            "troppe": righe is not None and righe.count() > 500,
            "articolo": articolo,
            "variante": variante,
            "dal": dal,
            "al": al,
            "periodi": {
                "Settimana corrente": (oggi - dt.timedelta(days=oggi.weekday()), oggi),
                "Settimana scorsa": (
                    oggi - dt.timedelta(days=oggi.weekday() + 7),
                    oggi - dt.timedelta(days=oggi.weekday() + 1),
                ),
                "Mese corrente": (oggi.replace(day=1), oggi),
                "Mese scorso": (
                    (oggi.replace(day=1) - dt.timedelta(days=1)).replace(day=1),
                    oggi.replace(day=1) - dt.timedelta(days=1),
                ),
            },
        },
    )


# ----------------------------------------------------------------------------------------- cambia ordine
@richiede_permesso(F.UTILITA_CAMBIA_ORDINE)
def cambia_ordine_cerca(request: HttpRequest) -> HttpResponse:
    form = SceltaOrdineForm(request.GET or None)
    form.fields["ordine"].base = committenti.filtra(Ordine.objects.all(), request)
    if form.is_valid() and form.cleaned_data["ordine"]:
        return redirect("utilita:cambia_ordine", pk=form.cleaned_data["ordine"].pk)
    return render(request, "utilita/cambia_ordine_cerca.html", {"form": form})


@richiede_permesso(F.UTILITA_CAMBIA_ORDINE)
def cambia_ordine(request: HttpRequest, pk: int) -> HttpResponse:
    ordine = committenti.ordine_o_404(request, pk)
    if request.method == "POST":
        try:
            ordine = servizi.cambia_ordine(
                request.user,
                pk,
                numero=request.POST.get("numero", ""),
                serie=request.POST.get("serie", ""),
                appendice=request.POST.get("appendice", ""),
                data_scadenza=_data(request.POST.get("data_scadenza")),
                motivo=request.POST.get("motivo", ""),
            )
            messages.success(request, f"Ordine aggiornato: ora è {ordine.codice}.")
            return redirect(ordine)
        except OperazioneNonConsentita as exc:
            messages.error(request, str(exc))
    return render(
        request,
        "utilita/cambia_ordine.html",
        {
            "ordine": ordine,
            "correlati": servizi.ordini_correlati(ordine),
            "storico": ordine.storico_scadenze.select_related("utente")[:20],
            "vede_prezzi": ha_permesso(request.user, F.ORDINI_PREZZI),
        },
    )


# ----------------------------------------------------------------------------------------- reparto degli articoli
@richiede_permesso(F.UTILITA_REPARTI_ARTICOLI)
def reparti_articoli(request: HttpRequest) -> HttpResponse:
    from django.core.paginator import Paginator

    from metodo.core.models import Reparto

    from . import reparti_articoli as ra

    if request.method == "POST":
        scelte = {}
        for codice in request.POST.getlist("accetta"):
            pk = request.POST.get(f"reparto_{codice}", "")
            if pk.isdigit():
                scelte[codice] = int(pk)
        try:
            n = ra.assegna(request.user, scelte) if scelte else 0
            messages.success(request, f"Reparto assegnato a {n} articoli." if n else "Nessun articolo selezionato.")
        except OperazioneNonConsentita as exc:
            messages.error(request, str(exc))
        return redirect(request.get_full_path())
    cerca = request.GET.get("cerca", "").strip()
    filtro = request.GET.get("filtro", "suggeriti")
    elenco = ra.proposte(ra.codici_senza_reparto(cerca))
    if filtro == "suggeriti":
        elenco = [p for p in elenco if p.suggerito]
    elif filtro == "senza":
        elenco = [p for p in elenco if not p.suggerito]
    elenco.sort(key=lambda p: (not p.unanime, -p.ordini, p.codice))
    return render(
        request,
        "utilita/reparti_articoli.html",
        {
            "pagina": Paginator(elenco, 200).get_page(request.GET.get("pagina")),
            "reparti": Reparto.objects.filter(attivo=True).order_by("nome"),
            "cerca": cerca,
            "filtro": filtro,
        },
    )


# ----------------------------------------------------------------------------------------- importa ordini da file
CHIAVE_ATTESA = "importazione_in_attesa"
MAX_BYTE_ATTESA = 20 * 1024 * 1024


@richiede_permesso(F.IMPORTAZIONE)
def importa_ordini(request: HttpRequest) -> HttpResponse:
    """Importazione manuale dei file d'ordine .txt (anche più file): prima l'anteprima di cosa succederà, poi la
    conferma. Finché non si conferma, i file restano solo nella sessione dell'utente: niente viene salvato."""
    import base64
    import secrets

    from django.urls import reverse

    from metodo.importazione import servizi as importazione
    from metodo.importazione.views import CaricamentoForm

    azione = request.POST.get("azione", "")
    if request.method == "POST" and azione == "annulla":
        request.session.pop(CHIAVE_ATTESA, None)
        messages.info(request, "Importazione annullata: nessun file salvato.")
        return redirect("utilita:importa_ordini")

    if request.method == "POST" and azione == "conferma":
        attesa = request.session.get(CHIAVE_ATTESA) or {}
        if not attesa or attesa.get("token") != request.POST.get("token"):
            messages.error(request, "Anteprima scaduta o già usata: ricarica i file.")
            return redirect("utilita:importa_ordini")
        scelti = set(request.POST.getlist("scelto"))
        committente = committenti.accessibili(request.user).filter(pk=attesa.get("committente")).first()
        risultati = [
            importazione.importa_caricamento(f["nome"], base64.b64decode(f["dati"]), request.user, committente)
            for i, f in enumerate(attesa["file"])
            if str(i) in scelti
        ]
        request.session.pop(CHIAVE_ATTESA, None)
        if not risultati:
            messages.info(request, "Nessun file selezionato: niente importato.")
            return redirect("utilita:importa_ordini")
        messages.success(request, f"Importati {len(risultati)} file.")
        return render(request, "utilita/importa_ordini.html", {"risultati": risultati})

    form = CaricamentoForm(request.POST or None, request.FILES or None)
    scelta = committenti.accessibili(request.user)
    if request.method == "POST" and form.is_valid():
        file = [(f.name, f.read()) for f in form.cleaned_data["file"]]
        # Di chi sono gli ordini dei file: scelto nel modulo (con più committenti), altrimenti quello corrente.
        valore = request.POST.get("committente", "")
        committente = scelta.filter(pk=int(valore)).first() if valore.isdigit() else committenti.corrente(request)
        if committente is None:
            form.add_error(None, "Scegli il cliente committente degli ordini dei file.")
        elif sum(len(c) for _, c in file) > MAX_BYTE_ATTESA:
            form.add_error(None, "File troppo grandi in totale: caricane meno per volta.")
        else:
            anteprime = [importazione.anteprima(n, c, request.user, committente) for n, c in file]
            token = secrets.token_urlsafe(16)
            request.session[CHIAVE_ATTESA] = {
                "token": token,
                "committente": committente.pk,
                "file": [{"nome": n, "dati": base64.b64encode(c).decode()} for n, c in file],
            }
            return render(
                request,
                "utilita/importa_ordini.html",
                {
                    "anteprime": anteprime,
                    "token": token,
                    "url_file": reverse("importazione:pagina"),
                    "committente_file": committente if scelta.count() > 1 else None,
                },
            )
    return render(
        request,
        "utilita/importa_ordini.html",
        {
            "form": form,
            "committenti_caricamento": scelta if scelta.count() > 1 else None,
            "committente_corrente": committenti.corrente(request),
        },
    )
