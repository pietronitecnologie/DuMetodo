from __future__ import annotations

import datetime as dt
from typing import Any

from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from metodo.core.permessi import F, richiede_permesso

from .lavori import nome
from .models import Area, Attivita, Livello

GIORNI_SETTIMANA = {"*": "ogni giorno", "1-5": "lun-ven", "0,6": "sab-dom", "1-6": "lun-sab"}


def descrivi_pianificazione(t: Any) -> tuple[str, dt.timedelta | None]:
    """(testo in italiano, intervallo atteso tra due esecuzioni) di un PeriodicTask."""
    if t.interval_id:
        unita = {"minutes": ("minuto", "minuti"), "hours": ("ora", "ore"), "days": ("giorno", "giorni")}
        sing, plur = unita.get(t.interval.period, (t.interval.period, t.interval.period))
        testo = f"ogni {sing}" if t.interval.every == 1 else f"ogni {t.interval.every} {plur}"
        secondi = {"minutes": 60, "hours": 3600, "days": 86400}.get(t.interval.period, 1) * t.interval.every
        return testo, dt.timedelta(seconds=secondi)
    if t.crontab_id:
        c = t.crontab
        ora = f"{c.hour}:{int(c.minute):02d}" if c.hour.isdigit() and c.minute.isdigit() else f"{c.hour}h {c.minute}m"
        giorni = GIORNI_SETTIMANA.get(c.day_of_week, f"giorni {c.day_of_week}")
        attesa = dt.timedelta(days=3) if c.day_of_week == "1-5" else dt.timedelta(days=1)
        return f"{giorni} alle {ora}", attesa
    return "—", None


def stato_lavori() -> list[dict[str, Any]]:
    """I lavori programmati con l'ultima esecuzione e il suo esito; «in ritardo» se non gira da troppo."""
    try:
        from django_celery_beat.models import PeriodicTask
    except ImportError:
        return []
    adesso = timezone.now()
    out = []
    for t in PeriodicTask.objects.exclude(name__startswith="celery.").select_related("interval", "crontab"):
        quando, attesa = descrivi_pianificazione(t)
        ultimo = Attivita.objects.filter(lavoro=t.task).first()
        riferimento = ultimo.momento if ultimo else t.last_run_at
        in_ritardo = bool(
            t.enabled and attesa and riferimento and adesso - riferimento > attesa * 2 + dt.timedelta(minutes=5)
        )
        mai = t.enabled and riferimento is None
        out.append(
            {
                "nome": t.name or nome(t.task),
                "attivo": t.enabled,
                "quando": quando,
                "ultima": riferimento,
                "esecuzioni": t.total_run_count,
                "ultimo": ultimo,
                "in_ritardo": in_ritardo,
                "mai": mai,
            }
        )
    return out


def stato_caselle() -> list[Any]:
    try:
        from metodo.importazione.models import StatoCasella
    except ImportError:
        return []
    return list(StatoCasella.objects.all())


@require_GET
@richiede_permesso(F.UTILITA_REGISTRO)
def pagina(request: HttpRequest) -> HttpResponse:
    g = request.GET
    giorni = int(g["giorni"]) if g.get("giorni", "").isdigit() else 7
    qs = Attivita.objects.filter(momento__gte=timezone.now() - dt.timedelta(days=giorni))
    if g.get("area") in Area.values:
        qs = qs.filter(area=g["area"])
    match g.get("livello"):
        case "problemi":
            qs = qs.filter(livello__in=[Livello.AVVISO, Livello.ERRORE])
        case "errori":
            qs = qs.filter(livello=Livello.ERRORE)
    if cerca := g.get("cerca", "").strip():
        qs = qs.filter(Q(titolo__icontains=cerca) | Q(dettaglio__icontains=cerca))
    contesto = {
        "pagina": Paginator(qs, 100).get_page(g.get("pagina")),
        "aree": Area.choices,
        "giorni": giorni,
        "filtri": g,
    }
    if request.htmx:
        return render(request, "registro/_tabella.html", contesto)
    ultime_24 = Attivita.objects.filter(momento__gte=timezone.now() - dt.timedelta(hours=24))
    conteggi = dict(ultime_24.values_list("livello").annotate(n=Count("pk")))
    return render(
        request,
        "registro/pagina.html",
        {
            **contesto,
            "lavori": stato_lavori(),
            "caselle": stato_caselle(),
            "errori_24": conteggi.get(Livello.ERRORE, 0),
            "avvisi_24": conteggi.get(Livello.AVVISO, 0),
            "importati_24": ultime_24.filter(area=Area.IMPORTAZIONE).exclude(livello=Livello.ERRORE).count(),
        },
    )
