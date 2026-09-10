from http.client import TEMPORARY_REDIRECT
from pickletools import TAKEN_FROM_ARGUMENT4
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models import Sum, Q, Count, OuterRef, Subquery, Case, When, Value, CharField, F, IntegerField, Max, Min
import zipfile
import io
import os
import datetime
from email import message_from_bytes
import imapclient
import logging
import mysql.connector
from .models import *
from .mailing import sendEmail
from django.http import HttpResponse
import xlsxwriter
import xml.etree.ElementTree as ET
from django.contrib import messages


loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')
loggerOrdini = logging.getLogger('ordini')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwListaOrdini(request):
    #filters data
    stati = LIST_STATUS
    urgenze = LIST_URGENZA
    reparti = Location.objects.all()
    dtsFrom = None
    dtsTo = None
    if request.GET.get('serie',False):
        serie = request.GET.get('serie', False)
        statoNot = request.GET.get('statenot',None)
        ordini = Ordine.objects.select_related('location').filter(serie__contains = serie)

        if statoNot:
            ordini = ordini.filter(~Q(stato = statoNot)).filter(~Q(stato = "ANN"))

        ordini = ordini.only(
            'id', 'rif_ordine', 'serie', 'appendice', 'anno', 'stato', 
            'data_scadenza', 'data_consegna', 'data_inserimento', 'location__area'
        )
        
        # Paginazione: 500 ordini per pagina
        paginator = Paginator(ordini, 500)
        page_number = request.GET.get('page', 1)
        try:
            ordini_page = paginator.page(page_number)
        except PageNotAnInteger:
            ordini_page = paginator.page(1)
        except EmptyPage:
            ordini_page = paginator.page(paginator.num_pages)
        
        ordini = list(ordini_page)  # Esegui la query ora
        
        if ordini:  # Solo se ci sono ordini
            # OTTIMIZZAZIONE: Calcola totali solo per gli ordini recuperati
            ordini_filter = Q()
            for o in ordini:
                ordini_filter |= Q(
                    rif_ordine=o.rif_ordine,
                    serie=o.serie,
                    appendice=o.appendice,
                    anno=o.anno
                )
            
            linee_totali = Linea.objects.filter(
                ordini_filter,
                ~Q(annullata=True), ~Q(duplicata=True)
            ).values('rif_ordine', 'serie', 'appendice', 'anno').annotate(
                totale=Sum('qta')
            )
            
            # Crea dizionario per lookup veloce
            totali_map = {
                (l['rif_ordine'], l['serie'], l['appendice'], l['anno']): l['totale']
                for l in linee_totali
            }
            
            # Recupera storico scadenze in una query
            from .models import StoricoScadenza
            storico_ordini = StoricoScadenza.objects.filter(
                ordine__in=[o.id for o in ordini]
            ).values('ordine_id').annotate(
                data_originale=Min('data_scadenza_precedente')
            )
            
            storico_map = {s['ordine_id']: s['data_originale'] for s in storico_ordini}
            
            # Aggiungi attributi agli ordini
            for ordine in ordini:
                key = (ordine.rif_ordine, ordine.serie, ordine.appendice, ordine.anno)
                ordine.totale = totali_map.get(key, 0)
                ordine.data_scadenza_originale = storico_map.get(ordine.id)
        
        # Conserva l'oggetto paginator per il template
        ordini = ordini_page

    elif request.POST:
        #filter the search
        stato = request.POST.get('state',None)
        urgenza = request.POST.get('priority',None)
        reparto = request.POST.get('location',None)
        rif = request.POST.get('order', None)
        articolo = request.POST.get('article', None)
        dtsFrom = request.POST.get('dtSFrom', None)
        dtsTo = request.POST.get('dtSTo', None)
        dtcFrom = request.POST.get('dtCFrom', None)
        dtcTo = request.POST.get('dtCTo', None)
        serie = request.POST.get('serie', None)
        appendice = request.POST.get('appendice', None)
        cliente = request.POST.get('cliente', None)
        multistati = request.POST.get('stati', None)
        ordini_malformati = request.POST.get('ordini_malformati', None)
        
        # Salva i parametri di ricerca in session per la paginazione
        request.session['search_params'] = {
            'state': stato,
            'priority': urgenza,
            'location': reparto,
            'order': rif,
            'article': articolo,
            'dtSFrom': dtsFrom,
            'dtSTo': dtsTo,
            'dtCFrom': dtcFrom,
            'dtCTo': dtcTo,
            'serie': serie,
            'appendice': appendice,
            'cliente': cliente,
            'stati': multistati,
            'ordini_malformati': ordini_malformati,
        }

        ordini = Ordine.objects

        if multistati == 'lavorazione':
            ordini = ordini.filter( Q(stato="INS") | Q(stato="SPP") | Q(stato="LAV"))

        if stato and not multistati:
            ordini = ordini.filter(stato = stato)
        else:
            ordini = ordini.filter(~Q(stato="ANN"))
        
        if urgenza: 
            ordini = ordini.filter(urgenza = urgenza)

        if reparto: 
            ordini = ordini.filter(location__area = reparto)

        if rif: 
            zif = rif.lstrip('0')
            ordini = ordini.filter(rif_ordine__iregex = rf'[^1-9]{zif}')

        if articolo:
            # Cerca l'articolo in TUTTI gli ordini, non solo in un range di date specifico
            linee_matches = Linea.objects.filter(articolo__icontains=articolo, rif_ordine__in = ordini.values_list('rif_ordine', flat=True)).filter(~Q(annullata=True), ~Q(duplicata=True))
            keys = linee_matches.values_list('rif_ordine', 'anno', 'serie', 'appendice')
            q_filter = Q()
            for rif_ordine, anno, serie, appendice in keys:
                q_filter |= Q(rif_ordine=rif_ordine, anno=anno, serie=serie, appendice=appendice)
            ordini = ordini.filter(q_filter)
    
        if dtsFrom and dtsTo:
            ordini = ordini.filter(data_scadenza__range = [dtsFrom, dtsTo])

        if dtcFrom and dtcTo:
            ordini = ordini.filter(data_consegna__range = [dtcFrom, dtcTo])
        
        if serie:
            ordini = ordini.filter(serie__contains = serie)

        if appendice:
            ordini = ordini.filter(appendice__icontains = appendice)

        if ordini_malformati:
            ordini = ordini.filter(
                Q(serie__isnull=True) |
                Q(serie='') |
                Q(appendice__isnull=True) |
                Q(appendice='')
            )

        if cliente:
            ordList = Linea.objects.filter(cliente__icontains = cliente).values_list('rif_ordine', flat=True)
            ordini = ordini.filter(rif_ordine__in = ordList)

        ordini = ordini.only(
            'id', 'rif_ordine', 'serie', 'appendice', 'anno', 'stato', 
            'data_scadenza', 'data_consegna', 'data_inserimento'
        ).order_by("data_scadenza", "rif_ordine")
        
        # Paginazione: 500 ordini per pagina
        paginator = Paginator(ordini, 500)
        page_number = request.POST.get('page', 1) or request.GET.get('page', 1)
        try:
            ordini_page = paginator.page(page_number)
        except PageNotAnInteger:
            ordini_page = paginator.page(1)
        except EmptyPage:
            ordini_page = paginator.page(paginator.num_pages)
        
        # OTTIMIZZAZIONE: Pre-carica totali linee in memoria
        ordini = list(ordini_page)  # Esegui la query
        
        if ordini:  # Solo se ci sono ordini
            # Crea filtro Q per gli ordini della pagina corrente
            ordini_filter = Q()
            for o in ordini:
                ordini_filter |= Q(
                    rif_ordine=o.rif_ordine,
                    serie=o.serie,
                    appendice=o.appendice,
                    anno=o.anno
                )
            
            # Calcola somma quantità per ordine
            linee_totali = Linea.objects.filter(
                ordini_filter,
                ~Q(annullata=True), ~Q(duplicata=True)
            ).values('rif_ordine', 'serie', 'appendice', 'anno').annotate(
                totale=Sum('qta')
            )
            
            # Crea dizionario per lookup veloce
            totali_map = {
                (l['rif_ordine'], l['serie'], l['appendice'], l['anno']): l['totale']
                for l in linee_totali
            }
        
        # Recupera storico scadenze in una query
        from .models import StoricoScadenza
        storico_ordini = StoricoScadenza.objects.filter(
            ordine__in=[o.id for o in ordini]
        ).values('ordine_id').annotate(
            data_originale=Min('data_scadenza_precedente')
        )
        
        storico_map = {s['ordine_id']: s['data_originale'] for s in storico_ordini}
        
        # Aggiungi attributi agli ordini
        for ordine in ordini:
            key = (ordine.rif_ordine, ordine.serie, ordine.appendice, ordine.anno)
            ordine.totale = totali_map.get(key, 0)
            ordine.data_scadenza_originale = storico_map.get(ordine.id)
        
        # Conserva l'oggetto paginator per il template
        ordini = ordini_page

    elif request.GET.get('page') and request.session.get('search_params'):
        # Paginazione da una ricerca precedente - recupera parametri dalla session
        params = request.session['search_params']
        stato = params.get('state')
        urgenza = params.get('priority')
        reparto = params.get('location')
        rif = params.get('order')
        articolo = params.get('article')
        dtsFrom = params.get('dtSFrom')
        dtsTo = params.get('dtSTo')
        dtcFrom = params.get('dtCFrom')
        dtcTo = params.get('dtCTo')
        serie = params.get('serie')
        appendice = params.get('appendice')
        cliente = params.get('cliente')
        multistati = params.get('stati')
        ordini_malformati = params.get('ordini_malformati')
        
        ordini = Ordine.objects

        if multistati == 'lavorazione':
            ordini = ordini.filter( Q(stato="INS") | Q(stato="SPP") | Q(stato="LAV"))

        if stato and not multistati:
            ordini = ordini.filter(stato = stato)
        else:
            ordini = ordini.filter(~Q(stato="ANN"))
        
        if urgenza: 
            ordini = ordini.filter(urgenza = urgenza)

        if reparto: 
            ordini = ordini.filter(location__area = reparto)

        if rif: 
            zif = rif.lstrip('0')
            ordini = ordini.filter(rif_ordine__iregex = rf'[^1-9]{zif}')

        if articolo:
            # Cerca l'articolo in TUTTI gli ordini, non solo in un range di date specifico
            linee_matches = Linea.objects.filter(articolo__icontains=articolo, rif_ordine__in = ordini.values_list('rif_ordine', flat=True)).filter(~Q(annullata=True), ~Q(duplicata=True))
            keys = linee_matches.values_list('rif_ordine', 'anno', 'serie', 'appendice')
            q_filter = Q()
            for rif_ordine, anno, serie, appendice in keys:
                q_filter |= Q(rif_ordine=rif_ordine, anno=anno, serie=serie, appendice=appendice)
            ordini = ordini.filter(q_filter)
    
        if dtsFrom and dtsTo:
            ordini = ordini.filter(data_scadenza__range = [dtsFrom, dtsTo])

        if dtcFrom and dtcTo:
            ordini = ordini.filter(data_consegna__range = [dtcFrom, dtcTo])
        
        if serie:
            ordini = ordini.filter(serie__contains = serie)

        if appendice:
            ordini = ordini.filter(appendice__icontains = appendice)

        if ordini_malformati:
            ordini = ordini.filter(
                Q(serie__isnull=True) |
                Q(serie='') |
                Q(appendice__isnull=True) |
                Q(appendice='')
            )

        if cliente:
            ordList = Linea.objects.filter(cliente__icontains = cliente).values_list('rif_ordine', flat=True)
            ordini = ordini.filter(rif_ordine__in = ordList)

        ordini = ordini.only(
            'id', 'rif_ordine', 'serie', 'appendice', 'anno', 'stato', 
            'data_scadenza', 'data_consegna', 'data_inserimento'
        ).order_by("data_scadenza", "rif_ordine")
        
        # Paginazione: 500 ordini per pagina
        paginator = Paginator(ordini, 500)
        page_number = request.GET.get('page', 1)
        try:
            ordini_page = paginator.page(page_number)
        except PageNotAnInteger:
            ordini_page = paginator.page(1)
        except EmptyPage:
            ordini_page = paginator.page(paginator.num_pages)
        
        # OTTIMIZZAZIONE: Pre-carica totali linee in memoria
        ordini = list(ordini_page)  # Esegui la query
        
        if ordini:  # Solo se ci sono ordini
            # Crea filtro Q per gli ordini della pagina corrente
            ordini_filter = Q()
            for o in ordini:
                ordini_filter |= Q(
                    rif_ordine=o.rif_ordine,
                    serie=o.serie,
                    appendice=o.appendice,
                    anno=o.anno
                )
            
            # Calcola somma quantità per ordine
            linee_totali = Linea.objects.filter(
                ordini_filter,
                ~Q(annullata=True), ~Q(duplicata=True)
            ).values('rif_ordine', 'serie', 'appendice', 'anno').annotate(
                totale=Sum('qta')
            )
            
            # Crea dizionario per lookup veloce
            totali_map = {
                (l['rif_ordine'], l['serie'], l['appendice'], l['anno']): l['totale']
                for l in linee_totali
            }
        
        # Recupera storico scadenze in una query
        from .models import StoricoScadenza
        storico_ordini = StoricoScadenza.objects.filter(
            ordine__in=[o.id for o in ordini]
        ).values('ordine_id').annotate(
            data_originale=Min('data_scadenza_precedente')
        )
        
        storico_map = {s['ordine_id']: s['data_originale'] for s in storico_ordini}
        
        # Aggiungi attributi agli ordini
        for ordine in ordini:
            key = (ordine.rif_ordine, ordine.serie, ordine.appendice, ordine.anno)
            ordine.totale = totali_map.get(key, 0)
            ordine.data_scadenza_originale = storico_map.get(ordine.id)
        
        # Conserva l'oggetto paginator per il template
        ordini = ordini_page

    else:
        ordini = []
        paginator = None


     
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Ordini',
        'stati': stati,
        'ordini': ordini,
        'reparti': reparti,
        'urgenze': urgenze,
        'dtsFrom':dtsFrom,
        'dtsTo':dtsTo,
        'paginator': paginator if 'paginator' in locals() else None,
        'search_params': request.session.get('search_params', {}),
        'hide_ticket_bar': True,
    }

    return render(request, template_name='Ordini/tplLista.html', context=context)

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwEsportaOrdini(request):
    """
    Esporta gli ordini filtrati in formato Excel
    """
    # Applico gli stessi filtri della vwListaOrdini
    if request.POST:
        #filter the search
        stato = request.POST.get('state',None)
        urgenza = request.POST.get('priority',None)
        reparto = request.POST.get('location',None)
        rif = request.POST.get('order', None)
        articolo = request.POST.get('article', None)
        dtsFrom = request.POST.get('dtSFrom', None)
        dtsTo = request.POST.get('dtSTo', None)
        dtcFrom = request.POST.get('dtCFrom', None)
        dtcTo = request.POST.get('dtCTo', None)
        serie = request.POST.get('serie', None)
        appendice = request.POST.get('appendice', None)
        cliente = request.POST.get('cliente', None)
        multistati = request.POST.get('stati', None)
        ordini_malformati = request.POST.get('ordini_malformati', None)

        ordini = Ordine.objects

        if multistati == 'lavorazione':
            ordini = ordini.filter( Q(stato="INS") | Q(stato="SPP"))

        if stato and not multistati:
            ordini = ordini.filter(stato = stato)
        else:
            ordini = ordini.filter(~Q(stato="ANN"))
        
        if urgenza: 
            ordini = ordini.filter(urgenza = urgenza)

        if reparto: 
            ordini = ordini.filter(location__area = reparto)

        if rif: 
            zif = rif.lstrip('0')
            ordini = ordini.filter(rif_ordine__iregex = rf'[^1-9]{zif}')

        if articolo:
            # Cerca l'articolo in TUTTI gli ordini, non solo in un range di date specifico
            linee_matches = Linea.objects.filter(articolo__icontains=articolo, rif_ordine__in = ordini.values_list('rif_ordine', flat=True)).filter(~Q(annullata=True), ~Q(duplicata=True))
            keys = linee_matches.values_list('rif_ordine', 'anno', 'serie', 'appendice')
            q_filter = Q()
            for rif_ordine, anno, serie, appendice in keys:
                q_filter |= Q(rif_ordine=rif_ordine, anno=anno, serie=serie, appendice=appendice)
            ordini = ordini.filter(q_filter)
    
        if dtsFrom and dtsTo:
            ordini = ordini.filter(data_scadenza__range = [dtsFrom, dtsTo])

        if dtcFrom and dtcTo:
            ordini = ordini.filter(data_consegna__range = [dtcFrom, dtcTo])
        
        if serie:
            ordini = ordini.filter(serie__contains = serie)

        if appendice:
            ordini = ordini.filter(appendice__icontains = appendice)

        if ordini_malformati:
            ordini = ordini.filter(
                Q(serie__isnull=True) |
                Q(serie='') |
                Q(appendice__isnull=True) |
                Q(appendice='')
            )

        if cliente:
            ordList = Linea.objects.filter(cliente__icontains = cliente).values_list('rif_ordine', flat=True)
            ordini = ordini.filter(rif_ordine__in = ordList)

        # Query ottimizzata ordinata
        ordini_query = ordini.select_related('location').only(
            'id', 'rif_ordine', 'serie', 'appendice', 'anno', 'stato', 'urgenza',
            'data_scadenza', 'data_consegna', 'data_inserimento',
            'location__area'
        ).order_by("data_scadenza", "rif_ordine")
        
        # Conta totale per gestire batch
        total_ordini = ordini_query.count()
        
        # Processo a batch per evitare timeout con grandi dataset
        BATCH_SIZE = 1000
        ordini = []
        
        for offset in range(0, total_ordini, BATCH_SIZE):
            batch = list(ordini_query[offset:offset + BATCH_SIZE])
            
            if batch:
                # Crea filtro Q per questo batch
                ordini_filter = Q()
                for o in batch:
                    ordini_filter |= Q(
                        rif_ordine=o.rif_ordine,
                        serie=o.serie,
                        appendice=o.appendice,
                        anno=o.anno
                    )
                
                # Calcola somma quantità per ordine
                linee_totali = Linea.objects.filter(
                    ordini_filter,
                    ~Q(annullata=True), ~Q(duplicata=True)
                ).values('rif_ordine', 'serie', 'appendice', 'anno').annotate(
                    totale=Sum('qta')
                )
                
                # Crea dizionario per lookup veloce
                totali_map = {
                    (l['rif_ordine'], l['serie'], l['appendice'], l['anno']): l['totale']
                    for l in linee_totali
                }
                
                # Pre-carica note per questo batch
                ordini_ids = [o.id for o in batch]
                note_relations = Ordine.note.through.objects.filter(ordine_id__in=ordini_ids).select_related('note')
                note_map = {}
                for rel in note_relations:
                    if rel.ordine_id not in note_map:
                        note_map[rel.ordine_id] = []
                    note_map[rel.ordine_id].append(rel.note.testo)
                
                # Aggiungi attributi agli ordini
                for ordine in batch:
                    key = (ordine.rif_ordine, ordine.serie, ordine.appendice, ordine.anno)
                    ordine.totale = totali_map.get(key, 0)
                    ordine.note_text = ', '.join(note_map.get(ordine.id, []))
                
                ordini.extend(batch)
        
        total_ordini = len(ordini)

    else:
        # Esporta ordini recenti (ultimi 12 mesi per evitare timeout)
        data_limite = datetime.date.today() - datetime.timedelta(days=365)
        ordini_query = Ordine.objects.select_related('location').only(
            'id', 'rif_ordine', 'serie', 'appendice', 'anno', 'stato', 'urgenza',
            'data_scadenza', 'data_consegna', 'data_inserimento',
            'location__area'
        ).filter(
            ~Q(stato="ANN"),
            data_scadenza__gte=data_limite
        ).order_by("data_scadenza", "rif_ordine")
        
        # Conta totale per gestire batch
        total_ordini = ordini_query.count()
        
        # Processo a batch per evitare timeout con grandi dataset
        BATCH_SIZE = 1000
        ordini = []
        
        for offset in range(0, total_ordini, BATCH_SIZE):
            batch = list(ordini_query[offset:offset + BATCH_SIZE])
            
            if batch:
                # Crea filtro Q per questo batch
                ordini_filter = Q()
                for o in batch:
                    ordini_filter |= Q(
                        rif_ordine=o.rif_ordine,
                        serie=o.serie,
                        appendice=o.appendice,
                        anno=o.anno
                    )
                
                # Calcola somma quantità per ordine
                linee_totali = Linea.objects.filter(
                    ordini_filter,
                    ~Q(annullata=True), ~Q(duplicata=True)
                ).values('rif_ordine', 'serie', 'appendice', 'anno').annotate(
                    totale=Sum('qta')
                )
                
                # Crea dizionario per lookup veloce
                totali_map = {
                    (l['rif_ordine'], l['serie'], l['appendice'], l['anno']): l['totale']
                    for l in linee_totali
                }
                
                # Pre-carica note per questo batch
                ordini_ids = [o.id for o in batch]
                note_relations = Ordine.note.through.objects.filter(ordine_id__in=ordini_ids).select_related('note')
                note_map = {}
                for rel in note_relations:
                    if rel.ordine_id not in note_map:
                        note_map[rel.ordine_id] = []
                    note_map[rel.ordine_id].append(rel.note.testo)
                
                # Aggiungi attributi agli ordini
                for ordine in batch:
                    key = (ordine.rif_ordine, ordine.serie, ordine.appendice, ordine.anno)
                    ordine.totale = totali_map.get(key, 0)
                    ordine.note_text = ', '.join(note_map.get(ordine.id, []))
                
                ordini.extend(batch)
        
        total_ordini = len(ordini)

    # Creazione del file Excel (o più file se necessario)
    
    if total_ordini > 3000:
        # Crea più file Excel e li mette in un ZIP
        
        # Crea un buffer per il file ZIP
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Dividi gli ordini in chunk di 3000
            chunk_size = 3000
            num_chunks = (total_ordini + chunk_size - 1) // chunk_size  # Ceiling division
            
            for chunk_num in range(num_chunks):
                start_idx = chunk_num * chunk_size
                end_idx = min(start_idx + chunk_size, total_ordini)
                ordini_chunk = ordini[start_idx:end_idx]
                
                # Crea un file Excel in memoria per questo chunk
                excel_buffer = io.BytesIO()
                workbook = xlsxwriter.Workbook(excel_buffer, {'in_memory': True, 'remove_timezone': True})
                worksheet = workbook.add_worksheet('Ordini')
                
                # Formattazione
                header_format = workbook.add_format({
                    'bold': True,
                    'bg_color': '#4472C4',
                    'font_color': 'white',
                    'border': 1
                })
                
                cell_format = workbook.add_format({'border': 1})
                date_format = workbook.add_format({'border': 1, 'num_format': 'dd/mm/yyyy'})
                
                # Intestazioni
                headers = ['Ordine', 'Stato', 'Data Scadenza', 'Data Consegna', 'Data Inserimento', 'Urgenza', 'Reparto', 'Note', 'N. Articoli']
                
                for col, header in enumerate(headers):
                    worksheet.write(0, col, header, header_format)
                
                # Dati
                row = 1
                for ordine in ordini_chunk:
                    # Formatto il numero ordine
                    ordine_completo = ""
                    if ordine.serie != '0':
                        ordine_completo = f"{ordine.serie[3:5]}."
                    ordine_completo += ordine.rif_ordine
                    if ordine.appendice != '0':
                        ordine_completo += f"-{ordine.appendice}"
                    ordine_completo += f"-{ordine.anno}"
                    
                    worksheet.write(row, 0, ordine_completo, cell_format)
                    worksheet.write(row, 1, ordine.get_stato_display(), cell_format)
                    
                    if ordine.data_scadenza:
                        worksheet.write_datetime(row, 2, ordine.data_scadenza, date_format)
                    else:
                        worksheet.write(row, 2, '', cell_format)
                        
                    if ordine.data_consegna:
                        worksheet.write_datetime(row, 3, ordine.data_consegna, date_format)
                    else:
                        worksheet.write(row, 3, '', cell_format)
                        
                    if ordine.data_inserimento:
                        worksheet.write_datetime(row, 4, ordine.data_inserimento, date_format)
                    else:
                        worksheet.write(row, 4, '', cell_format)
                    
                    worksheet.write(row, 5, ordine.get_urgenza_display() if ordine.urgenza else '', cell_format)
                    worksheet.write(row, 6, ordine.location.area if ordine.location else '', cell_format)
                    
                    # Note (pre-caricate)
                    worksheet.write(row, 7, ordine.note_text, cell_format)
                    
                    # Numero articoli
                    worksheet.write(row, 8, ordine.totale if ordine.totale else 0, cell_format)
                    
                    row += 1
                
                # Imposto la larghezza delle colonne
                worksheet.set_column('A:A', 20)  # Ordine
                worksheet.set_column('B:B', 15)  # Stato
                worksheet.set_column('C:E', 15)  # Date
                worksheet.set_column('F:F', 12)  # Urgenza
                worksheet.set_column('G:G', 15)  # Reparto
                worksheet.set_column('H:H', 40)  # Note
                worksheet.set_column('I:I', 12)  # N. Articoli
                
                workbook.close()
                
                # Aggiungi il file Excel al ZIP
                excel_buffer.seek(0)
                filename = f"ordini_parte_{chunk_num + 1}_di_{num_chunks}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
                zip_file.writestr(filename, excel_buffer.read())
        
        # Prepara la risposta con il file ZIP
        zip_buffer.seek(0)
        response = HttpResponse(zip_buffer.read(), content_type='application/zip')
        response['Content-Disposition'] = f'attachment; filename=ordini_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
        
        loggerOrdini.info(f"Esportazione {total_ordini} ordini in {num_chunks} file effettuata da {request.user.username}")
        
        return response
    
    else:
        # Crea un singolo file Excel (3000 o meno ordini)
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename=ordini_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        
        workbook = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        worksheet = workbook.add_worksheet('Ordini')
        
        # Formattazione
        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#4472C4',
            'font_color': 'white',
            'border': 1
        })
        
        cell_format = workbook.add_format({'border': 1})
        date_format = workbook.add_format({'border': 1, 'num_format': 'dd/mm/yyyy'})
        
        # Intestazioni
        headers = ['Ordine', 'Stato', 'Data Scadenza', 'Data Consegna', 'Data Inserimento', 'Urgenza', 'Reparto', 'Note', 'N. Articoli']
        
        for col, header in enumerate(headers):
            worksheet.write(0, col, header, header_format)
        
        # Dati
        row = 1
        for ordine in ordini:
            # Formatto il numero ordine
            ordine_completo = ""
            if ordine.serie != '0':
                ordine_completo = f"{ordine.serie[3:5]}."
            ordine_completo += ordine.rif_ordine
            if ordine.appendice != '0':
                ordine_completo += f"-{ordine.appendice}"
            ordine_completo += f"-{ordine.anno}"
            
            worksheet.write(row, 0, ordine_completo, cell_format)
            worksheet.write(row, 1, ordine.get_stato_display(), cell_format)
            
            if ordine.data_scadenza:
                worksheet.write_datetime(row, 2, ordine.data_scadenza, date_format)
            else:
                worksheet.write(row, 2, '', cell_format)
                
            if ordine.data_consegna:
                worksheet.write_datetime(row, 3, ordine.data_consegna, date_format)
            else:
                worksheet.write(row, 3, '', cell_format)
                
            if ordine.data_inserimento:
                worksheet.write_datetime(row, 4, ordine.data_inserimento, date_format)
            else:
                worksheet.write(row, 4, '', cell_format)
            
            worksheet.write(row, 5, ordine.get_urgenza_display() if ordine.urgenza else '', cell_format)
            worksheet.write(row, 6, ordine.location.area if ordine.location else '', cell_format)
            
            # Note (pre-caricate)
            worksheet.write(row, 7, ordine.note_text, cell_format)
            
            # Numero articoli
            worksheet.write(row, 8, ordine.totale if ordine.totale else 0, cell_format)
            
            row += 1
        
        # Imposto la larghezza delle colonne
        worksheet.set_column('A:A', 20)  # Ordine
        worksheet.set_column('B:B', 15)  # Stato
        worksheet.set_column('C:E', 15)  # Date
        worksheet.set_column('F:F', 12)  # Urgenza
        worksheet.set_column('G:G', 15)  # Reparto
        worksheet.set_column('H:H', 40)  # Note
        worksheet.set_column('I:I', 12)  # N. Articoli
        
        workbook.close()
        
        loggerOrdini.info(f"Esportazione {total_ordini} ordini effettuata da {request.user.username}")
        
        return response

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwListaArticoli(request):

    dtsFrom = request.GET.get('dtSFrom', '').strip()
    dtsTo = request.GET.get('dtSTo', '').strip()
    dtcFrom = request.GET.get('dtCFrom', '').strip()
    dtcTo = request.GET.get('dtCTo', '').strip()
    stato = request.GET.get('stato', False)
    articolo = request.GET.get('articolo', '').strip()
    area = request.GET.get('area', '')
    
    # Recupera le aree uniche dall'Anagrafica
    from Plan.models import Location
    aree = Location.objects.filter(
        allocazionepersonale__isnull=False
    ).distinct().order_by('area')
    
    # Verifica se è stata effettuata una ricerca
    search_executed = request.GET.get('search', False)
    
    linee = None
    page_obj = None
    per_page = 100  # Numero di articoli per pagina
    

    if search_executed:
        # Ottimizzazione: join diretto con Ordine tramite ForeignKey (se esiste) o filtri correlati
        variante = request.GET.get('variante', '').strip()
        linee = Linea.objects.all()
        if dtsFrom and dtsTo:
            linee = linee.filter(data_scadenza__range=[dtsFrom, dtsTo])
        # Applica filtri sugli ordini correlati
        from Prod.models import Ordine
        ordini_qs = Ordine.objects.all()
        if dtsFrom and dtsTo:
            ordini_qs = ordini_qs.filter(data_scadenza__range=[dtsFrom, dtsTo])
        if dtcFrom and dtcTo:
            ordini_qs = ordini_qs.filter(data_consegna__range=[dtcFrom, dtcTo])
        if stato == "notCon":
            ordini_qs = ordini_qs.filter(stato__in=["INS", "LAV", "SPP"])
        elif stato == 'con':
            ordini_qs = ordini_qs.filter(stato__in=["CON", "SPP"])
        ordini_qs = ordini_qs.exclude(stato="ANN")
        ordini_keys = list(ordini_qs.values_list("rif_ordine", "anno", "appendice", "serie"))
        # Costruisci Q OR per tutte le chiavi
        q_filter = Q()
        for rif_ordine, anno, appendice, serie in ordini_keys:
            q_filter |= Q(rif_ordine=rif_ordine, anno=anno, appendice=appendice, serie=serie)
        if ordini_keys:
            linee = linee.filter(q_filter)
        if stato == "notCon":
            linee = linee.exclude(annullata=True).exclude(duplicata=True).exclude(emessa_bolla=True)
        elif stato == 'con':
            linee = linee.filter(emessa_bolla=True).exclude(annullata=True).exclude(duplicata=True)
        else:
            linee = linee.exclude(annullata=True).exclude(duplicata=True)
        if articolo:
            linee = linee.filter(articolo__icontains=articolo)
        if variante:
            linee = linee.filter(variante__icontains=variante)

        # OTTIMIZZAZIONE: Pre-carica dati anagrafica in memoria
        # Crea dizionario articolo -> (area, um)
        articoli_anagrafica = Anagrafica.objects.select_related('location').values('articolo', 'location__area', 'um')
        articolo_map = {}
        for anag in articoli_anagrafica:
            if anag['articolo'] not in articolo_map:
                articolo_map[anag['articolo']] = {
                    'area': anag['location__area'],
                    'um': anag['um']
                }

        # Recupera tutte le linee senza limiti per l'export, ma paginazione per la vista
        linee_qs = linee.values(
            "id", "rif_ordine", "serie", "anno", "appendice", "articolo", "variante", "data_scadenza", "qta", "scorporato"
        )

        # Processa in memoria e aggrega
        linee_dict = {}
        for linea in linee_qs:
            articolo_key = linea['articolo']
            anag_data = articolo_map.get(articolo_key, {'area': None, 'um': None})
            # Applica filtro area se specificato
            if area and (not anag_data['area'] or area.lower() not in anag_data['area'].lower()):
                continue
            # Crea chiave per aggregazione
            key = (
                linea['rif_ordine'], linea['serie'], linea['appendice'], linea['anno'],
                linea['articolo'], linea['variante'], linea['data_scadenza']
            )
            if key not in linee_dict:
                linee_dict[key] = {
                    'id': linea['id'],
                    'rif_ordine': linea['rif_ordine'],
                    'serie': linea['serie'],
                    'anno': linea['anno'],
                    'appendice': linea['appendice'],
                    'articolo': linea['articolo'],
                    'variante': linea['variante'],
                    'data_scadenza': linea['data_scadenza'],
                    'area': anag_data['area'],
                    'um': anag_data['um'],
                    'totale': 0,
                    'metraggio': 0,
                    'righe_scorporate': 0,
                    'righe_totali': 0,
                }
            # Calcola totale e metraggio
            um = anag_data['um']
            qta = linea['qta'] or 0
            if um == 'M':
                linee_dict[key]['totale'] += 1
                linee_dict[key]['metraggio'] += qta
            else:
                linee_dict[key]['totale'] += qta
            linee_dict[key]['righe_totali'] += 1
            if linea['scorporato']:
                linee_dict[key]['righe_scorporate'] += 1
        # Converti dizionario in lista, determinando lo stato di scorporazione aggregato
        linee_list = list(linee_dict.values())
        for riga in linee_list:
            if riga['righe_scorporate'] == 0:
                riga['scorporato_stato'] = 'no'
            elif riga['righe_scorporate'] == riga['righe_totali']:
                riga['scorporato_stato'] = 'si'
            else:
                riga['scorporato_stato'] = 'parziale'

        # Se export, restituisci tutti i risultati
        if request.GET.get("export"):
            linee = linee_list
        else:
            # Applica paginazione solo per la visualizzazione
            paginator = Paginator(linee_list, per_page)
            page_number = request.GET.get('page', 1)
            try:
                page_obj = paginator.page(page_number)
            except PageNotAnInteger:
                page_obj = paginator.page(1)
            except EmptyPage:
                page_obj = paginator.page(paginator.num_pages)
            linee = page_obj.object_list


    if request.GET.get("export"):
        # Export: linee contiene già tutti i risultati
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ListArticoli.xlsx"
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()
        row = 1
        ws.write(0,0,"Serie")
        ws.write(0,1,"Ordine")
        ws.write(0,2,"Appendice")
        ws.write(0,3,"Anno")
        ws.write(0,4,"Articolo")
        ws.write(0,5,"Variante")
        ws.write(0,6,"Data Scadenza")
        ws.write(0,7,"Quantita")
        ws.write(0,8,"Metri")
        ws.write(0,9,"Area")
        ws.write(0,10,"Scorporata")
        scorporato_label = {'si': 'Sì', 'no': 'No', 'parziale': 'Parziale'}
        for instance in linee:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,instance['serie'])
            ws.write(row,1,instance['rif_ordine'])
            ws.write(row,2,instance['appendice'])
            ws.write(row,3,instance['anno'])
            ws.write(row,4,instance['articolo'])
            ws.write(row,5,instance['variante'])
            ws.write(row,6,instance['data_scadenza'], format2)
            ws.write(row,7,instance['totale'])
            ws.write(row,8,instance['metraggio'])
            ws.write(row,9,instance['area'])
            ws.write(row,10,scorporato_label.get(instance.get('scorporato_stato'), 'No'))
            row = row + 1
        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Lista Articoli',
        'linee': linee,
        'dtF': dtsFrom,
        'dtT': dtsTo,
        'dtCF': dtcFrom,
        'dtCT': dtcTo,
        'articolo': articolo,
        'area': area,
        'aree': aree,
        'search_executed': search_executed,
        'page_obj': page_obj,
    }
    return render(request, template_name='Ordini/tplListaArticoli.html', context=context)

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwOrdine(request):
    
    nota = request.POST.get("nota", None)
    if nota:
        n = Note(user=request.user, testo=nota)
        n.save()

        rif = request.POST.get("ordine", None)
        serie = request.POST.get("serie", None)
        appendice = request.POST.get("appendice", None)
        anno = request.POST.get("anno", None)

        ordine = Ordine.objects.get(rif_ordine= rif, serie = serie, appendice = appendice, anno =anno)
        ordine.note.add(n)
        #send mail to Customer
        if request.user.groups.filter(name='Geko').exists():
            replyMail = Configuration.objects.get(chiave="EMAIL_GEKO_ADDRESS").valore
            toMail = Configuration.objects.get(chiave="EMAIL_CUSTOMER_ADDRESS").valore
            fromMail = Configuration.objects.get(chiave="EMAIL_METODO_ADDRESS").valore
            sendEmail(f"[METODO][Nota Ordine:{ordine.rif_ordine}]",f"Nota: {nota}",fromMail, toMail, replyMail)

        #send mail to Geko
        if request.user.groups.filter(name='Customer').exists():
            replyMail = Configuration.objects.get(chiave="EMAIL_CUSTOMER_ADDRESS").valore
            toMail = Configuration.objects.get(chiave="EMAIL_GEKO_ADDRESS").valore
            fromMail = Configuration.objects.get(chiave="EMAIL_METODO_ADDRESS").valore
            sendEmail(f"[METODO][Nota Ordine:{ordine.rif_ordine}]",f"Nota: {nota}",fromMail, toMail, replyMail)

        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Modal Ordine',
            'ordine': ordine,
            'action': 'note',
        }
        return render(request, template_name='Ordini/uxReply.html', context=context)

    rif = request.GET.get('order', None)
    appendice = request.GET.get('appendice', None)
    serie = request.GET.get('serie', None)
    anno = request.GET.get('anno', None)

    if rif:
        zif = rif.lstrip('0')
        ordine = Ordine.objects.get(rif_ordine= rif, anno=anno, appendice=appendice, serie=serie)
        from Tickets.models import Ticket

        commessa_ticket = f"{ordine.serie}.{ordine.rif_ordine}.{ordine.appendice}.{ordine.anno}"
        tickets_commessa = Ticket.objects.filter(ordine=commessa_ticket).order_by('-data_inserimento')
        tracce = Tracciabilita.objects.filter(rif_ordine__rif_ordine__iregex = rf'[^1-9]{zif}$', rif_ordine__anno = anno, rif_ordine__serie =serie)
        maxLinee = Linea.objects.filter(rif_ordine= rif, anno=anno, appendice=appendice, serie=serie).aggregate(data = Max('data_inserimento'))
        
        # Subquery per ottenere la descrizione dall'anagrafica
        description_subquery = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values('description')[:1]
        
        #SOLO ULTIME LINEE INSERITE.
        linee = Linea.objects.filter(rif_ordine= rif, anno=anno, appendice=appendice, serie=serie).filter(~Q(annullata=True)).filter(~Q(duplicata=True)).annotate(
            description=Subquery(description_subquery)
        ).order_by('n_riga','-data_inserimento')
        #Coloro le righe in base all'alternanza dell'articolo.
        for i, linea in enumerate(linee):
            if i == 0:
                colore = nextColor()
            elif linea.articolo != linee[i-1].articolo:
                colore = nextColor()
            else:
                colore = colore
            
            linea.colore = colore

        zerie = serie.lstrip('0')
        ctrQta = ControlloQlta.objects.filter(ordine__iregex = rf'{zerie}.{zif}$',data_inserimento__year__gte =anno)
        lineeSum = linee.values('rif_ordine').aggregate(Sum('qta'))

        if appendice == "0":
            re_appendice = ".*"
        else:
            re_appendice = appendice
        files = FileOrdini.objects.filter(rif_ordine__contains = zif, anno__contains=anno, serie__contains=serie.lstrip('0'), appendice__iregex=re_appendice)
        
        # Recupera la data di scadenza originale dallo storico
        from .models import StoricoScadenza
        storico_primo = StoricoScadenza.objects.filter(ordine=ordine).order_by('data_modifica').first()
        data_scadenza_originale = storico_primo.data_scadenza_precedente if storico_primo else None
        
        # Calcola il tempo teorico di produzione
        tempo_produzione = ordine.tempo_produzione_teorico()

    else:
        ordine = {}
        commessa_ticket = ""
        tickets_commessa = []
        tracce = []
        ctrQta = []
        linee = []
        files =[]
        lineeSum = []
        data_scadenza_originale = None
        tempo_produzione = 0

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Modal Ordine',
        'ordine': ordine,
        'tracce': tracce,
        'qlta': ctrQta,
        'linee': linee,
        'lineeSum': lineeSum,
        'files': files,
        'commessa_ticket': commessa_ticket,
        'tickets_commessa': tickets_commessa,
        'data_scadenza_originale': data_scadenza_originale,
        'tempo_produzione': tempo_produzione
    }

    print = request.GET.get("print", None)
    manage = request.GET.get("manage", None)
    if print:
        context['action'] = 'ordine'
        return render(request, template_name='tplPrint.html', context=context)
    elif manage:
        context['action'] = 'ordine'
        return render(request, template_name='Ordini/tplManageOrder.html', context=context)
    else:
        return render(request, template_name='Ordini/mdlOrdine.html', context=context)

@user_passes_test(isGeko)
@login_required
def vwloadOrders(request):
    ordine = []
    linee_importate = 0
    
    if request.method == 'POST':
        # Importazione da file TXT
        files = request.FILES.getlist('files', None)

        if files:
            data = parseOrderFromFiles(files)
            for d in data:
                #02042024
                data_scadenza = datetime.datetime.strptime(d['Data consegna'].strip(), "%d%m%Y") 
                
                insertLinea(ordine=d['N.ro Ordine'].strip(), data_consegna=None, data_scadenza=data_scadenza, anno=d['Periodo riferimento'].strip(), articolo=d['Cod. Articolo'].strip(), 
                            qta=d['Quantita'].strip(), prezzo_ea=d['Prezzo finale'].strip(), variante=d['Variante'].strip(), sconto=d['Sconto unitario'].strip(), 
                            magazzino='', cliente='', serie=d['Serie numerazione'].strip(), n_riga=d['N.ro prog. riga'].strip(), stato='INS', appendice=d['Appendice'].strip())
                linee_importate += 1
            
            if linee_importate > 0:
                messages.success(request, f'Importate {linee_importate} righe da file TXT')
        
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Importa Ordini',
        'ordine': ordine,
        'linee_importate': linee_importate,
    }
    return render(request, template_name='Ordini/tplLoadOrder.html', context=context)

@user_passes_test(isGekoAdmin)
@login_required
def vwScorporazioneMassa(request):
    today = datetime.date.today()
    default_from = (today - datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    default_to = today.strftime("%Y-%m-%d")

    righe = []
    searched = False

    if request.method == 'POST':
        articolo = request.POST.get('articolo', '').strip()
        variante = request.POST.get('variante', '').strip()
        dtFrom = request.POST.get('dtFrom', default_from)
        dtTo = request.POST.get('dtTo', default_to)
        searched = True

        linea_ids = request.POST.getlist('linea_ids')
        scorporate_ids = set(request.POST.getlist('scorpora'))

        aggiornate = 0
        if linea_ids:
            linee_da_aggiornare = Linea.objects.filter(id__in=linea_ids).exclude(annullata=True)
            for linea in linee_da_aggiornare:
                nuovo_stato = str(linea.id) in scorporate_ids
                if linea.scorporato != nuovo_stato:
                    linea.scorporato = nuovo_stato
                    linea.save(update_fields=['scorporato'])
                    aggiornate += 1

        if aggiornate:
            messages.success(request, f"Aggiornate {aggiornate} righe.")
        else:
            messages.info(request, "Nessuna modifica da salvare.")
    else:
        articolo = request.GET.get('articolo', '').strip()
        variante = request.GET.get('variante', '').strip()
        dtFrom = request.GET.get('dtFrom', default_from)
        dtTo = request.GET.get('dtTo', default_to)
        searched = bool(articolo)

    if searched and articolo:
        linee_filtrate = Linea.objects.filter(
            articolo__icontains=articolo,
            data_consegna__range=[dtFrom, dtTo],
        )
        if variante:
            linee_filtrate = linee_filtrate.filter(variante__icontains=variante)

        righe = list(linee_filtrate.order_by('-data_consegna', 'rif_ordine'))

        # Recupero in blocco lo stato degli ordini di appartenenza (per sapere se consegnati)
        riferimenti = set((r.rif_ordine, r.anno) for r in righe)
        ordini_map = {}
        if riferimenti:
            q_ordini = Q()
            for rif, anno in riferimenti:
                q_ordini |= Q(rif_ordine=rif, anno=anno)
            for o in Ordine.objects.filter(q_ordini):
                chiave = (o.rif_ordine, o.anno, o.appendice or '', o.serie or '')
                ordini_map[chiave] = o

        for r in righe:
            chiave = (r.rif_ordine, r.anno, r.appendice or '', r.serie or '')
            ordine = ordini_map.get(chiave)
            r.ordine_obj = ordine
            r.ordine_display = str(ordine) if ordine else f"{r.serie}.{r.rif_ordine}.{r.appendice}-{r.anno}"
            r.consegnato = bool(ordine and ordine.stato == 'CON')

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Scorporazione di Massa',
        'articolo': articolo,
        'variante': variante,
        'dtFrom': dtFrom,
        'dtTo': dtTo,
        'righe': righe,
        'searched': searched,
    }
    return render(request, template_name='Ordini/tplScorporazioneMassa.html', context=context)

@user_passes_test(isGeko)
@login_required
def setOrdine(request):
    def _normalize_key_value(value):
        if value is None:
            return None
        normalized = str(value).strip()
        if normalized == '' or normalized.lower() in ['none', 'null']:
            return None
        return normalized

    def _nullable_q(field_name, value):
        if value is None:
            return Q(**{f"{field_name}__isnull": True}) | Q(**{field_name: ''})
        return Q(**{field_name: value})

    rif = _normalize_key_value(request.GET.get('ordine', None))
    appendice = _normalize_key_value(request.GET.get('appendice', None))
    serie = _normalize_key_value(request.GET.get('serie', None))
    anno = _normalize_key_value(request.GET.get('anno', None))
    action = request.GET.get("a", None)
    idLinea = request.GET.get('idLinea', False)
    blocca = request.GET.get('blocca', False)
    evadi = request.GET.get('evadi', False)
    annulla = request.GET.get('annulla', False)
    duplica = request.GET.get('duplica', False)
    scorpora = request.GET.get('scorpora', False)
    reincorpora = request.GET.get('reincorpora', False)
    dividiQta = request.POST.get('dividiQta', False)

    ordine_filter = Q(rif_ordine=rif, anno=anno) & _nullable_q('appendice', appendice) & _nullable_q('serie', serie)
    ordine = Ordine.objects.filter(ordine_filter).first()
    if not ordine:
        return HttpResponse("Ordine non trovato", status=404)

    linee_filter = Q(rif_ordine=rif, anno=anno) & _nullable_q('appendice', appendice) & _nullable_q('serie', serie)
    

    #CAMBIO STATO LINEE
    if action == 'stato':
        stato = request.GET.get('s')
            
        if idLinea:
            linea = Linea.objects.filter(linee_filter, id=idLinea).first()
            if not linea:
                return HttpResponse("Linea non trovata", status=404)
        
            if evadi:
                linea.blocca_linea = False
                linea.evasione_parziale = True

            if blocca:
                linea.evasione_parziale = False
                linea.blocca_linea = True

            if duplica:
                linea.duplicata = True
            
            if annulla:
                linea.annullata = True

            if scorpora:
                linea.scorporato = True

            if reincorpora:
                linea.scorporato = False


            linea.save()

        # se stato in spedizione (SPE) ed esiste una linea bloccata, allora lo sato diventa spedizione parziale. (SPP)
        if stato == 'SPE':
            blockedLine = Linea.objects.filter(linee_filter, blocca_linea=True).exists()
            if blockedLine:
                linee = Linea.objects.filter(linee_filter)
                for l in linee:
                    if not l.blocca_linea:
                        if not l.emessa_bolla:
                            l.evasione_parziale = True
                            l.save()
                stato = 'SPP' 

        ordine.stato = stato
        ordine.save()

        #DIVISIONE DELLE LINEE PER MODIFICA QUANTITA
    if action == 'dividi':
        if idLinea:
            linea = Linea.objects.filter(linee_filter, id=idLinea).first()
            if not linea:
                return HttpResponse("Linea non trovata", status=404)
            dataScadenzaOriginale = request.GET.get('dataScadenzaOriginale', None)
            
            #é stata inviata anche la quantita da dividere?
            if dividiQta:
                nuovaScadenza = request.POST.get('nuovaScadenza', None)
                
                try:
                    (oldLinea, newLinea, ordineCreato, nuovoOrdineNome) = dividiLinea(
                        linea=linea, 
                        qta=dividiQta,
                        nuova_scadenza=nuovaScadenza
                    )
                    oldLinea.save()
                    newLinea.save()
                    
                    context = {
                        'action': 'results',
                        'oldLinea': oldLinea,
                        'newLinea': newLinea,
                        'ordineCreato': ordineCreato,
                        'nuovoOrdineNome': nuovoOrdineNome,
                    }
                    return render(request, template_name='Ordini/uxManageOrder.html', context=context)
                except ValueError as e:
                    context = {
                        'action': 'error',
                        'errorMessage': str(e),
                    }
                    return render(request, template_name='Ordini/uxManageOrder.html', context=context)

            else:
                context = {
                    'idLinea': idLinea,
                    'linea': linea,
                    'action': 'dividiForm',
                    'dataScadenzaOriginale': dataScadenzaOriginale,
                }
                return render(request, template_name='Ordini/uxManageOrder.html', context=context)

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Set Ordini',
        'ordine': ordine,
    }
    return render(request, template_name='Ordini/uxReply.html', context=context)

def insertLinea(ordine, data_consegna, data_scadenza, anno, articolo, qta, prezzo_ea, variante, sconto, magazzino, cliente, serie, n_riga, stato, appendice):
    fromGekosas = False
    ordineGiaConsegnato = False

    #creo ordine
    ordExists = Ordine.objects.filter(rif_ordine=ordine, anno=anno, serie=serie).exists()
    ordAppExists = Ordine.objects.filter(rif_ordine=ordine, anno=anno, serie=serie, appendice= appendice).exists()

    if ordAppExists:
        ord = Ordine.objects.get(rif_ordine=ordine, anno=anno, serie=serie, appendice= appendice)
        if ord.stato != "CON":
            if ord.stato != "ANN":
                ord.data_consegna = data_consegna
                ord.data_scadenza = data_scadenza
                ord.stato = stato
                ord.save()
        else:
            ordineGiaConsegnato = True
            loggerOrdini.error(f"Ordine {ord.rif_ordine} già consegnato. Lo stato non sarà aggiornato.")
            err = Errori(name="Importazione Ordini", testo="Ordine gia consegnato", rif_ordine=f"{ord.rif_ordine}", serie=f"{ord.serie}", anno=f"{ord.anno}", appendice=f"{ord.appendice}")
            err.save()

    if not ordAppExists and ordExists:
        if appendice != '' and appendice != '0' and appendice != None: #ordine con appendice R o T
            ord = Ordine(rif_ordine=ordine,data_consegna = data_consegna, data_scadenza = data_scadenza, anno = anno, stato = stato, serie=serie, appendice=appendice)
            #ord.save()
        else: #ordine entrante proveniente da gekosas o senzs appendice
            ords = Ordine.objects.filter(rif_ordine=ordine, anno=anno, serie=serie)
            for o in ords:
                if o.appendice == '' or o.appendice == '0' or o.appendice == None:
                    ord = o
                    break

        ord.data_consegna = data_consegna
        ord.data_scadenza = data_scadenza
        if ord.stato != "CON":
            if ord.stato != "ANN":
                ord.stato = stato
                ord.save()
        else:
            ordineGiaConsegnato = True
            loggerOrdini.error(f"Ordine {ord.rif_ordine} già consegnato. Lo stato non sarà aggiornato.")
            err = Errori(name="Importazione Ordini", testo="Ordine gia consegnato", rif_ordine=f"{ord.rif_ordine}", serie=f"{ord.serie}", anno=f"{ord.anno}", appendice=f"{ord.appendice}")
            err.save()
    
    if not ordExists:
        ord = Ordine(rif_ordine=ordine,data_consegna = data_consegna, data_scadenza = data_scadenza, anno = anno, stato = stato, serie=serie, appendice=appendice)
        ord.save()


    #IMPORTO LINEEE
    if not ordineGiaConsegnato:
        #marco linee vecchie come annullate.
        oldLines = Linea.objects.filter(rif_ordine=ordine, anno=anno, appendice=appendice, serie=serie).filter(~Q(annullata=True)).filter(data_inserimento__lt = datetime.datetime.today().date())
        for ol in oldLines:
            loggerOrdini.warning(f"Linea annullata: {ol.rif_ordine}-{ol.appendice}-{ol.anno} riga: {ol.n_riga}")
            ol.annullata = True
            ol.save()
        
        #capisco se la linea esiste, escludo qta dalla ricerca.
        #lineaExists = Linea.objects.filter(rif_ordine=ordine, anno=anno, appendice=appendice, articolo=articolo, variante = variante, serie=serie, n_riga=n_riga).exists()
        lineaExists = Linea.objects.filter(rif_ordine=ordine, anno=anno, appendice=appendice, articolo=articolo, variante = variante, serie=serie, n_riga=n_riga).filter(~Q(annullata=True)).exists()
        
        #determino se esiste gia un linea con lo stesso numero di riga ma articolo o variante diverso e la marco come duplicata
        if not lineaExists:
            duplicated = Linea.objects.filter(rif_ordine=ordine, anno=anno, appendice=appendice, serie=serie, n_riga=n_riga).filter(~Q(annullata=True)).exists()
            if duplicated:
                dupLines = Linea.objects.filter(rif_ordine=ordine, anno=anno, appendice=appendice, serie=serie, n_riga=n_riga)
                for d in dupLines:
                    d.duplicata = True
                    d.save()
                    loggerOrdini.warning(f"Linea duplicata ordine: {d.rif_ordine}-{d.appendice}-{d.anno} riga: {d.n_riga}")

        #ordini provenienti da GekoSAS hanno appendice = 0, quindi va provato anche l' esistenza di questa variante
        if not lineaExists:
            if appendice == "0":
                lineaExists = Linea.objects.filter(rif_ordine=ordine, anno=anno, appendice='0', articolo=articolo, qta = qta, variante = variante, serie=serie, n_riga=n_riga).exists()
                fromGekosas = True
            else:
                lineaExists = False

        
        if lineaExists:
            if fromGekosas:
                ll = Linea.objects.filter(rif_ordine=ordine, anno=anno, appendice='0', articolo=articolo, variante = variante, serie=serie)
            else:
                ll = Linea.objects.filter(rif_ordine=ordine, anno=anno, appendice=appendice, articolo=articolo, variante = variante, serie=serie)
            
            #aggiorno eventualmente la data di scadenza e qta
            for l in ll:
                save = False
                if l.data_scadenza != data_scadenza:
                    l.data_scadenza=data_scadenza
                    save = True

                if l.qta != qta:
                    l.qta=qta
                    save = True

                if l.cliente != cliente:
                    l.cliente = cliente
                    save = True

                if save:
                    l.save()

        if not lineaExists:
            l = Linea(rif_ordine=ordine,data_scadenza=data_scadenza, anno=anno, appendice=appendice, articolo=articolo, qta = qta, prezzo_ea=prezzo_ea, variante = variante, sconto_uni = sconto, magazzino = magazzino, cliente = cliente, serie=serie, n_riga=n_riga)
            l.save()

    
    return

def parseOrderFromFiles(files):
    data = []
    for file in files:
        lines = file.readlines()
        if lines:
            headers = lines[0].decode('utf-8').strip().split('@')
            for line in lines[1:]:
                data_dict = {}
                values = line.decode('utf-8').strip().split('@')
                for i in range(len(headers)):
                    data_dict[headers[i]] = values[i]
                data.append(data_dict)

    return data

def scFetchOrderByMail():
    loggerOrdini.info(f"AVVIO LETTURA MAIL")

    # Create 'attachments' directory if it doesn't exist
    attachments_dir = 'Metodo/media/mailAttachments'
    extract_dir = 'Metodo/media/attachmentExtract'
    if not os.path.exists(attachments_dir):
        os.makedirs(attachments_dir)

    # Connect to IMAP server
    user = Configuration.objects.get(chiave="EMAIL_ORDINI_USER")
    password = Configuration.objects.get(chiave="EMAIL_ORDINI_PASSWORD")
    server = Configuration.objects.get(chiave="EMAIL_SERVER")
    
    lastMessageIdIstance, created = Configuration.objects.get_or_create(chiave="ID_EMAIL")
    lastMessageId = int(lastMessageIdIstance.valore)


    client = imapclient.IMAPClient(server.valore, use_uid=True)
    client.login(user.valore, password.valore)
    client.select_folder('INBOX')

    # Retrieve the list of message IDs already processed
    processed_message_ids = set(ProcessedEmail.objects.values_list('message_id', flat=True))

    # Search for emails with attachments
    messages = client.search(['NOT DELETED', 'HAS ATTACHMENT'])

    if lastMessageId > len(messages):
        lastMessageId = 0

   # messages = [msgid for msgid in messages if int(msgid) > lastMessageId]

    batch = messages[-100:] + messages[lastMessageId:lastMessageId+100]

    for msgid, data in client.fetch(batch, ['RFC822', 'INTERNALDATE']).items():
        email_message = message_from_bytes(data[b'RFC822'])
        internal_date = data[b'INTERNALDATE']
        
        # Check if the email is new (not previously processed)
        if msgid not in processed_message_ids:
            subject = email_message.get('subject', '')

            for part in email_message.walk():
                if part.get_content_maintype() == 'multipart':
                    continue
                if part.get('Content-Disposition') is None:
                    continue
                filename = part.get_filename()
                if filename and filename.lower().endswith('.zip'):
                    attachment_path = os.path.join(attachments_dir, filename)
                    try:
                        with open(attachment_path, 'wb') as f:
                            f.write(part.get_payload(decode=True))

                        # Extract the contents into a directory named 'extracts' and delete zipfile.     
                        with zipfile.ZipFile(attachment_path, 'r') as zip_ref:
                            zip_ref.extractall(extract_dir)
                            loggerOrdini.info(f"ALLEGATO SCARICATO '{filename}' DALLA MAIL '{subject}'")
                    
                    except Exception as e:
                        loggerOrdini.error(f"ERRORE NEL SALVATAGGIO ALLEGATO '{filename}': {e}")
                        err = Errori(name="Importazione Ordini", testo=f"Errore Salvataggio '{filename}': {e}", rif_ordine=f"-", serie=f"-", anno=f"-", appendice=f"-")
                        err.save()
                            

                    # parse all extracted files: delete the pdf and import the txt.
                    for file in os.listdir(extract_dir):
                        if file.lower().endswith('.pdf'):
                            os.remove(os.path.join(extract_dir, file))
                        if file.lower().endswith('.txt'):
                            loggerOrdini.info(f"IMPORTAZIONE: '{file}'")
                            try:
                                importFileAndDelete(os.path.join(extract_dir, file))
                                loggerOrdini.info(f"IMPORTAZIONE AVVENUTA CON SUCCESSO:'{file}'")
                            except Exception as e:
                                loggerOrdini.error(f"ERRORE IMPORTAZIONE '{file}': {e}")
                                err = Errori(name="Importazione Ordini", testo=f"Errore importazione '{file}': {e}", rif_ordine=f"-", serie=f"-", anno=f"-", appendice=f"-")
                                err.save()

                    os.remove(attachment_path)
                    
                    ProcessedEmail.objects.create(message_id=msgid,subject= subject)

        lastMessageId = max(lastMessageId,int(msgid))
    
    lastMessageIdIstance.valore = str(lastMessageId)
    lastMessageIdIstance.save()

    loggerOrdini.info(f"FINE LETTURA MAIL")
    # Logout and close connection
    client.logout()

def scFetchOrderByMailDateRange(data_da, data_a):
    """
    Legge le mail in un range di date specifico e importa gli ordini
    
    Args:
        data_da: data inizio range (datetime.date o datetime.datetime)
        data_a: data fine range (datetime.date o datetime.datetime)
    
    Returns:
        tuple: (numero_mail_processate, numero_ordini_importati, lista_errori)
    """
    loggerOrdini.info(f"AVVIO LETTURA MAIL PER RANGE DATE: {data_da} - {data_a}")
    
    mail_processate = 0
    ordini_importati = 0
    errori = []

    # Create 'attachments' directory if it doesn't exist
    attachments_dir = 'Metodo/media/mailAttachments'
    extract_dir = 'Metodo/media/attachmentExtract'
    if not os.path.exists(attachments_dir):
        os.makedirs(attachments_dir)

    try:
        # Connect to IMAP server
        user = Configuration.objects.get(chiave="EMAIL_ORDINI_USER")
        password = Configuration.objects.get(chiave="EMAIL_ORDINI_PASSWORD")
        server = Configuration.objects.get(chiave="EMAIL_SERVER")
        
        client = imapclient.IMAPClient(server.valore, use_uid=True)
        client.login(user.valore, password.valore)
        client.select_folder('INBOX')

        # Retrieve the list of message IDs already processed
        processed_message_ids = set(ProcessedEmail.objects.values_list('message_id', flat=True))

        # Convert dates to datetime if needed
        if isinstance(data_da, datetime.date) and not isinstance(data_da, datetime.datetime):
            data_da = datetime.datetime.combine(data_da, datetime.time.min)
        if isinstance(data_a, datetime.date) and not isinstance(data_a, datetime.datetime):
            data_a = datetime.datetime.combine(data_a, datetime.time.max)

        # Search for emails with attachments in the date range
        # IMAP SINCE is inclusive, BEFORE is exclusive (day before)
        messages = client.search([
            'NOT DELETED', 
            'HAS ATTACHMENT',
            'SINCE', data_da,
            'BEFORE', data_a + datetime.timedelta(days=1)
        ])

        loggerOrdini.info(f"TROVATE {len(messages)} EMAIL NEL RANGE")

        for msgid, data in client.fetch(messages, ['RFC822', 'INTERNALDATE']).items():
            email_message = message_from_bytes(data[b'RFC822'])
            internal_date = data[b'INTERNALDATE']
            
            # Check if the email is new (not previously processed)
            if msgid not in processed_message_ids:
                subject = email_message.get('subject', '')
                mail_processate += 1

                for part in email_message.walk():
                    if part.get_content_maintype() == 'multipart':
                        continue
                    if part.get('Content-Disposition') is None:
                        continue
                    filename = part.get_filename()
                    if filename and filename.lower().endswith('.zip'):
                        attachment_path = os.path.join(attachments_dir, filename)
                        try:
                            with open(attachment_path, 'wb') as f:
                                f.write(part.get_payload(decode=True))

                            # Extract the contents into a directory named 'extracts' and delete zipfile.     
                            with zipfile.ZipFile(attachment_path, 'r') as zip_ref:
                                zip_ref.extractall(extract_dir)
                                loggerOrdini.info(f"ALLEGATO SCARICATO '{filename}' DALLA MAIL '{subject}'")
                        
                        except Exception as e:
                            loggerOrdini.error(f"ERRORE NEL SALVATAGGIO ALLEGATO '{filename}': {e}")
                            err = Errori(name="Importazione Ordini", testo=f"Errore Salvataggio '{filename}': {e}", rif_ordine=f"-", serie=f"-", anno=f"-", appendice=f"-")
                            err.save()
                            errori.append(f"Errore salvataggio '{filename}': {e}")
                                

                        # parse all extracted files: delete the pdf and import the txt.
                        for file in os.listdir(extract_dir):
                            if file.lower().endswith('.pdf'):
                                os.remove(os.path.join(extract_dir, file))
                            if file.lower().endswith('.txt'):
                                loggerOrdini.info(f"IMPORTAZIONE: '{file}'")
                                try:
                                    importFileAndDelete(os.path.join(extract_dir, file))
                                    loggerOrdini.info(f"IMPORTAZIONE AVVENUTA CON SUCCESSO:'{file}'")
                                    ordini_importati += 1
                                except Exception as e:
                                    loggerOrdini.error(f"ERRORE IMPORTAZIONE '{file}': {e}")
                                    err = Errori(name="Importazione Ordini", testo=f"Errore importazione '{file}': {e}", rif_ordine=f"-", serie=f"-", anno=f"-", appendice=f"-")
                                    err.save()
                                    errori.append(f"Errore importazione '{file}': {e}")

                        os.remove(attachment_path)
                        
                        ProcessedEmail.objects.create(message_id=msgid, subject=subject)

        loggerOrdini.info(f"FINE LETTURA MAIL PER RANGE DATE: {mail_processate} mail processate, {ordini_importati} ordini importati")
        
        # Logout and close connection
        client.logout()
        
    except Exception as e:
        loggerOrdini.error(f"ERRORE LETTURA MAIL PER RANGE DATE: {e}")
        errori.append(f"Errore connessione email: {e}")
    
    return mail_processate, ordini_importati, errori

def importFileAndDelete(file):
    with open(file, 'rb') as f:
        lines = f.readlines()
        #Parse Header
        headers = lines[0].decode('utf-8').strip().split('@')
        #Parse order lines
        for line in lines[1:]:
            d = {}
            values = line.decode('latin-1').strip().split('@')
            for i in range(len(headers)):
                d[headers[i]] = values[i]
            
            #cliente a volte non ha l'header quindi lo prendo come assoluto
            try:
                clienteField = d['Tipo doc. riferimento cliente']
            except:
                clienteField = values[len(values)-1]

            #insert line in database
            data_scadenza = datetime.datetime.strptime(d['Data consegna'].strip(), "%d%m%Y") 

            insertLinea(ordine=d['N.ro Ordine'].strip(), data_consegna=None, data_scadenza=data_scadenza, anno=d['Periodo riferimento'].strip(), articolo=d['Cod. Articolo'].strip(), 
                        qta=d['Quantita'].strip(), prezzo_ea=d['Prezzo finale'].strip(), variante=d['Variante'].strip(), sconto=d['Sconto unitario'].strip(), 
                        magazzino='', cliente=clienteField, serie=d['Serie numerazione'].strip(), n_riga=d['N.ro prog. riga'].strip(), stato='INS', appendice=d['Appendice'].strip())
    #Remove file
    os.remove(file)

def scImporthOrderByMail():
    loggerOrdini.info(f"AVVIO IMPORTAZIONE ORDINI")

    extract_dir = 'Metodo/media/attachmentExtract/'
    data = []
    for file_name in os.listdir(extract_dir):
        if file_name.lower().endswith('.txt'):
            file_path = os.path.join(extract_dir, file_name)
            try:
                #Parse txt file
                with open(file_path, 'rb') as file:
                    lines = file.readlines()
                    if lines:
                        #Parse Header
                        headers = lines[0].decode('utf-8').strip().split('@')
                        #Parse order lines
                        for line in lines[1:]:
                            d = {}
                            values = line.decode('latin-1').strip().split('@')
                            for i in range(len(headers)):
                                d[headers[i]] = values[i]
                            
                            #insert line in database
                            data_scadenza = datetime.datetime.strptime(d['Data consegna'].strip(), "%d%m%Y") 

                            insertLinea(ordine=d['N.ro Ordine'].strip(), data_consegna=None, data_scadenza=data_scadenza, anno=d['Periodo riferimento'].strip(), articolo=d['Cod. Articolo'].strip(), 
                                        qta=d['Quantita'].strip(), prezzo_ea=d['Prezzo finale'].strip(), variante=d['Variante'].strip(), sconto=d['Sconto unitario'].strip(), 
                                        magazzino='', cliente='', serie=d['Serie numerazione'].strip(), n_riga=d['N.ro prog. riga'].strip(), stato='INS', appendice=d['Appendice'].strip())
                #Remove file
                os.remove(file_path)
                loggerOrdini.info(f"RIMOZIONE FILE: {file_path}")

            except Exception as e:
                loggerOrdini.error(f"ERRORE PARSING FILE '{file_name}': {e}")
    loggerOrdini.info(f"FINE IMPORTAZIONE ORDINI")
    return

def scSyncOrders():
    loggerScheduler.info('AVVIO SINCRONIZZAZIONE ORDINI CON GEKOSAS')
    item, created = Configuration.objects.get_or_create(chiave="IDX_SYNC")
    if created:
        idxStart = 0
    else:
        idxStart = int(item.valore)

    ordiniNonChiusi = Ordine.objects.filter(~Q(stato="CON"))
    idxMax = len(ordiniNonChiusi)

    idxEnd = idxStart + 10
    if idxEnd >= idxMax:
        idxEnd = idxMax
        idxStart = 0

    ordiniDiLavoro = ordiniNonChiusi[idxStart:idxEnd]

    idxStart = idxStart + 10
    if idxStart >= idxMax:
        idxStart = 0

    item.valore = str(idxStart)
    item.save()

    dataBase = mysql.connector.connect(
            host ="gekosas.it",
            user ="gekosas_RoccoMySql",
            passwd ="NelMezzoDelCammin"
        )
    cursorObject = dataBase.cursor(buffered=True)

    for o in ordiniDiLavoro:
        qry = "select * from gekosas_1102815production.inc_ord where Ord_num ="+str(o.rif_ordine) +" and Per_rif="+str(o.anno)+";"
        cursorObject.execute(qry)

        row = cursorObject.fetchone()

        Status = row[20]
        if Status == 'Consegnato':
            stato = 'CON'        
        elif Status == 'In lavorazione':
            stato = 'LAV'
        elif Status == 'In spedizione':
            stato = 'SPE'
        else:
            stato = 'INS'
        
        o.stato = stato
        o.save()

    ordiniChiusi = Ordine.objects.filter(stato="CON", data_consegna=None)[:10]
    for o in ordiniChiusi:
        qry = "select * from gekosas_1102815production.inc_ord where Ord_num ="+str(o.rif_ordine) +" and Per_rif="+str(o.anno)+";"
        cursorObject.execute(qry)

        row = cursorObject.fetchone()

        data_cons = row[7]
        o.data_consegna = data_cons
        o.save()


    dataBase.close()
    loggerScheduler.info('FINE SINCRONIZZAZIONE ORDINI CON GEKOSAS')
    return idxEnd

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwAttivaProduzione(request):
    oo = []
    dtFrom = request.GET.get('dtFrom', None)
    dtTo = request.GET.get('dtTo', None)
    if request.GET:
        oo = Ordine.objects.filter(data_scadenza__range=[dtFrom,dtTo], stato = "INS")
        for o in oo:
            o.stato = "LAV"
            o.save()

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Ativa Produzione',
        'ordini': oo,
        'dtF':dtFrom,
        'dtT':dtTo
    }
    return render(request, template_name='Ordini/tplAttivaProduzione.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwConsegna(request):

    oo = Ordine.objects.filter(Q(stato = "SPE") | Q(stato='SPP'))

    if request.GET:
        cAll = request.GET.get('consegnaTutto', False)
        c40 = request.GET.get('c40', False)
        c41 = request.GET.get('c41', False)
        c42 = request.GET.get('c42', False)
        c43 = request.GET.get('c43', False)
        c01 = request.GET.get('c01', False)

        suffix = ""
        if cAll: 
            oo = oo
            suffix += "Tutto"
        if c40: 
            oo = oo.filter(serie__contains = '40')
            suffix += "40"
        if c41: 
            oo = oo.filter(serie__contains = '41')
            suffix += "41"
        if c42: 
            oo = oo.filter(serie__contains = '42')
            suffix += "42"
        if c43: 
            oo = oo.filter(serie__contains = '43')
            suffix += "43"
        if c01: 
            oo = oo.filter(serie__contains = '01')
            suffix += "01"       

        data = datetime.date.today().strftime("%Y%m%d")
        filename = f"consegna{suffix}-{data}.txt"

        if cAll or c41 or c42 or c43 or c40 or c01:         
            #genero file consegna per ReadyPro
            content = ""
            for o in oo:
                
                linee = Linea.objects.filter(rif_ordine = o.rif_ordine, anno = o.anno, serie = o.serie, appendice=o.appendice).filter(~Q(annullata=True)).filter(~Q(duplicata=True))
                
                #se ci sono linee da spedire scrivo l'intestazione.
                ordineDaInserire = False
                if o.stato == 'SPP':
                    #ordine in evasione parziale, esiste una lina in evasione con bolla non emessa.
                    for l in linee: 
                        if l.evasione_parziale and not l.emessa_bolla:
                            ordineDaInserire = True
                            break
                else:
                    ordineDaInserire = True
                            
                if ordineDaInserire:
                    content += f"Riferimento |ordine {o.serie}.{o.rif_ordine}\r\n"
                else:
                    pass
                
                for l in linee:
                    #evasione parziale, non bloccata, non annullata, non duplicata, non bolla gia emessa
                    if ((o.stato == 'SPP' and l.evasione_parziale and not l.emessa_bolla) or o.stato == "SPE") and not l.blocca_linea and not l.duplicata and not l.annullata and not l.emessa_bolla:
                        try:
                            variante = l.variante.replace("_","")
                        except:
                            variante = l.variante
                        
                       
                        prezzoLinea = l.prezzo_ea
                        if variante == "" or variante == None:
                            content += f"{l.articolo}||{int(l.qta)}|PZ|{prezzoLinea}\r\n"
                        else:
                            content += f"{l.articolo}.{variante}||{int(l.qta)}|PZ|{prezzoLinea}\r\n" 

                        #inserisco linea in documento di trasporto per fare la generazione del documento tecnico.
                        dtLinea = DocumentiTrasporto(rif_ordine = l.rif_ordine, 
                                                    anno = l.anno,
                                                    appendice = l.appendice,
                                                    articolo = l.articolo,
                                                    qta = l.qta,
                                                    variante = l.variante,
                                                    cliente = l.cliente,
                                                    serie = l.serie,
                                                    n_riga = l.n_riga)
                        dtLinea.save()
                        
                        #se in evasione parziale segnare che la bolla 'e stata creata 
                        
                        l.emessa_bolla = True
                        l.data_consegna = datetime.date.today()
                        l.save()

            response = HttpResponse(content, content_type='text/plain')
            response['Content-Disposition'] = 'attachment; filename={0}'.format(filename)
            

            for o in oo:
                if o.stato == "SPE":
                    try:
                        o.data_consegna = datetime.date.today()
                        o.stato = "CON"
                        o.save()
                    except:
                        o.stato = "CON"
                        o.save()
                        
                #evasione parziale
                if o.stato == "SPP":
                    linee = Linea.objects.filter(rif_ordine = o.rif_ordine, anno = o.anno, serie = o.serie, appendice=o.appendice).filter(~Q(annullata=True)).filter(~Q(duplicata=True))
                    close = True
                    for l in linee:
                        if not l.evasione_parziale:
                           close = False
                    if close:
                        try:
                            o.data_consegna = datetime.date.today()
                            o.stato = "CON"
                            o.save()
                        except:
                            o.stato = "CON"
                            o.save()

            return response

        oo = Ordine.objects.filter(Q(stato = "SPE") | Q(stato = 'SPP'))

    lineeSum = Linea.objects.filter(rif_ordine=OuterRef('rif_ordine'), appendice=OuterRef("appendice"), serie=OuterRef("serie"), anno = OuterRef("anno")).filter(~Q(annullata=True)).filter(~Q(duplicata=True)).values('rif_ordine').annotate(totale=Sum('qta')).values('totale')
    oo = oo.annotate(totale = Subquery(lineeSum))

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Consegna Produzione',
        'ordini': oo,
    }
    return render(request, template_name='Ordini/tplConsegna.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwInserimentoManuale(request):
    lineeCount = 0
    ordiniCount = 0
    lineeScadenze = []
    linee = []
    allowed_series = ('40', '41', '42', '43', '01')
    allowed_appendici = ('T1', 'T2', 'R1', 'R2', 'CL')
    current_year = str(datetime.date.today().year)
    form_data = {
        'rif_ordine': '',
        'serie': '',
        'anno': current_year,
        'appendice': '',
        'dataScadenza': '',
    }

    #GENERA TANTI ORDINI QUANTI SONO LE LINEE CON SACENDENZA DIVERSE, GLI ORDINI SARANNO NOMINATI SERIE.ORDINE.APPENDICE.ANNO:DATA
    if request.POST:
        form_data = {
            'rif_ordine': (request.POST.get('rif_ordine', '') or '').strip(),
            'serie': (request.POST.get('serie', '') or '').strip(),
            'anno': (request.POST.get('anno', '') or '').strip(),
            'appendice': (request.POST.get('appendice', '') or '').strip().upper(),
            'dataScadenza': (request.POST.get('dataScadenza', '') or '').strip(),
        }

        rif_ordine = form_data['rif_ordine']
        serie = form_data['serie']
        anno = form_data['anno']
        appendice = form_data['appendice']

        validation_errors = []

        if serie not in allowed_series:
            validation_errors.append("Il campo Serie deve essere uno tra: 40, 41, 42, 43, 01.")

        if appendice not in allowed_appendici:
            validation_errors.append("Il campo Appendice deve essere uno tra: T1, T2, R1, R2, CL.")

        if not (anno.isdigit() and len(anno) == 4):
            validation_errors.append("Il campo Anno deve contenere esattamente 4 cifre.")

        if validation_errors:
            for err in validation_errors:
                messages.error(request, err)
        else:
            ordiniCount = 1

            #linee
            for r in range(0,50):
                n_riga = request.POST.get(f'n_riga_{r}',False)
                articolo = request.POST.get(f'articolo_{r}',False)
                variante = request.POST.get(f'variante_{r}',False)
                qta = request.POST.get(f'qta_{r}',False)
                prezzo = request.POST.get(f'prezzo_{r}',False)
                scadenza = request.POST.get(f'scadenza_{r}', False) 

                #numero di linee
                if articolo:
                    lineeCount += 1

                #numero di ordini e popolo le linee
                if scadenza:
                    if scadenza not in lineeScadenze:
                        lineeScadenze.append(scadenza)

                    linee.append({'n_riga':n_riga, 'articolo':articolo, 'variante':variante, 'qta':qta, 'prezzo':prezzo, 'scadenza':scadenza, 'rif_ordine':rif_ordine, 'serie':serie, 'anno':anno, 'appendice': appendice})
                
            ordiniCount = len(lineeScadenze)
                
            #creo gli ordini
            for l in linee:
                if ordiniCount > 1:
                    orderName = f"{l['rif_ordine'].zfill(7)}_{l['scadenza']}" 
                else:
                    orderName = l['rif_ordine'].zfill(7)

                serie = l['serie'].zfill(5)

                #creo linee
                insertLinea(n_riga=l['n_riga'], ordine=orderName, articolo=l['articolo'], 
                            variante=l['variante'], qta=l['qta'], prezzo_ea=l['prezzo'], data_scadenza=l['scadenza'], 
                            serie=serie, anno=l['anno'], appendice=l['appendice'],
                            data_consegna=None, sconto=None, magazzino=None, cliente=None, stato='INS')


    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Inserimento Manuale Ordine',
        'lineeCount': lineeCount,
        'ordiniCount': ordiniCount,
        'lineeDict': linee,
        'allowed_series': allowed_series,
        'allowed_appendici': allowed_appendici,
        'current_year': current_year,
        'form_data': form_data,
    }
    return render(request, template_name='Ordini/tplInserimentoManuale.html', context=context)

def dividiLinea(linea:Linea, qta, nuova_scadenza=None):
    """
    Divide una linea d'ordine in due:
    - La linea originale viene ridotta della quantità specificata
    - Viene creata una nuova linea con la quantità sottratta
    
    Se viene specificata una nuova scadenza diversa da quella dell'ordine originale,
    viene creato un nuovo ordine con suffisso della data (formato YYYY-MM-DD).
    Se l'ordine con quella scadenza esiste già, la nuova linea viene accorpata ad esso.
    
    Args:
        linea: Linea da dividere
        qta: Quantità da sottrarre dalla linea originale
        nuova_scadenza: Nuova data di scadenza (datetime.date o None). Se None, mantiene la scadenza originale.
    
    Returns:
        tuple: (oldLinea, newLinea, ordineCreato, nuovoOrdineNome)
    """
    import datetime
    
    fQta = float(qta)
    ordineCreato = False
    nuovoOrdineNome = None
    
    if fQta > linea.qta:
        raise ValueError(f"La quantità da sottrarre ({fQta}) deve essere minore o uguale alla quantità totale ({linea.qta})")
    
    # Gestione della scadenza e dell'ordine di destinazione
    if nuova_scadenza is None:
        nuova_scadenza = linea.data_scadenza
    
    # Converto la scadenza in datetime.date se è una stringa
    if isinstance(nuova_scadenza, str):
        nuova_scadenza = datetime.datetime.strptime(nuova_scadenza, "%Y-%m-%d").date()
    
    # Determino se la nuova scadenza è diversa da quella originale
    scadenza_diversa = (nuova_scadenza != linea.data_scadenza)
    
    # CASO 1: Spostamento dell'intera riga (quantità uguale al totale)
    if fQta == linea.qta:
        # Riferimento ordine e dettagli per lo spostamento
        nuovo_rif_ordine = linea.rif_ordine
        nuova_appendice = linea.appendice
        nuova_serie = linea.serie
        nuovo_anno = linea.anno
        
        if scadenza_diversa:
            # Creo il nome del nuovo ordine con suffisso della data (formato YYYY-MM-DD)
            data_suffisso = nuova_scadenza.strftime("%Y-%m-%d")
            # Rimuovo eventuale suffisso di data esistente dal rif_ordine
            rif_base = linea.rif_ordine.split('_')[0]
            nuovo_rif_ordine = f"{rif_base}_{data_suffisso}"
            
            # Verifico se l'ordine con questa scadenza esiste già
            ordine_esistente = Ordine.objects.filter(
                rif_ordine=nuovo_rif_ordine,
                anno=nuovo_anno,
                serie=nuova_serie,
                appendice=nuova_appendice
            ).first()
            
            if ordine_esistente:
                # L'ordine esiste già, sposto la linea
                ordineCreato = False
                nuovoOrdineNome = f"{ordine_esistente.serie}.{ordine_esistente.rif_ordine}.{ordine_esistente.appendice}-{ordine_esistente.anno}"
            else:
                # Creo un nuovo ordine
                ordine_originale = Ordine.objects.get(
                    rif_ordine=linea.rif_ordine,
                    anno=linea.anno,
                    serie=linea.serie,
                    appendice=linea.appendice
                )
                
                nuovo_ordine = Ordine(
                    rif_ordine=nuovo_rif_ordine,
                    anno=nuovo_anno,
                    serie=nuova_serie,
                    appendice=nuova_appendice,
                    data_scadenza=nuova_scadenza,
                    data_consegna=None,
                    stato='INS',
                    urgenza=ordine_originale.urgenza,
                    tipo=ordine_originale.tipo,
                    location=ordine_originale.location
                )
                nuovo_ordine.save()
                ordineCreato = True
                nuovoOrdineNome = f"{nuovo_ordine.serie}.{nuovo_ordine.rif_ordine}.{nuovo_ordine.appendice}-{nuovo_ordine.anno}"
            
            # Aggiorno i riferimenti della linea esistente
            linea.rif_ordine = nuovo_rif_ordine
            linea.anno = nuovo_anno
            linea.serie = nuova_serie
            linea.appendice = nuova_appendice
        
        # Aggiorno la data di scadenza
        linea.data_scadenza = nuova_scadenza
        
        # Restituisco la linea modificata (non creo una nuova linea)
        return (linea, linea, ordineCreato, nuovoOrdineNome)
    
    # CASO 2: Divisione della riga (quantità minore del totale)
    else:
        # Riduco la quantità della linea originale
        linea.qta = linea.qta - fQta
        oldLinea = linea
        
        # Preparo il nuovo numero di riga
        n_rigaNew = "D" + linea.n_riga if linea.n_riga else "D"
        
        # Riferimento ordine e dettagli per la nuova linea
        nuovo_rif_ordine = linea.rif_ordine
        nuova_appendice = linea.appendice
        nuova_serie = linea.serie
        nuovo_anno = linea.anno
        
        if scadenza_diversa:
            # Creo il nome del nuovo ordine con suffisso della data (formato YYYY-MM-DD)
            data_suffisso = nuova_scadenza.strftime("%Y-%m-%d")
            # Rimuovo eventuale suffisso di data esistente dal rif_ordine
            rif_base = linea.rif_ordine.split('_')[0]
            nuovo_rif_ordine = f"{rif_base}_{data_suffisso}"
            
            # Verifico se l'ordine con questa scadenza esiste già
            ordine_esistente = Ordine.objects.filter(
                rif_ordine=nuovo_rif_ordine,
                anno=nuovo_anno,
                serie=nuova_serie,
                appendice=nuova_appendice
            ).first()
            
            if ordine_esistente:
                # L'ordine esiste già, aggiungo la linea
                ordineCreato = False
                nuovoOrdineNome = f"{ordine_esistente.serie}.{ordine_esistente.rif_ordine}.{ordine_esistente.appendice}-{ordine_esistente.anno}"
            else:
                # Creo un nuovo ordine
                ordine_originale = Ordine.objects.get(
                    rif_ordine=linea.rif_ordine,
                    anno=linea.anno,
                    serie=linea.serie,
                    appendice=linea.appendice
                )
                
                nuovo_ordine = Ordine(
                    rif_ordine=nuovo_rif_ordine,
                    anno=nuovo_anno,
                    serie=nuova_serie,
                    appendice=nuova_appendice,
                    data_scadenza=nuova_scadenza,
                    data_consegna=None,
                    stato='INS',
                    urgenza=ordine_originale.urgenza,
                    tipo=ordine_originale.tipo,
                    location=ordine_originale.location
                )
                nuovo_ordine.save()
                ordineCreato = True
                nuovoOrdineNome = f"{nuovo_ordine.serie}.{nuovo_ordine.rif_ordine}.{nuovo_ordine.appendice}-{nuovo_ordine.anno}"
        
        # Creo la nuova linea
        newLinea = Linea(
            rif_ordine=nuovo_rif_ordine,
            data_scadenza=nuova_scadenza,
            anno=nuovo_anno,
            appendice=nuova_appendice,
            articolo=linea.articolo,
            qta=fQta,
            prezzo_ea=linea.prezzo_ea,
            variante=linea.variante,
            sconto_uni=linea.sconto_uni,
            magazzino=linea.magazzino,
            cliente=linea.cliente,
            serie=nuova_serie,
            n_riga=n_rigaNew
        )
        
        return (oldLinea, newLinea, ordineCreato, nuovoOrdineNome)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwDeleteNote(request):
    rif = request.GET.get('order', None)
    appendice = request.GET.get('appendice', None)
    serie = request.GET.get('serie', None)
    anno = request.GET.get('anno', None)
    notaId = request.GET.get('nota', None)

    ordine = Ordine.objects.get(rif_ordine = rif, appendice = appendice, serie= serie, anno = anno)
    nota = Note.objects.get(id = notaId)

    ordine.note.remove(nota)
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Cancella Nota',
        'action':'deleteNote',
        'ordine': ordine,
        'nota': nota
    }
    return render(request, template_name='Ordini/uxReply.html', context=context)


def nextColor():
    colors = ['#89A6FB', '#BA5C12', '#1A535C ', '#B48B7D', '#2B0504', '#3E2F5B']
    color = colors[nextColor.counter % len(colors)]
    nextColor.counter += 1
    return color

nextColor.counter = 0


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwConsegnaSingolo(request):
    orderID = request.GET.get('order', None)
    o = Ordine.objects.get(id = orderID)

    suffix = f"{o.serie}"

    data = datetime.date.today().strftime("%Y%m%d")
    filename = f"consegna{suffix}-{data}.txt"

    content = ""
    linee = Linea.objects.filter(rif_ordine = o.rif_ordine, anno = o.anno, serie = o.serie, appendice=o.appendice).filter(~Q(annullata=True)).filter(~Q(duplicata=True))
        
    #se ci sono linee da spedire scrivo l'intestazione.
    ordineDaInserire = False
    if o.stato == 'SPP':
        #ordine in evasione parziale, esiste una lina in evasione con bolla non emessa.
        for l in linee: 
            if l.evasione_parziale and not l.emessa_bolla:
                ordineDaInserire = True
                break
    else:
        ordineDaInserire = True
                
    if ordineDaInserire:
        content += f"Riferimento |ordine {o.serie}.{o.rif_ordine}\r\n"
    else:
        pass
    
    for l in linee:
        #evasione parziale, non bloccata, non annullata, non duplicata, non bolla gia emessa
        if ((o.stato == 'SPP' and l.evasione_parziale and not l.emessa_bolla) or o.stato == "SPE") and not l.blocca_linea and not l.duplicata and not l.annullata and not l.emessa_bolla:
            try:
                variante = l.variante.replace("_","")
            except:
                variante = l.variante

            prezzoLinea = l.prezzo_ea

            if variante == "" or variante == None:
                content += f"{l.articolo}||{int(l.qta)}|PZ|{prezzoLinea}\r\n"
            else:
                content += f"{l.articolo}.{variante}||{int(l.qta)}|PZ|{prezzoLinea}\r\n" 

            #inserisco linea in documento di trasporto per fare la generazione del documento tecnico.
            dtLinea = DocumentiTrasporto(rif_ordine = l.rif_ordine, 
                                        anno = l.anno,
                                        appendice = l.appendice,
                                        articolo = l.articolo,
                                        qta = l.qta,
                                        variante = l.variante,
                                        cliente = l.cliente,
                                        serie = l.serie,
                                        n_riga = l.n_riga)
            dtLinea.save()
            
            #se in evasione parziale segnare che la bolla 'e stata creata 
            
            l.emessa_bolla = True
            l.save()

    response = HttpResponse(content, content_type='text/plain')
    response['Content-Disposition'] = 'attachment; filename={0}'.format(filename)
    

    if o.stato == "SPE":
        try:
            o.data_consegna = datetime.date.today()
            o.stato = "CON"
            o.save()
        except:
            o.stato = "CON"
            o.save()
            
    #evasione parziale
    if o.stato == "SPP":
        linee = Linea.objects.filter(rif_ordine = o.rif_ordine, anno = o.anno, serie = o.serie, appendice=o.appendice).filter(~Q(annullata=True)).filter(~Q(duplicata=True))
        close = True
        for l in linee:
            if not l.evasione_parziale:
                close = False
        if close:
            try:
                o.data_consegna = datetime.date.today()
                o.stato = "CON"
                o.save()
            except:
                o.stato = "CON"
                o.save()

    return response

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwImportaOrdiniXML(request):
    """
    View per importare ordini da file XML - Reindirizza alla pagina unificata
    """
    return redirect('CaricaOrdini')

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwOrdiniBoard(request):
    """
    Vista "Agenda Ordini": lavagna con 4 colonne per settimana (Backlog, Settimana Corrente,
    Settimana Prossima, Fra Due Settimane). Filtra automaticamente ordini con stato "INS",
    "LAV" (Lavorazione) e "SPP" (Evasione Parziale).
    """
    from datetime import timedelta

    # Calcola l'inizio della settimana (lunedì)
    oggi = datetime.date.today()
    inizio_settimana_corrente = oggi - timedelta(days=oggi.weekday())  # Lunedì di questa settimana
    fine_settimana_corrente = inizio_settimana_corrente + timedelta(days=6)  # Domenica

    inizio_prossima_settimana = fine_settimana_corrente + timedelta(days=1)  # Lunedì prossima settimana
    fine_prossima_settimana = inizio_prossima_settimana + timedelta(days=6)

    inizio_due_settimane = fine_prossima_settimana + timedelta(days=1)
    fine_due_settimane = inizio_due_settimane + timedelta(days=6)

    # Filtri
    rif_ordine = request.POST.get('ordine', '') or request.GET.get('ordine', '')
    serie = request.POST.get('serie', '') or request.GET.get('serie', '')
    appendice = request.POST.get('appendice', '') or request.GET.get('appendice', '')
    anno = request.POST.get('anno', '') or request.GET.get('anno', '')

    # Inizializza liste vuote
    ordini_backlog = []
    ordini_settimana_corrente = []
    ordini_settimana_prossima = []
    ordini_due_settimane = []

    # Se ci sono filtri, carica gli ordini
    if request.POST or rif_ordine or serie or appendice or anno:
        # Query base: filtra ordini con stato INS, LAV ed SPP
        ordini_query = Ordine.objects.filter(
            Q(stato='INS') | Q(stato='LAV') | Q(stato='SPP')
        ).select_related('location').annotate(
            note_count=Count('note')
        ).order_by('data_scadenza', 'rif_ordine')

        # Applica filtri
        if rif_ordine:
            ordini_query = ordini_query.filter(rif_ordine__icontains=rif_ordine)

        if serie:
            ordini_query = ordini_query.filter(serie__icontains=serie)

        if appendice:
            ordini_query = ordini_query.filter(appendice__icontains=appendice)

        if anno:
            ordini_query = ordini_query.filter(anno__icontains=anno)

        ordini = list(ordini_query)

        # Calcola il numero di pezzi per ciascuna commessa con un'unica query aggregata su Linea
        rif_list = set(o.rif_ordine for o in ordini)
        pezzi_map = {}
        if rif_list:
            qty_rows = Linea.objects.filter(
                rif_ordine__in=rif_list
            ).exclude(annullata=True).exclude(duplicata=True).values(
                'rif_ordine', 'serie', 'appendice', 'anno'
            ).annotate(tot=Sum('qta'))
            for row in qty_rows:
                pezzi_map[(row['rif_ordine'], row['serie'], row['appendice'], row['anno'])] = row['tot'] or 0

        for o in ordini:
            o.numero_pezzi = pezzi_map.get((o.rif_ordine, o.serie, o.appendice, o.anno), 0)

        # Organizza ordini per settimane
        ordini_backlog = [o for o in ordini if o.data_scadenza and o.data_scadenza < inizio_settimana_corrente]
        ordini_settimana_corrente = [o for o in ordini if o.data_scadenza and inizio_settimana_corrente <= o.data_scadenza <= fine_settimana_corrente]
        ordini_settimana_prossima = [o for o in ordini if o.data_scadenza and inizio_prossima_settimana <= o.data_scadenza <= fine_prossima_settimana]
        ordini_due_settimane = [o for o in ordini if o.data_scadenza and inizio_due_settimane <= o.data_scadenza <= fine_due_settimane]

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Agenda Ordini',
        'ordini_backlog': ordini_backlog,
        'ordini_settimana_corrente': ordini_settimana_corrente,
        'ordini_settimana_prossima': ordini_settimana_prossima,
        'ordini_due_settimane': ordini_due_settimane,
        'inizio_settimana_corrente': inizio_settimana_corrente,
        'fine_settimana_corrente': fine_settimana_corrente,
        'inizio_prossima_settimana': inizio_prossima_settimana,
        'fine_prossima_settimana': fine_prossima_settimana,
        'label_settimana_corrente': "{} - {}".format(inizio_settimana_corrente.strftime('%d/%m'), fine_settimana_corrente.strftime('%d/%m')),
        'label_settimana_prossima': "{} - {}".format(inizio_prossima_settimana.strftime('%d/%m'), fine_prossima_settimana.strftime('%d/%m')),
        'anno_corrente': oggi.year,
        'filtri': {
            'ordine': rif_ordine,
            'serie': serie,
            'appendice': appendice,
            'anno': anno,
        }
    }

    return render(request, 'Ordini/tplBoardOrdini.html', context)

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwOrdiniBoardPulsanti(request):
    """
    Vista "Agenda Pulsanti": lavagna a 3 colonne (Scadute, Settimana Corrente, Settimana Prossima)
    con solo le commesse di Appendice T non consegnate e non in spedizione.
    Ogni colonna è divisa in Commesse Grandi (> SOGLIA_PEZZI) e Commesse Piccole (<= SOGLIA_PEZZI),
    ordinate per data di scadenza.
    """
    from datetime import timedelta

    SOGLIA_PEZZI = 60

    oggi = datetime.date.today()
    inizio_settimana_corrente = oggi - timedelta(days=oggi.weekday())  # Lunedì di questa settimana
    fine_settimana_corrente = inizio_settimana_corrente + timedelta(days=6)  # Domenica

    inizio_prossima_settimana = fine_settimana_corrente + timedelta(days=1)
    fine_prossima_settimana = inizio_prossima_settimana + timedelta(days=6)

    # Solo commesse di Appendice T, non consegnate e non in spedizione
    ordini_query = Ordine.objects.filter(
        Q(stato='INS') | Q(stato='LAV') | Q(stato='SPP')
    ).filter(
        appendice__icontains='T'
    ).select_related('location').annotate(
        note_count=Count('note')
    ).order_by('data_scadenza', 'rif_ordine')

    ordini = list(ordini_query)

    # Calcola il numero di pezzi per ciascuna commessa con un'unica query aggregata su Linea
    rif_list = set(o.rif_ordine for o in ordini)
    pezzi_map = {}
    if rif_list:
        qty_rows = Linea.objects.filter(
            rif_ordine__in=rif_list
        ).exclude(annullata=True).exclude(duplicata=True).values(
            'rif_ordine', 'serie', 'appendice', 'anno'
        ).annotate(tot=Sum('qta'))
        for row in qty_rows:
            pezzi_map[(row['rif_ordine'], row['serie'], row['appendice'], row['anno'])] = row['tot'] or 0

    for o in ordini:
        o.numero_pezzi = pezzi_map.get((o.rif_ordine, o.serie, o.appendice, o.anno), 0)

    def ordina(lista):
        return sorted(lista, key=lambda o: (o.data_scadenza is None, o.data_scadenza))

    def dividi_grandi_piccole(lista):
        grandi = ordina([o for o in lista if o.numero_pezzi > SOGLIA_PEZZI])
        piccole = ordina([o for o in lista if o.numero_pezzi <= SOGLIA_PEZZI])
        return grandi, piccole

    scadute = [o for o in ordini if o.data_scadenza and o.data_scadenza < inizio_settimana_corrente]
    settimana_corrente = [o for o in ordini if o.data_scadenza and inizio_settimana_corrente <= o.data_scadenza <= fine_settimana_corrente]
    settimana_prossima = [o for o in ordini if o.data_scadenza and inizio_prossima_settimana <= o.data_scadenza <= fine_prossima_settimana]

    scadute_grandi, scadute_piccole = dividi_grandi_piccole(scadute)
    corrente_grandi, corrente_piccole = dividi_grandi_piccole(settimana_corrente)
    prossima_grandi, prossima_piccole = dividi_grandi_piccole(settimana_prossima)

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Agenda Pulsanti',
        'scadute_grandi': scadute_grandi,
        'scadute_piccole': scadute_piccole,
        'corrente_grandi': corrente_grandi,
        'corrente_piccole': corrente_piccole,
        'prossima_grandi': prossima_grandi,
        'prossima_piccole': prossima_piccole,
        'label_settimana_corrente': "{} - {}".format(inizio_settimana_corrente.strftime('%d/%m'), fine_settimana_corrente.strftime('%d/%m')),
        'label_settimana_prossima': "{} - {}".format(inizio_prossima_settimana.strftime('%d/%m'), fine_prossima_settimana.strftime('%d/%m')),
        'soglia_pezzi': SOGLIA_PEZZI,
    }

    return render(request, 'Ordini/tplBoardOrdiniPulsanti.html', context)
