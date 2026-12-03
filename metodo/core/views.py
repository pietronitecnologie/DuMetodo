from typing import Any

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from .permessi import F, ha_permesso

# Prima pagina accessibile, in ordine di priorità.
PAGINE_INIZIALI = (
    (F.ORDINI_VEDERE, "ordini:lista"),
    (F.REPORT_DASHBOARD, "report:dashboard"),
    (F.AGENDA, "pianificazione:agenda"),
    (F.PIANIFICAZIONE, "pianificazione:pagina"),
    (F.CONSEGNA, "consegne:pagina"),
    (F.MAGAZZINO_RICHIESTE, "magazzino:richieste"),
    (F.UTILITA_ANNUNCI, "utilita:indice"),
    (F.CONFIGURAZIONE, "configurazione:pagina"),
    (F.UTENTI_VEDERE, "utenti:lista"),
)


@login_required
def home(request: HttpRequest) -> HttpResponse:
    for codice, pagina in PAGINE_INIZIALI:
        if ha_permesso(request.user, codice):
            return redirect(pagina)
    return render(request, "nessun_permesso.html", status=403)


@login_required
def manuale(request: HttpRequest) -> HttpResponse:
    from . import manuale as m

    indice, corpo = m.html()
    return render(request, "manuale.html", {"indice": indice, "corpo": corpo})


@login_required
def manuale_md(request: HttpRequest) -> HttpResponse:
    from . import manuale as m

    r = HttpResponse(m.testo(), content_type="text/markdown; charset=utf-8")
    r["Content-Disposition"] = 'attachment; filename="manuale-utente-metodo.md"'
    return r


class AccessoView(LoginView):
    """Pagina di accesso: in più propone di scaricare l'ultima versione del client desktop per Windows."""

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        from metodo.client import aggiornamenti

        contesto = super().get_context_data(**kwargs)
        contesto["client_ultimo"] = aggiornamenti.ultima()
        return contesto
