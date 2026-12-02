import re

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from metodo.core.permessi import F, richiede_permesso
from metodo.ordini.servizi import OperazioneNonConsentita

from . import servizi
from .models import Committente


class CommittenteForm(forms.ModelForm):
    class Meta:
        model = Committente
        fields = [
            "codice",
            "nome",
            "colore",
            "attivo",
            "ragione_sociale",
            "partita_iva",
            "indirizzo",
            "codice_fiscale",
            "cap",
            "citta",
            "provincia",
            "nazione",
            "dest_ragione_sociale",
            "dest_indirizzo",
            "dest_cap",
            "dest_citta",
            "dest_provincia",
        ]
        widgets = {"colore": forms.TextInput(attrs={"type": "color"})}
        help_texts = {
            "ragione_sociale": "Anagrafica del cliente: è il destinatario delle bolle emesse da Metodo.",
            "dest_ragione_sociale": "Compila la destinazione solo se la merce va in un luogo diverso dalla sede.",
        }

    def clean_provincia(self) -> str:
        return self.cleaned_data["provincia"].strip().upper()

    def clean_dest_provincia(self) -> str:
        return self.cleaned_data["dest_provincia"].strip().upper()

    def clean_nazione(self) -> str:
        return (self.cleaned_data["nazione"].strip().upper() or "IT")[:2]

    def clean_codice(self) -> str:
        codice = self.cleaned_data["codice"].strip().upper()
        if not re.fullmatch(r"[A-Z0-9_-]{1,20}", codice):
            raise forms.ValidationError("Solo lettere, cifre, - e _ (senza spazi).")
        return codice

    def clean(self) -> dict:
        dati = super().clean()
        if self.instance.pk and self.instance.predefinito and dati.get("attivo") is False:
            raise forms.ValidationError("Il committente predefinito non si può disattivare: prima scegline un altro.")
        return dati


@richiede_permesso(F.COMMITTENTI)
def lista(request: HttpRequest) -> HttpResponse:
    if request.method == "POST" and request.POST.get("predefinito", "").isdigit():
        try:
            c = servizi.imposta_predefinito(request.user, int(request.POST["predefinito"]))
        except OperazioneNonConsentita as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"{c} è ora il committente predefinito.")
        return redirect("committenti:lista")
    from django.db.models import Count

    qs = Committente.objects.annotate(n_ordini=Count("ordini")).order_by("-attivo", "nome")
    return render(request, "committenti/lista.html", {"committenti": qs})


@richiede_permesso(F.COMMITTENTI)
def modifica(request: HttpRequest, pk: int | None = None) -> HttpResponse:
    c = get_object_or_404(Committente, pk=pk) if pk else None
    form = CommittenteForm(request.POST or None, instance=c)
    if request.method == "POST" and form.is_valid():
        c = form.save()
        messages.success(request, f"Committente {c} salvato.")
        return redirect("committenti:lista")
    return render(
        request,
        "anagrafiche/modulo.html",
        {
            "form": form,
            "titolo": f"Committente {c}" if c else "Nuovo committente",
            "indietro": reverse("committenti:lista"),
            "etichetta_indietro": "Clienti committenti",
        },
    )


@require_POST
@login_required
def scegli(request: HttpRequest) -> HttpResponse:
    """Selettore in alto: cambia il committente su cui si lavora (vuoto = tutti)."""
    valore = request.POST.get("committente", "")
    try:
        c = servizi.scegli(request, int(valore) if valore.isdigit() else None)
    except OperazioneNonConsentita as exc:
        messages.error(request, str(exc))
    else:
        messages.info(request, f"Stai lavorando su {c}." if c else "Stai vedendo tutti i committenti.")
    torna = request.POST.get("torna", "")
    if not url_has_allowed_host_and_scheme(
        torna, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        torna = "/"
    return redirect(torna)


@login_required
def apri(request: HttpRequest, pk: int) -> HttpResponse:
    """Voce del menu diviso per cliente: passa a quel cliente e apre la pagina (``a``)."""
    from django.http import Http404

    try:
        servizi.scegli(request, pk)
    except OperazioneNonConsentita as exc:
        raise Http404 from exc
    pagina = request.GET.get("a", "/")
    if not pagina.startswith("/") or not url_has_allowed_host_and_scheme(
        pagina, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        pagina = "/"
    return redirect(pagina)


def _gruppi_impostazioni(request: HttpRequest, c: Committente) -> list:  # type: ignore[type-arg]
    """Gruppi con parametri per committente (Produzione, Importazione, Casella, Note, Email, Bolla e file tecnico,
    Flusso produttivo)."""
    from metodo.configurazione.registro import PARAMETRI, Gruppo

    return [g for g in Gruppo if any(p.gruppo == g and p.per_committente for p in PARAMETRI)]


@richiede_permesso(F.COMMITTENTI)
def impostazioni(request: HttpRequest, pk: int) -> HttpResponse:
    """Parametri propri del committente: produzione, importazione e casella ordini, note, email, bolla e file
    tecnico, flusso produttivo. Un campo vuoto vale come il committente predefinito (o niente, per i dati che
    appartengono solo a un cliente)."""
    from django.core.exceptions import ValidationError

    from metodo.configurazione import servizi as config
    from metodo.configurazione.forms import ParametriCommittenteForm

    c = get_object_or_404(Committente, pk=pk)
    if c.predefinito:
        return _impostazioni_predefinito(request, c)
    attivo = request.POST.get("gruppo") if request.method == "POST" else None
    forms_ = []
    for g in _gruppi_impostazioni(request, c):
        if attivo == g.name:
            form = ParametriCommittenteForm(g, c, request.POST)
            if form.is_valid():
                try:
                    config.scrivi_committente(
                        c, {p.chiave: form.cleaned_data[p.chiave] for p in form.parametri}, request.user
                    )
                except ValidationError as exc:
                    messages.error(request, " ".join(exc.messages))
                else:
                    for chiave in form.segreti_impostati:
                        if form.cleaned_data.get(f"{chiave}__cancella"):
                            config.cancella_segreto_committente(c, chiave, request.user)
                    messages.success(request, f"{g.value}: impostazioni di {c.nome} salvate.")
                    return redirect(
                        f"{reverse('committenti:impostazioni', args=[c.pk])}?aperto={g.name}#gruppo-{g.name}"
                    )
            else:
                messages.error(request, "Correggi gli errori evidenziati: nessun valore è stato salvato.")
        else:
            form = ParametriCommittenteForm(g, c)
        forms_.append(form)
    return render(
        request,
        "committenti/impostazioni.html",
        {"c": c, "forms": forms_, "aperto": request.GET.get("aperto", "")},
    )


def _impostazioni_predefinito(request: HttpRequest, c: Committente) -> HttpResponse:
    """Il predefinito ha i valori «generali»: qui si scrivono quelli (gli altri clienti li ereditano)."""
    from metodo.configurazione import servizi as config
    from metodo.configurazione.forms import ParametriGruppoForm
    from metodo.configurazione.models import ValoreCommittente

    attivo = request.POST.get("gruppo") if request.method == "POST" else None
    forms_ = []
    for g in _gruppi_impostazioni(request, c):
        if attivo == g.name:
            form = ParametriGruppoForm(g, request.POST, request.FILES, per_cliente=True)
            if form.is_valid():
                config.scrivi_molti({p.chiave: form.cleaned_data[p.chiave] for p in form.parametri}, request.user)
                for chiave in form.segreti_impostati:
                    if form.cleaned_data.get(f"{chiave}__cancella"):
                        config.cancella_segreto(chiave, request.user)
                # Eventuali valori «propri» salvati in passato per il predefinito non devono coprire quelli generali.
                ValoreCommittente.objects.filter(committente=c, chiave__in=[p.chiave for p in form.parametri]).delete()
                config.invalida_cache()
                messages.success(request, f"{g.value}: impostazioni di {c.nome} salvate.")
                return redirect(f"{reverse('committenti:impostazioni', args=[c.pk])}?aperto={g.name}#gruppo-{g.name}")
            messages.error(request, "Correggi gli errori evidenziati: nessun valore è stato salvato.")
        else:
            form = ParametriGruppoForm(g, per_cliente=True)
        forms_.append(form)
    return render(
        request,
        "committenti/impostazioni.html",
        {"c": c, "forms": forms_, "aperto": request.GET.get("aperto", ""), "predefinito": True},
    )


@richiede_permesso(F.COMMITTENTI)
def funzioni(request: HttpRequest, pk: int) -> HttpResponse:
    """Vecchio indirizzo (funzioni di un cliente): ora si assegnano i clienti alle funzioni, in una pagina sola."""
    get_object_or_404(Committente, pk=pk)
    return redirect(f"{reverse('committenti:funzioni_clienti')}#cliente-{pk}")


@richiede_permesso(F.COMMITTENTI)
def funzioni_clienti(request: HttpRequest) -> HttpResponse:
    """Per ogni funzione di Produzione, Spedizioni, Magazzino, Report e Utilità, i clienti che la usano."""
    from . import funzioni as registro_funzioni

    clienti = list(Committente.objects.filter(attivo=True).order_by("-predefinito", "nome"))
    if request.method == "POST":
        assegnate = set()
        for v in request.POST.getlist("assegna"):
            codice, _, cid = v.rpartition("@")
            if cid.isdigit() and codice in registro_funzioni.per_codice():
                assegnate.add((codice, int(cid)))
        # I clienti disattivati (non in pagina) conservano le loro scelte.
        attivi = {c.pk for c in clienti}
        for c in Committente.objects.exclude(pk__in=attivi):
            for f in registro_funzioni.registro():
                if registro_funzioni.attiva(c, f.codice):
                    assegnate.add((f.codice, c.pk))
        registro_funzioni.salva_assegnazioni(assegnate)
        messages.success(request, "Funzioni e clienti salvati.")
        return redirect("committenti:funzioni_clienti")
    predefinito = next((c for c in clienti if c.predefinito), None)
    sezioni: dict[str, list] = {}  # type: ignore[type-arg]
    for f in registro_funzioni.registro():
        sezioni.setdefault(f.sezione, []).append(
            {"f": f, "clienti": [(c, registro_funzioni.attiva(c, f.codice)) for c in clienti]}
        )
    return render(
        request,
        "committenti/funzioni_clienti.html",
        {"clienti": clienti, "sezioni": sezioni, "predefinito": predefinito},
    )
