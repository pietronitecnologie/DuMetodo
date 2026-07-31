from http.client import TEMPORARY_REDIRECT
from urllib import response
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery
import os
import datetime
import logging
import xlsxwriter

from Metodo import settings
from .models import *
from .mailing import sendEmail
from django.http import HttpResponse, FileResponse

from Prod import mailing



loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')
loggerOrdini = logging.getLogger('ordini')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
def vwEtichette(request):

    oo = Ordine.objects.filter(Q(stato = "SPE") | Q(stato = "SPP"))


    exportTutto = request.GET.get("etichetteTutto", False)
    appendice = request.GET.get("appendice", False)
    exportE40 = request.GET.get("e40", False)
    exportE41 = request.GET.get("e41", False)
    exportE42 = request.GET.get("e42", False)
    exportE43 = request.GET.get("e43", False)

    suffix = ""
    if exportTutto: 
        oo = oo
        if appendice:
            oo = oo.filter(appendice__contains=appendice)
            suffix += "_T_"
        suffix += "Tutto"
    if exportE40: 
        oo = oo.filter(serie__contains = '40')
        if appendice:
            oo = oo.filter(appendice__contains=appendice)
            suffix += "_T_"
        suffix += "40"
    if exportE41: 
        oo = oo.filter(serie__contains = '41')
        if appendice:
            oo = oo.filter(appendice__contains=appendice)
            suffix += "_T_"
        suffix += "41"
    if exportE42: 
        oo = oo.filter(serie__contains = '42')
        if appendice:
            oo = oo.filter(appendice__contains=appendice)
            suffix += "_T_"
        suffix += "42"
    if exportE43: 
        oo = oo.filter(serie__contains = '43')
        if appendice:
            oo = oo.filter(appendice__contains=appendice)
            suffix += "_T_"
        suffix += "43"   
    
    oo = oo.order_by("rif_ordine")

    filename = f"Etichette{suffix}.xlsx"

    if exportE40 or exportE41 or exportE42 or exportE43 or exportTutto:

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f"attachment; filename={filename}"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True})
        ws = wb.add_worksheet()

        for row, data in enumerate(oo):
            ws.write(row,0,data.rif_ordine.lstrip('0'))
            ws.write(row,1,data.data_consegna)
            ws.write(row,2,data.data_scadenza)
            ws.write(row,3,dict(LIST_STATUS)[data.stato])
            ws.write(row,4,'')
            ws.write(row,5,data.appendice)
            ws.write(row,6,'')
            ws.write(row,7,data.anno)
            ws.write(row,8,'0003659')
            ws.write(row,10,data.serie.lstrip('0'))

            barcode = str(data.anno)+str(data.serie[2:]) + str(data.rif_ordine.lstrip('0').zfill(5))

            ws.write(row,11,barcode.strip())
        
        wb.close()
        return response


    return redirect("/PRODUZIONE/consegna")


def _cerca_ordini_per_ddt(no_ddt, anno_ddt):
    """
    Recupera gli ordini corrispondenti a un DDT, incrociando numero e anno.
    Il numero DDT (no_ddt) e' un progressivo che si ripete ogni anno: filtrare
    solo per numero mischia DDT di anni diversi con lo stesso numero, quindi
    va sempre incrociato con l'anno del DDT (data_ddt).
    """
    ddt_items = DocumentiTrasporto.objects.filter(
        no_ddt=no_ddt, data_ddt__year=anno_ddt
    ).values('rif_ordine', 'anno', 'serie', 'appendice').distinct()

    ordini_query = Q()
    for item in ddt_items:
        ordini_query |= Q(
            rif_ordine=item['rif_ordine'],
            anno=item['anno'],
            serie=item['serie'],
            appendice=item['appendice']
        )

    if not ordini_query:
        return Ordine.objects.none()

    return Ordine.objects.filter(ordini_query).order_by('rif_ordine')


def _anni_disponibili_per_ddt(no_ddt):
    """Anni per cui esiste un DDT con questo numero (per segnalare eventuali omonimie)."""
    return sorted({
        d.year for d in DocumentiTrasporto.objects
            .filter(no_ddt=no_ddt, data_ddt__isnull=False)
            .dates('data_ddt', 'year')
    })


@user_passes_test(isGeko)
@login_required
def vwRistampaEtichette(request):
    """
    Vista per ristampare le etichette di un DDT specifico
    """
    ordini = []
    no_ddt = None
    anno_ddt = None
    error_message = None
    anni_disponibili = []

    anno_corrente = datetime.date.today().year

    # Se è una richiesta GET per cercare il DDT
    if request.GET.get('no_ddt'):
        no_ddt = request.GET.get('no_ddt')
        try:
            anno_ddt = int(request.GET.get('anno_ddt') or anno_corrente)
        except ValueError:
            anno_ddt = anno_corrente

        anni_disponibili = _anni_disponibili_per_ddt(no_ddt)
        ordini = _cerca_ordini_per_ddt(no_ddt, anno_ddt)

        if not ordini:
            if anni_disponibili and anno_ddt not in anni_disponibili:
                error_message = (
                    f"Nessun ordine trovato per il DDT numero {no_ddt} nell'anno {anno_ddt}. "
                    f"Il numero è presente invece per l'anno/i: {', '.join(str(a) for a in anni_disponibili)}."
                )
            else:
                error_message = f"Nessun ordine trovato per il DDT numero {no_ddt} nell'anno {anno_ddt}"

    # Se è una richiesta POST per generare le etichette
    if request.method == 'POST' and request.POST.get('generate_labels'):
        no_ddt = request.POST.get('no_ddt')
        try:
            anno_ddt = int(request.POST.get('anno_ddt') or anno_corrente)
        except ValueError:
            anno_ddt = anno_corrente
        selected_ordini_ids = request.POST.getlist('ordini')

        if selected_ordini_ids:
            # Recupera gli ordini selezionati
            ordini_selezionati = Ordine.objects.filter(id__in=selected_ordini_ids).order_by('rif_ordine')

            # Genera il file Excel
            filename = f"Etichette_DDT_{no_ddt}_{anno_ddt}.xlsx"
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = f"attachment; filename={filename}"

            wb = xlsxwriter.Workbook(response, {'in_memory': True})
            ws = wb.add_worksheet()

            for row, data in enumerate(ordini_selezionati):
                ws.write(row, 0, data.rif_ordine.lstrip('0'))
                ws.write(row, 1, data.data_consegna)
                ws.write(row, 2, data.data_scadenza)
                ws.write(row, 3, dict(LIST_STATUS)[data.stato])
                ws.write(row, 4, '')
                ws.write(row, 5, data.appendice)
                ws.write(row, 6, '')
                ws.write(row, 7, data.anno)
                ws.write(row, 8, '0003659')
                ws.write(row, 10, data.serie.lstrip('0'))

                barcode = str(data.anno) + str(data.serie[2:]) + str(data.rif_ordine.lstrip('0').zfill(5))
                ws.write(row, 11, barcode.strip())

            wb.close()
            return response
        else:
            error_message = "Seleziona almeno un ordine per generare le etichette"
            # Recupera di nuovo gli ordini per mostrare il form
            anni_disponibili = _anni_disponibili_per_ddt(no_ddt)
            ordini = _cerca_ordini_per_ddt(no_ddt, anno_ddt)

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Ristampa Etichette DDT',
        'ordini': ordini,
        'no_ddt': no_ddt,
        'anno_ddt': anno_ddt,
        'anno_corrente': anno_corrente,
        'anni_disponibili': anni_disponibili,
        'error_message': error_message,
    }

    return render(request, template_name='Ordini/tplRistampaEtichette.html', context=context)
