from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse, HttpResponseForbidden
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from urllib.parse import urlencode

import datetime

import xlsxwriter

from .fetcher import fetch_tickets_from_mail
from .forms import (
    TicketCloseForm,
    TicketCreateForm,
    TicketLinkOrdineForm,
    TicketReplyForm,
)
from .models import Ticket


def is_geko(user):
    return user.is_authenticated and user.groups.filter(name="Geko").exists()


def is_geko_admin(user):
    return user.is_authenticated and user.groups.filter(name="Geko Admin").exists()


def _apply_ticket_state_change(request, ticket, new_state):
    new_state = new_state.upper()
    if new_state not in {"INS", "LAV", "CLO"}:
        return HttpResponseForbidden("Stato non valido")

    now = timezone.now()
    if new_state == "LAV":
        ticket.stato = "LAV"
        if not ticket.data_lavorazione:
            ticket.data_lavorazione = now
        if not ticket.assigned_to:
            ticket.assigned_to = request.user
        ticket.save()
        return None

    if new_state == "CLO":
        if is_geko(request.user):
            form = TicketCloseForm(request.POST, instance=ticket)
            if form.is_valid():
                ticket = form.save(commit=False)
        ticket.stato = "CLO"
        if not ticket.data_lavorazione:
            ticket.data_lavorazione = now
        ticket.data_chiusura = now
        ticket.save()
        return None

    ticket.stato = "INS"
    ticket.save()
    return None


@login_required
def ticket_list(request):
    qs = Ticket.objects.all().select_related("assigned_to")
    stato = request.GET.get("stato", "")
    q = request.GET.get("q", "").strip()

    if stato:
        qs = qs.filter(stato=stato)
    if q:
        qs = qs.filter(titolo__icontains=q)

    paginator = Paginator(qs, 25)
    page = paginator.get_page(request.GET.get("page"))

    counts = {
        "INS": Ticket.objects.filter(stato="INS").count(),
        "LAV": Ticket.objects.filter(stato="LAV").count(),
        "CLO": Ticket.objects.filter(stato="CLO").count(),
        "ALL": Ticket.objects.count(),
    }

    return render(
        request,
        "Tickets/list.html",
        {
            "site": "Metodo",
            "app": "TICKET",
            "page": page,
            "tickets": page.object_list,
            "stato": stato,
            "q": q,
            "counts": counts,
            "is_geko": is_geko(request.user),
        },
    )


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    reply_form = TicketReplyForm()
    close_form = TicketCloseForm(instance=ticket)
    link_form = TicketLinkOrdineForm(instance=ticket)

    return render(
        request,
        "Tickets/detail.html",
        {
            "site": "Metodo",
            "app": "TICKET",
            "ticket": ticket,
            "replies": ticket.replies.select_related("user").all(),
            "reply_form": reply_form,
            "close_form": close_form,
            "link_form": link_form,
            "is_geko": is_geko(request.user),
            "is_geko_admin": is_geko_admin(request.user),
        },
    )


@login_required
def ticket_reply(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if request.method != "POST":
        return redirect("ticket_detail", pk=pk)

    form = TicketReplyForm(request.POST)
    if form.is_valid():
        reply = form.save(commit=False)
        reply.ticket = ticket
        reply.user = request.user
        reply.is_email = False
        reply.save()
    return redirect("ticket_detail", pk=pk)


@login_required
def ticket_change_state(request, pk, new_state):
    ticket = get_object_or_404(Ticket, pk=pk)
    if request.method != "POST":
        return redirect("ticket_detail", pk=pk)

    response = _apply_ticket_state_change(request, ticket, new_state)
    if response is not None:
        return response

    return redirect("ticket_detail", pk=pk)


@login_required
def ticket_close_from_order(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if request.method != "POST":
        return redirect("ticket_detail", pk=pk)

    response = _apply_ticket_state_change(request, ticket, "CLO")
    if response is not None:
        return response

    query = urlencode(
        {
            "order": (request.POST.get("ordine", "") or "").strip(),
            "serie": (request.POST.get("serie", "") or "").strip(),
            "anno": (request.POST.get("anno", "") or "").strip(),
            "appendice": (request.POST.get("appendice", "") or "").strip(),
        }
    )
    return redirect(f"{reverse('ModalOrdine')}?{query}")


@login_required
def ticket_link_ordine(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if request.method == "POST":
        form = TicketLinkOrdineForm(request.POST, instance=ticket)
        if form.is_valid():
            form.save()
    return redirect("ticket_detail", pk=pk)


@login_required
def ticket_create(request):
    if request.method == "POST":
        form = TicketCreateForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.created_by = request.user
            ticket.save()
            return redirect("ticket_detail", pk=ticket.pk)
    else:
        form = TicketCreateForm()
    return render(request, "Tickets/create.html", {"site": "Metodo", "app": "TICKET", "form": form})


@login_required
def ticket_create_from_order(request):
    if request.method != "POST":
        return redirect("ticket_create")

    rif = (request.POST.get("ordine", "") or "").strip()
    serie = (request.POST.get("serie", "") or "").strip()
    anno = (request.POST.get("anno", "") or "").strip()
    appendice = (request.POST.get("appendice", "") or "").strip()

    if not all([rif, serie, anno, appendice]):
        return redirect("ticket_create")

    from Prod.models import Ordine

    ordine = get_object_or_404(
        Ordine,
        rif_ordine=rif,
        serie=serie,
        anno=anno,
        appendice=appendice,
    )

    user_label = (request.user.get_full_name() or request.user.get_username()).strip()
    commessa = f"{ordine.serie}.{ordine.rif_ordine}.{ordine.appendice}.{ordine.anno}"
    note_texts = [nota.testo.strip() for nota in ordine.note.all() if getattr(nota, "testo", "") and nota.testo.strip()]
    now = timezone.now()

    ticket = Ticket.objects.create(
        titolo=f"{user_label} - Problema {commessa}",
        corpo="\n".join(note_texts),
        mittente=user_label,
        ordine=commessa,
        created_by=request.user,
        assigned_to=request.user,
        stato="LAV",
        data_lavorazione=now,
    )

    query = urlencode(
        {
            "order": rif,
            "serie": serie,
            "anno": anno,
            "appendice": appendice,
        }
    )
    return redirect(f"{reverse('ModalOrdine')}?{query}")


@login_required
def ticket_fetch_now(request):
    """Manual trigger for the mail fetch."""
    count = 0
    try:
        count = fetch_tickets_from_mail()
    except Exception:
        pass
    return redirect("ticket_list")


@login_required
def ticket_bar(request):
    """HTML snippet renderizzato per la barra inferiore: ticket in stato INS."""
    tickets = Ticket.objects.filter(stato="INS").order_by("-data_inserimento")[:50]
    return render(request, "Tickets/_bar.html", {"tickets": tickets})


@login_required
def ticket_delete(request, pk):
    """Eliminazione ticket: riservata al gruppo 'Geko Admin'."""
    if not is_geko_admin(request.user):
        return HttpResponseForbidden("Operazione non consentita")
    ticket = get_object_or_404(Ticket, pk=pk)
    if request.method == "POST":
        ticket.delete()
        return redirect("ticket_list")
    return redirect("ticket_detail", pk=pk)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _format_tempo(delta):
    """Format a timedelta as 'HH:MM' or '-'."""
    if not delta:
        return "-"
    total_minutes = int(delta.total_seconds() // 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}"


def _tempo_hours_decimal(delta):
    """Convert a timedelta to decimal hours."""
    if not delta:
        return None
    return round(delta.total_seconds() / 3600, 2)


def _ticket_tempo_speso(t):
    """Compute total spent time as person-time for a ticket."""
    persone = t.num_persone if t.num_persone and t.num_persone > 0 else 1

    if t.num_ore is not None:
        total_minutes = int(round(float(t.num_ore) * persone * 60))
        return datetime.timedelta(minutes=total_minutes)

    if t.data_lavorazione and t.data_chiusura:
        return (t.data_chiusura - t.data_lavorazione) * persone

    return None


def _ticket_row(t):
    """Return a serializable row for a ticket export."""
    tempo_speso = _ticket_tempo_speso(t)
    return {
        "id": t.id,
        "data": t.data_inserimento,
        "ora": t.data_inserimento.strftime("%H:%M") if t.data_inserimento else "",
        "data_lavorazione": t.data_lavorazione,
        "ora_lavorazione": t.data_lavorazione.strftime("%H:%M") if t.data_lavorazione else "",
        "mittente": t.mittente or "",
        "titolo": t.titolo or "",
        "oggetto": t.oggetto_mail or "",
        "stato": dict(t._meta.get_field("stato").choices).get(t.stato, t.stato),
        "ordine": t.ordine or "",
        "persone": t.num_persone if t.num_persone is not None else "",
        "ore": float(t.num_ore) if t.num_ore is not None else "",
        "tempo_speso": _format_tempo(tempo_speso),
        "tempo_speso_ore": _tempo_hours_decimal(tempo_speso),
        "tempo": _format_tempo(tempo_speso),
        "data_chiusura": t.data_chiusura,
        "ora_chiusura": t.data_chiusura.strftime("%H:%M") if t.data_chiusura else "",
        "assegnato": str(t.assigned_to) if t.assigned_to else "",
    }


def _filtered_qs(request):
    qs = Ticket.objects.all().select_related("assigned_to")
    stato = request.GET.get("stato", "")
    q = request.GET.get("q", "").strip()
    mese = request.GET.get("mese", "")  # 'YYYY-MM'
    if stato:
        qs = qs.filter(stato=stato)
    if q:
        qs = qs.filter(titolo__icontains=q)
    if mese:
        try:
            year, month = mese.split("-")
            qs = qs.filter(data_inserimento__year=int(year), data_inserimento__month=int(month))
        except (ValueError, TypeError):
            pass
    return qs


# ---------------------------------------------------------------------------
# Vista per mese
# ---------------------------------------------------------------------------

MONTH_NAMES_IT = [
    "", "Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
    "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre",
]


@login_required
def ticket_month(request):
    """Vista raggruppata per mese con statistiche."""
    today = timezone.now().date()
    mese_param = request.GET.get("mese", "")
    if mese_param:
        try:
            year, month = mese_param.split("-")
            selected_year, selected_month = int(year), int(month)
        except (ValueError, TypeError):
            selected_year, selected_month = today.year, today.month
    else:
        selected_year, selected_month = today.year, today.month

    # Statistiche aggregate per mese (ultimi 12 mesi)
    one_year_ago = today.replace(day=1) - datetime.timedelta(days=365)
    months_qs = (
        Ticket.objects.filter(data_inserimento__date__gte=one_year_ago)
        .annotate(month=TruncMonth("data_inserimento"))
        .values("month")
        .annotate(
            totale=Count("id"),
            chiusi=Count("id", filter=Q(stato="CLO")),
            ore_tot=Sum("num_ore"),
            persone_avg=Avg("num_persone"),
        )
        .order_by("-month")
    )

    months_list = []
    for row in months_qs:
        d = row["month"]
        months_list.append({
            "key": d.strftime("%Y-%m"),
            "label": f"{MONTH_NAMES_IT[d.month]} {d.year}",
            "year": d.year,
            "month": d.month,
            "totale": row["totale"],
            "chiusi": row["chiusi"],
            "ore_tot": float(row["ore_tot"]) if row["ore_tot"] is not None else 0,
            "persone_avg": float(row["persone_avg"]) if row["persone_avg"] is not None else 0,
            "active": d.year == selected_year and d.month == selected_month,
        })

    # Ticket del mese selezionato
    tickets_qs = (
        Ticket.objects.filter(
            data_inserimento__year=selected_year,
            data_inserimento__month=selected_month,
        )
        .select_related("assigned_to")
        .order_by("-data_inserimento")
    )

    rows = [_ticket_row(t) for t in tickets_qs]

    totals = {
        "count": tickets_qs.count(),
        "chiusi": tickets_qs.filter(stato="CLO").count(),
        "ore": sum((r["tempo_speso_ore"] or 0) for r in rows),
        "persone_avg": tickets_qs.aggregate(a=Avg("num_persone"))["a"] or 0,
    }

    return render(
        request,
        "Tickets/month.html",
        {
            "site": "Metodo",
            "app": "TICKET",
            "months": months_list,
            "selected_label": f"{MONTH_NAMES_IT[selected_month]} {selected_year}",
            "selected_key": f"{selected_year:04d}-{selected_month:02d}",
            "rows": rows,
            "totals": totals,
            "is_geko": is_geko(request.user),
        },
    )


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

@login_required
def ticket_export_list(request):
    """Esporta la lista filtrata in XLSX."""
    qs = _filtered_qs(request).order_by("-data_inserimento")

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    filename = "tickets_" + timezone.now().strftime("%Y%m%d_%H%M") + ".xlsx"
    response["Content-Disposition"] = f"attachment; filename={filename}"

    wb = xlsxwriter.Workbook(response, {"in_memory": True, "remove_timezone": True})
    ws = wb.add_worksheet("Tickets")

    header_fmt = wb.add_format({
        "bold": True, "bg_color": "#343a40", "font_color": "white",
        "align": "left", "valign": "vcenter", "border": 1,
    })
    date_fmt = wb.add_format({"num_format": "dd/mm/yyyy hh:mm"})
    decimal_fmt = wb.add_format({"num_format": "0.00", "valign": "top"})
    subtotal_label_fmt = wb.add_format({"bold": True, "bg_color": "#f1f3f5", "valign": "top"})
    subtotal_value_fmt = wb.add_format({"bold": True, "bg_color": "#f1f3f5", "num_format": "0.00", "valign": "top"})
    cell_fmt = wb.add_format({"valign": "top"})

    headers = [
        "ID",
        "Data Inserimento",
        "Ora Inserimento",
        "Data Lavorazione",
        "Ora Lavorazione",
        "Data Chiusura",
        "Ora Chiusura",
        "Tempo Speso (ore)",
        "Mittente",
        "Titolo/Oggetto",
        "Stato",
        "Ordine",
        "Persone",
        "Ore",
        "Assegnato",
    ]
    for col, h in enumerate(headers):
        ws.write(0, col, h, header_fmt)

    widths = [6, 17, 12, 17, 12, 17, 12, 16, 32, 50, 14, 14, 9, 8, 18]
    for i, w in enumerate(widths):
        ws.set_column(i, i, w)

    for r, t in enumerate(qs, start=1):
        row = _ticket_row(t)
        ws.write(r, 0, row["id"], cell_fmt)
        if row["data"]:
            ws.write_datetime(r, 1, row["data"], date_fmt)
        else:
            ws.write(r, 1, "", cell_fmt)
        ws.write(r, 2, row["ora"], cell_fmt)
        if row["data_lavorazione"]:
            ws.write_datetime(r, 3, row["data_lavorazione"], date_fmt)
        else:
            ws.write(r, 3, "", cell_fmt)
        ws.write(r, 4, row["ora_lavorazione"], cell_fmt)
        if row["data_chiusura"]:
            ws.write_datetime(r, 5, row["data_chiusura"], date_fmt)
        else:
            ws.write(r, 5, "", cell_fmt)
        ws.write(r, 6, row["ora_chiusura"], cell_fmt)
        excel_row = r + 1
        formula = (
            f'=IF(N{excel_row}<>"",N{excel_row}*IF(M{excel_row}>0,M{excel_row},1),'
            f'IF(AND(D{excel_row}<>"",F{excel_row}<>""),(F{excel_row}-D{excel_row})*24*IF(M{excel_row}>0,M{excel_row},1),""))'
        )
        ws.write_formula(r, 7, formula, decimal_fmt)
        ws.write(r, 8, row["mittente"], cell_fmt)
        ws.write(r, 9, row["titolo"], cell_fmt)
        ws.write(r, 10, row["stato"], cell_fmt)
        ws.write(r, 11, row["ordine"], cell_fmt)
        ws.write(r, 12, row["persone"], cell_fmt)
        ws.write(r, 13, row["ore"], cell_fmt)
        ws.write(r, 14, row["assegnato"], cell_fmt)

    ws.freeze_panes(1, 0)
    data_count = qs.count()
    if data_count > 0:
        subtotal_row = data_count + 1
        ws.write(subtotal_row, 6, "Subtotale", subtotal_label_fmt)
        ws.write_formula(subtotal_row, 7, f"=SUBTOTAL(9,H2:H{data_count + 1})", subtotal_value_fmt)

    ws.autofilter(0, 0, max(data_count, 1), len(headers) - 1)
    wb.close()
    return response


@login_required
def ticket_export_detail(request, pk):
    """Esporta un singolo ticket (dettagli + conversazione) in XLSX."""
    ticket = get_object_or_404(Ticket, pk=pk)
    row = _ticket_row(ticket)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f"attachment; filename=ticket_{ticket.pk}.xlsx"

    wb = xlsxwriter.Workbook(response, {"in_memory": True, "remove_timezone": True})

    title_fmt = wb.add_format({"bold": True, "font_size": 13, "bg_color": "#f1f3f5"})
    label_fmt = wb.add_format({"bold": True, "bg_color": "#f8f9fa", "valign": "top"})
    cell_fmt = wb.add_format({"valign": "top", "text_wrap": True})
    date_fmt = wb.add_format({"num_format": "dd/mm/yyyy hh:mm", "valign": "top"})
    header_fmt = wb.add_format({
        "bold": True, "bg_color": "#343a40", "font_color": "white", "valign": "top",
    })

    # --- Foglio dettagli ---
    ws = wb.add_worksheet("Dettagli")
    ws.set_column(0, 0, 18)
    ws.set_column(1, 1, 80)

    ws.merge_range(0, 0, 0, 1, f"Ticket #{ticket.pk} – {ticket.titolo}", title_fmt)

    pairs = [
        ("Stato", row["stato"]),
        ("Data", row["data"]),
        ("Ora", row["ora"]),
        ("Mittente", row["mittente"]),
        ("Destinatari", ticket.destinatari or ""),
        ("CC", ticket.cc or ""),
        ("Oggetto", row["oggetto"]),
        ("Titolo", row["titolo"]),
        ("Ordine", row["ordine"]),
        ("Assegnato", row["assegnato"]),
        ("Inizio Lavorazione", ticket.data_lavorazione),
        ("Chiusura", row["data_chiusura"]),
        ("Tempo Speso (ore)", row["tempo_speso_ore"] if row["tempo_speso_ore"] is not None else ""),
        ("Persone", row["persone"]),
        ("Ore", row["ore"]),
    ]
    r = 2
    for label, val in pairs:
        ws.write(r, 0, label, label_fmt)
        if isinstance(val, datetime.datetime):
            ws.write_datetime(r, 1, val, date_fmt)
        else:
            ws.write(r, 1, val if val != "" and val is not None else "", cell_fmt)
        r += 1

    r += 1
    ws.write(r, 0, "Corpo", label_fmt)
    ws.write(r, 1, ticket.corpo or "", cell_fmt)
    ws.set_row(r, 200)

    # --- Foglio conversazione ---
    replies = list(ticket.replies.select_related("user").all())
    if replies:
        ws2 = wb.add_worksheet("Conversazione")
        for col, w in enumerate([18, 22, 8, 70]):
            ws2.set_column(col, col, w)
        for col, h in enumerate(["Data", "Autore", "Tipo", "Messaggio"]):
            ws2.write(0, col, h, header_fmt)
        for i, rep in enumerate(replies, start=1):
            ws2.write_datetime(i, 0, rep.data, date_fmt)
            author = rep.user.username if rep.user else (rep.from_email or "Sistema")
            ws2.write(i, 1, author, cell_fmt)
            ws2.write(i, 2, "Email" if rep.is_email else "Utente", cell_fmt)
            ws2.write(i, 3, rep.body or "", cell_fmt)
        ws2.freeze_panes(1, 0)

    # --- Foglio commenti aggiuntivi (solo commenti utente) ---
    extra_comments = [rep for rep in replies if not rep.is_email and (rep.body or "").strip()]
    if extra_comments:
        ws3 = wb.add_worksheet("Commenti Aggiuntivi")
        for col, w in enumerate([18, 22, 70]):
            ws3.set_column(col, col, w)
        for col, h in enumerate(["Data", "Autore", "Commento"]):
            ws3.write(0, col, h, header_fmt)
        for i, rep in enumerate(extra_comments, start=1):
            ws3.write_datetime(i, 0, rep.data, date_fmt)
            author = rep.user.username if rep.user else (rep.from_email or "Sistema")
            ws3.write(i, 1, author, cell_fmt)
            ws3.write(i, 2, rep.body or "", cell_fmt)
        ws3.freeze_panes(1, 0)

    wb.close()
    return response
