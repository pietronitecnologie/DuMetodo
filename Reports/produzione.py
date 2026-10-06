import stat
from django.shortcuts import render, redirect
import xlsxwriter
from django.http import HttpResponse, JsonResponse
from datetime import datetime
from django.db.models import Max
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Min, Max, F, ExpressionWrapper, fields, Avg, Subquery, OuterRef, Sum, DurationField, FloatField, Value, Count, Q, Exists
from django.db.models.functions import Extract, ExtractWeek, ExtractYear, ExtractMonth, Cast, Trim, Replace, Coalesce
from django.core.paginator import Paginator
import datetime
from Prod.models import Anagrafica, DocumentiTrasporto, Ordine, Linea, Configuration
from Plan.models import Location
from Tickets.models import Ticket
from Timbratura.models import Timbratura
from Reports.models import ResourcePayrollSettings

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()

@user_passes_test(isGekoAdmin)
@login_required
def vwProduzione(request):

    dtsFrom = request.GET.get('dtSFrom', (datetime.date.today()).strftime("%Y-%m-%d"))
    dtsTo = request.GET.get('dtSTo', (datetime.date.today()+datetime.timedelta(days=14)).strftime("%Y-%m-%d"))

    ordini = Ordine.objects.filter(data_scadenza__range = [dtsFrom, dtsTo]).filter(~Q(stato="ANN")).values_list("rif_ordine", flat=True)
    fResa = float(Configuration.objects.get(chiave="PREZZO_RESA_ORARIA").valore)

    linee = Linea.objects
        
    linee = linee.filter(data_scadenza__range = [dtsFrom, dtsTo], rif_ordine__in = ordini) \
            .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
            .filter(~Q(annullata=True)) \
            .filter(~Q(duplicata=True))
    
    linee = linee.values("rif_ordine","serie", "anno", "appendice", "articolo","variante","data_scadenza", "prezzo_ea", "qta") \
    .annotate(week=ExtractWeek('data_scadenza')) \
    .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
    .annotate(prezzoLinea = F('qta') * F('prezzoFloat')) \
    .annotate(prezzoTotale= Sum('prezzoLinea') ) \
    .annotate(tempo=F('prezzoTotale') / fResa)


    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ListaProduzione.xlsx"
        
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
        ws.write(0,8,"Tempo")
        ws.write(0,9,"Settimana")


        for instance in linee:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,instance['serie'])
            ws.write(row,1,instance['rif_ordine'])
            ws.write(row,2,instance['appendice'])
            ws.write(row,3,instance['anno'])
            ws.write(row,4,instance['articolo'])
            ws.write(row,5,instance['variante'])
            ws.write(row,6,instance['data_scadenza'], format2)
            ws.write(row,7,instance['qta'])
            ws.write(row,8,instance['tempo'])
            ws.write(row,9,instance['week'])
            row = row +1

        
        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Lista Ordini',
        'linee': linee,
        'dtF': dtsFrom,
        'dtT': dtsTo,
        }
  


    return render(request, "Reports/produzione/tplLista.html", context)

@user_passes_test(isGekoAdmin)
@login_required
def vwControlloPrezzi(request):

    # Range date con fallback
    today = datetime.date.today()
    default_from = (today - datetime.timedelta(days=14)).strftime("%Y-%m-%d")
    default_to = today.strftime("%Y-%m-%d")
    dtsFrom = request.GET.get('dtSFrom', default_from)
    dtsTo = request.GET.get('dtSTo', default_to)
    
    # Gestione filtro articoli
    codici_articoli_raw = request.GET.get('articoli', '').strip()
    codici_articoli = []
    if codici_articoli_raw:
        # Split per virgole e a capo, rimuove spazi vuoti e converte in maiuscolo
        codici_raw = codici_articoli_raw.replace('\r', '').replace(',', '\n').split('\n')
        codici_articoli = [codice.strip().upper() for codice in codici_raw if codice.strip()]
        print(f"[DEBUG] Filtro articoli attivo: {len(codici_articoli)} codici - {codici_articoli[:5]}{'...' if len(codici_articoli) > 5 else ''}")
    
    # Gestione filtri prezzi
    prezzo_ddt_min = request.GET.get('prezzo_ddt_min', '').strip()
    prezzo_ddt_max = request.GET.get('prezzo_ddt_max', '').strip()
    prezzo_anag_min = request.GET.get('prezzo_anag_min', '').strip()
    prezzo_anag_max = request.GET.get('prezzo_anag_max', '').strip()
    
    # Gestione filtro numero DDT
    no_ddt_filter = request.GET.get('no_ddt', '').strip()

    # 1. Carica tutti i prezzi Anagrafica in un dizionario
    prezzi_map = dict(
        Anagrafica.objects.values_list('articolo', 'prezzo')
    )
    # 2. Carica tutti i no_ddt in un dizionario
    ddt_map = {
        (d['serie'], d['anno'], d['appendice'], d['rif_ordine'], d['n_riga']): d['no_ddt']
        for d in DocumentiTrasporto.objects.values(
            'serie', 'anno', 'appendice', 'rif_ordine', 'n_riga', 'no_ddt'
        )
    }
    # 3. Filtra le linee di produzione
    linee_query = Linea.objects.filter(
        data_scadenza__range=[dtsFrom, dtsTo],
        emessa_bolla=True
    ).filter(~Q(annullata=True)) \
    .filter(~Q(duplicata=True))
    
    # Applica filtro articoli se specificato (ricerca parziale)
    if codici_articoli:
        # Crea una query OR per ogni codice parziale
        q_filter = Q()
        for codice in codici_articoli:
            q_filter |= Q(articolo__contains=codice)
        linee_query = linee_query.filter(q_filter)
    
    linee_raw = linee_query.values(
        "rif_ordine", "serie", "anno", "appendice",
        "articolo", "variante", "data_scadenza",
        "prezzo_ea", "n_riga", "qta"
    )

    # 4. Annotazioni manuali
    def to_float(prezzo_str):
        try:
            return float(prezzo_str.replace(",", "."))
        except:
            return None

    linee_final = []
    for l in linee_raw:
        prezzo_db = prezzi_map.get(l['articolo'])
        prezzo_l = to_float(l['prezzo_ea'])
        if prezzo_db is not None and prezzo_l != prezzo_db:
            key = (l['serie'], l['anno'], l['appendice'], l['rif_ordine'], l['n_riga'])
            l['no_ddt'] = ddt_map.get(key)
            l['prezzoFloat'] = prezzo_l
            l['prezzoAnagrafica'] = prezzo_db
            l['qta'] = l.get('qta', 0)
            
            # Applica filtri prezzo DDT
            if prezzo_ddt_min and prezzo_l is not None:
                try:
                    if prezzo_l < float(prezzo_ddt_min):
                        continue
                except ValueError:
                    pass
            if prezzo_ddt_max and prezzo_l is not None:
                try:
                    if prezzo_l > float(prezzo_ddt_max):
                        continue
                except ValueError:
                    pass
            
            # Applica filtri prezzo anagrafica
            if prezzo_anag_min and prezzo_db is not None:
                try:
                    if prezzo_db < float(prezzo_anag_min):
                        continue
                except ValueError:
                    pass
            if prezzo_anag_max and prezzo_db is not None:
                try:
                    if prezzo_db > float(prezzo_anag_max):
                        continue
                except ValueError:
                    pass
            
            # Applica filtro numero DDT (ricerca parziale)
            if no_ddt_filter and l['no_ddt']:
                if no_ddt_filter.upper() not in str(l['no_ddt']).upper():
                    continue
            
            linee_final.append(l)


    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ControlloPrezzi.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"Serie")
        ws.write(0,1,"Ordine")
        ws.write(0,2,"Appendice")
        ws.write(0,3,"Anno")
        ws.write(0,4,"Articolo")
        ws.write(0,5,"Variante")
        ws.write(0,6,"Prezzo DMG")
        ws.write(0,7,"Prezzo Anagrafica")
        ws.write(0,8,"No DDT")
        ws.write(0,9,"Quantita")


        for instance in linee_final:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,instance['serie'])
            ws.write(row,1,instance['rif_ordine'])
            ws.write(row,2,instance['appendice'])
            ws.write(row,3,instance['anno'])
            ws.write(row,4,instance['articolo'])
            ws.write(row,5,instance['variante'])
            ws.write(row,6,instance['prezzoFloat'])
            ws.write(row,7,instance['prezzoAnagrafica'])
            ws.write(row,8,instance.get('no_ddt', ''))
            ws.write(row,9,instance['qta'])
            row = row +1

        
        wb.close()
        return response

    # Paginazione - 100 record per pagina
    paginator = Paginator(linee_final, 100)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Controllo Prezzi',
        'linee': page_obj,
        'page_obj': page_obj,
        'dtF': dtsFrom,
        'dtT': dtsTo,
        'codici_articoli': codici_articoli_raw,
        'prezzo_ddt_min': prezzo_ddt_min,
        'prezzo_ddt_max': prezzo_ddt_max,
        'prezzo_anag_min': prezzo_anag_min,
        'prezzo_anag_max': prezzo_anag_max,
        'no_ddt': no_ddt_filter,
        }
  
    return render(request, "Reports/produzione/tplControlloPrezzi.html", context)


@user_passes_test(isGekoAdmin)
@login_required
def vwControlloPrezziOrdiniInseriti(request):

    # Range date con fallback
    today = datetime.date.today()
    default_from = (today - datetime.timedelta(days=14)).strftime("%Y-%m-%d")
    default_to = today.strftime("%Y-%m-%d")
    dtsFrom = request.GET.get('dtSFrom', default_from)
    dtsTo = request.GET.get('dtSTo', default_to)
    
    # Gestione filtro articoli
    codici_articoli_raw = request.GET.get('articoli', '').strip()
    codici_articoli = []
    if codici_articoli_raw:
        # Split per virgole e a capo, rimuove spazi vuoti e converte in maiuscolo
        codici_raw = codici_articoli_raw.replace('\r', '').replace(',', '\n').split('\n')
        codici_articoli = [codice.strip().upper() for codice in codici_raw if codice.strip()]
        print(f"[DEBUG] Filtro articoli attivo (Ordini Inseriti): {len(codici_articoli)} codici - {codici_articoli[:5]}{'...' if len(codici_articoli) > 5 else ''}")
    
    # Gestione filtri prezzi
    prezzo_ddt_min = request.GET.get('prezzo_ddt_min', '').strip()
    prezzo_ddt_max = request.GET.get('prezzo_ddt_max', '').strip()
    prezzo_anag_min = request.GET.get('prezzo_anag_min', '').strip()
    prezzo_anag_max = request.GET.get('prezzo_anag_max', '').strip()
    
    # Gestione filtro numero DDT (non applicabile per ordini inseriti)
    no_ddt_filter = request.GET.get('no_ddt', '').strip()

    prezzi_map = dict(
        Anagrafica.objects.values_list('articolo', 'prezzo')
    )

    ordini = Ordine.objects.filter(
        stato__in=["INS", "LAV", "SPP", "SPE"],
        data_scadenza__range=[dtsFrom, dtsTo]
    ).values_list("rif_ordine", flat=True)

    linee_query = Linea.objects.filter(
        data_scadenza__range=[dtsFrom, dtsTo],
        rif_ordine__in=ordini
    ).filter(~Q(emessa_bolla=True)) \
        .filter(~Q(annullata=True)) \
        .filter(~Q(duplicata=True))
    
    # Applica filtro articoli se specificato (ricerca parziale)
    if codici_articoli:
        # Crea una query OR per ogni codice parziale
        q_filter = Q()
        for codice in codici_articoli:
            q_filter |= Q(articolo__contains=codice)
        linee_query = linee_query.filter(q_filter)
    
    linee_raw = linee_query.values(
        "rif_ordine", "serie", "anno", "appendice",
        "articolo", "variante", "data_scadenza",
        "prezzo_ea", "n_riga", "qta"
    )


    def to_float(prezzo_str):
        try:
            return float(prezzo_str.replace(",", "."))
        except:
            return None

    linee_final = []
    for l in linee_raw:
        prezzo_db = prezzi_map.get(l['articolo'])
        prezzo_l = to_float(l['prezzo_ea'])
        if prezzo_db is not None and prezzo_l != prezzo_db:
            l['prezzoFloat'] = prezzo_l
            l['prezzoAnagrafica'] = prezzo_db
            l['qta'] = l.get('qta', 0)
            
            # Applica filtri prezzo DDT
            if prezzo_ddt_min and prezzo_l is not None:
                try:
                    if prezzo_l < float(prezzo_ddt_min):
                        continue
                except ValueError:
                    pass
            if prezzo_ddt_max and prezzo_l is not None:
                try:
                    if prezzo_l > float(prezzo_ddt_max):
                        continue
                except ValueError:
                    pass
            
            # Applica filtri prezzo anagrafica
            if prezzo_anag_min and prezzo_db is not None:
                try:
                    if prezzo_db < float(prezzo_anag_min):
                        continue
                except ValueError:
                    pass
            if prezzo_anag_max and prezzo_db is not None:
                try:
                    if prezzo_db > float(prezzo_anag_max):
                        continue
                except ValueError:
                    pass
            
            linee_final.append(l)


    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ControlloPrezzi.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"Serie")
        ws.write(0,1,"Ordine")
        ws.write(0,2,"Appendice")
        ws.write(0,3,"Anno")
        ws.write(0,4,"Articolo")
        ws.write(0,5,"Variante")
        ws.write(0,6,"Prezzo DMG")
        ws.write(0,7,"Prezzo Anagrafica")
        ws.write(0,8,"No DDT")
        ws.write(0,9,"Quantita")


        for instance in linee_final:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,instance['serie'])
            ws.write(row,1,instance['rif_ordine'])
            ws.write(row,2,instance['appendice'])
            ws.write(row,3,instance['anno'])
            ws.write(row,4,instance['articolo'])
            ws.write(row,5,instance['variante'])
            ws.write(row,6,instance['prezzoFloat'])
            ws.write(row,7,instance['prezzoAnagrafica'])
            ws.write(row,8,instance.get('no_ddt', ''))
            ws.write(row,9,instance['qta'])
            row = row +1

        
        wb.close()
        return response

    # Paginazione - 100 record per pagina
    paginator = Paginator(linee_final, 100)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Controllo Prezzi',
        'linee': page_obj,
        'page_obj': page_obj,
        'dtF': dtsFrom,
        'dtT': dtsTo,
        'codici_articoli': codici_articoli_raw,
        'prezzo_ddt_min': prezzo_ddt_min,
        'prezzo_ddt_max': prezzo_ddt_max,
        'prezzo_anag_min': prezzo_anag_min,
        'prezzo_anag_max': prezzo_anag_max,
        'no_ddt': no_ddt_filter,
        }

    return render(request, "Reports/produzione/tplControlloPrezzi.html", context)

@user_passes_test(isGekoAdmin)
@login_required
def vwPianificazione(request):
    resa_oraria = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
    fResa = float(resa_oraria.valore)

    dtsFrom = request.GET.get('dtSFrom', (datetime.date.today()-datetime.timedelta(days=30)))
    dtsTo = request.GET.get('dtSTo', (datetime.date.today()+datetime.timedelta(days=30)))
    
    showWeek = request.GET.get('showWeek', False)
    showArticles = request.GET.get('showArticles', False)
    showTotal = request.GET.get('showTotal', False)

    weeks = []
    isocal = {}
    for dt in rangeofdates(dtsFrom, dtsTo):
        w = str(dt.isocalendar()[1])
        if w not in weeks:
            weeks.append(w)
            isocal[w] = dt.isocalendar()
    
    thisWeek = str(datetime.date.today().isocalendar()[1])

    if showWeek:
        linee = []
        startDay = dt.fromisocalendar(isocal[showWeek][0],isocal[showWeek][1],1)
        stopDay = dt.fromisocalendar(isocal[showWeek][0],isocal[showWeek][1],7)

        if showArticles:
            ordini = Ordine.objects.filter(data_scadenza__range = [startDay, stopDay]) \
            .filter(~Q(appendice='0')) \
            .filter(~Q(stato = "CON")) \
            .filter(~Q(stato = "ANN")) \
            .filter(~Q(stato="SPE")).filter(~Q(stato="SPP")) \
            .values_list("rif_ordine", flat=True)

            anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")

            linee = Linea.objects.filter(data_scadenza__range = [startDay, stopDay], rif_ordine__in = ordini) \
                .filter(~Q(annullata=True)) \
                .filter(~Q(duplicata=True)) \
                .filter(~Q(emessa_bolla=True)) \
                .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
                .values("rif_ordine","serie", "anno", "appendice", "articolo","variante","data_scadenza", "prezzo_ea", "qta") \
                .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
                .annotate(prezzoLinea= F('qta') * F('prezzoFloat') ) \
                .annotate(location = Subquery(anag)) \
                .values('location', 'articolo', 'variante') \
                .annotate(sumPrezzo= Sum('prezzoLinea')) \
                .annotate(sumQta = Sum('qta') ) \
                .annotate(tempo = F('sumPrezzo')/fResa) 
    
        if showTotal:
            ordini = Ordine.objects.filter(data_scadenza__range = [startDay, stopDay]) \
            .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
            .filter(~Q(appendice='0')) \
            .filter(~Q(stato = "CON")) \
            .filter(~Q(stato = "ANN")) \
            .filter(~Q(stato="SPE")).filter(~Q(stato="SPP")) \
            .values_list("rif_ordine", flat=True)

            anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")
                
                
            linee = Linea.objects.filter(data_scadenza__range = [startDay, stopDay], rif_ordine__in = ordini) \
                .filter(~Q(annullata=True)) \
                .filter(~Q(duplicata=True)) \
                .filter(~Q(emessa_bolla=True)) \
                .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
                .values("rif_ordine","serie", "anno", "appendice", "articolo","variante","data_scadenza", "prezzo_ea") \
                .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
                .annotate(prezzoLinea= F('qta') * F('prezzoFloat') ) \
                .annotate(location = Subquery(anag)) \
                .values('location') \
                .annotate(sumPrezzo= Sum('prezzoLinea')) \
                .annotate(tempo = F('sumPrezzo')/fResa)         


        #DOWNLOAD REPORT
        if request.GET.get("export"):

            # create the HttpResponse object ...
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = "attachment; filename=Pianificazione.xlsx"
            
            wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
            ws = wb.add_worksheet()

            row = 1
            ws.write(0,0,"Articolo")
            ws.write(0,1,"Variante")
            ws.write(0,2,"Quantita")
            ws.write(0,3,"Prezzo")
            ws.write(0,4,"Tempo")
            ws.write(0,5,"Area")

            for instance in linee:
                format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
                try:
                    ws.write(row,0,instance['articolo'])
                except:
                    pass
                try:
                    ws.write(row,1,instance['variante'])
                except:
                    pass
                try:
                    ws.write(row,2,instance['qta'])
                except:
                    pass
                try:
                    ws.write(row,3,instance['sumPrezzo'])
                except:
                    pass
                try:
                    ws.write(row,4,instance['tempo'])
                except:
                    pass
                try:
                    ws.write(row,5,instance['location'])
                except:
                    pass
                row = row +1

            
            wb.close()
            return response
    else:
        linee = []
        startDay = 0
        stopDay = 0

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Pianificazione Lavoro',
        'linee': linee,
        'dtF': dtsFrom.strftime("%Y-%m-%d"),
        'dtT': dtsTo.strftime("%Y-%m-%d"),
        'startDay': startDay,
        'stopDay': stopDay,
        'thisWeek': thisWeek,
        'weeks': weeks,
        'showWeek': showWeek,
        'showTotal': showTotal,
        'showArticles': showArticles,
        'resaOraria': resa_oraria.valore
        }
  

    if showWeek and showArticles:
        return render(request, "Reports/produzione/uxShowArticles.html", context)
    elif showWeek and showTotal:
        return render(request, "Reports/produzione/uxShowTotal.html", context)
    elif showWeek:
        return render(request, "Reports/produzione/uxShowWeek.html", context)
    else:
        return render(request, "Reports/produzione/tplPianificazione.html", context)

def rangeofdates(startdate, enddate):
    for n in range(int ((enddate - startdate).days)+1):
        yield startdate + datetime.timedelta(n)

@user_passes_test(isGekoAdmin)
@login_required
def vwAnagrafica(request):
    if request.method == "POST":
        import json
        data = json.loads(request.body)
        articolo = data.get('articolo')
        prezzo_ricalcolato = data.get('prezzo_ricalcolato')
        data_prezzo = data.get('data_prezzo')
        # Aggiorna l'anagrafica corrispondente
        try:
            a = Anagrafica.objects.get(articolo=articolo)
            a.prezzo_ricalcolato = prezzo_ricalcolato
            a.data_prezzo = data_prezzo
            a.save()
            return HttpResponse('{"status": "ok"}', content_type="application/json")
        except Anagrafica.DoesNotExist:
            return HttpResponse('{"status": "error", "msg": "Articolo non trovato"}', content_type="application/json", status=404)

    # Filtro per codici nuovi
    solo_nuovi = request.GET.get('solo_nuovi', False)
    # Filtro per prezzo ricalcolato non vuoto
    solo_con_prezzo_ricalcolato = request.GET.get('solo_con_prezzo_ricalcolato', False)
    # Ricerca per articolo e reparto
    search_query = request.GET.get('search', '').strip()
    
    anagrafiche = Anagrafica.objects.all()
    
    if solo_nuovi:
        # Filtra solo articoli senza prezzo ricalcolato o data prezzo
        anagrafiche = anagrafiche.filter(
            Q(nuovo_articolo=True) 
        )
    
    if solo_con_prezzo_ricalcolato:
        # Filtra solo articoli con prezzo ricalcolato non nullo e maggiore di zero
        anagrafiche = anagrafiche.filter(
            prezzo_ricalcolato__isnull=False,
            prezzo_ricalcolato__gt=0
        )
        print(f"[DEBUG] Filtro prezzo ricalcolato attivo - Query: {anagrafiche.query}")
    
    if search_query:
        # Ricerca per articolo o reparto (location)
        anagrafiche = anagrafiche.filter(
            Q(articolo__icontains=search_query) | 
            Q(location__area__icontains=search_query)
        )
    
    # Export to Excel
    if request.GET.get("export"):
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=Anagrafica.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        # Header row
        ws.write(0, 0, "Articolo")
        ws.write(0, 1, "Reparto")
        ws.write(0, 2, "Descrizione")
        ws.write(0, 3, "Prezzo")
        ws.write(0, 4, "Unità")
        ws.write(0, 5, "Prezzo Ricalcolato")
        ws.write(0, 6, "Data Prezzo")

        # Data rows
        row = 1
        for anagrafica in anagrafiche:
            ws.write(row, 0, anagrafica.articolo or "")
            ws.write(row, 1, str(anagrafica.location) if anagrafica.location else "")
            ws.write(row, 2, anagrafica.description or "")
            ws.write(row, 3, anagrafica.prezzo or 0)
            ws.write(row, 4, anagrafica.um or "")
            ws.write(row, 5, anagrafica.prezzo_ricalcolato or 0)
            ws.write(row, 6, anagrafica.data_prezzo.strftime("%d/%m/%Y") if anagrafica.data_prezzo else "")
            row += 1

        wb.close()
        return response
    
    # Paginazione - 100 record per pagina
    paginator = Paginator(anagrafiche, 100)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
        
    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Anagrafica',
        'search_query': search_query,
        'anagrafiche': page_obj,
        'page_obj': page_obj,
        'solo_nuovi': solo_nuovi,
        'solo_con_prezzo_ricalcolato': solo_con_prezzo_ricalcolato,
    }
    return render(request, "Reports/produzione/anagrafica.html", context)


@user_passes_test(isGekoAdmin)
@login_required
def vwStoricoPrezziArticolo(request):
    articolo = request.GET.get('articolo', None)
    show_changed = request.GET.get('show_changed', None)
    dtFrom = request.GET.get('dtFrom', (datetime.date.today() - datetime.timedelta(days=30)).strftime("%Y-%m-%d"))
    dtTo = request.GET.get('dtTo', datetime.date.today().strftime("%Y-%m-%d"))
    
    anagrafiche = Anagrafica.objects.all()
    storico = []
    articoli_cambiati = []
    
    if show_changed:
        # Trova articoli con cambi prezzo nel periodo
        from django.db.models import Count, Min, Max
        
        # Query per trovare articoli con prezzi diversi nel periodo
        linee_periodo = Linea.objects.filter(
            data_scadenza__range=[dtFrom, dtTo]
        ).exclude(prezzo_ea__isnull=True).exclude(prezzo_ea='')
        
        # Raggruppa per articolo e conta i prezzi distinti
        articoli_con_cambi = linee_periodo.values('articolo').annotate(
            prezzi_diversi=Count('prezzo_ea', distinct=True)
        ).filter(prezzi_diversi__gt=1)
        
        for ac in articoli_con_cambi:
            # Per ogni articolo, trova i cambi di prezzo
            linee_articolo = linee_periodo.filter(articolo=ac['articolo']).order_by('data_scadenza')
            
            cambi = []
            prezzo_precedente = None
            
            for linea in linee_articolo:
                if prezzo_precedente is not None and prezzo_precedente != linea.prezzo_ea:
                    # Converti i prezzi in float per il calcolo della percentuale
                    try:
                        prezzo_prima_str = str(prezzo_precedente) if prezzo_precedente else "0"
                        prezzo_dopo_str = str(linea.prezzo_ea) if linea.prezzo_ea else "0"
                        
                        prezzo_prima_float = float(prezzo_prima_str.replace(",", "."))
                        prezzo_dopo_float = float(prezzo_dopo_str.replace(",", "."))
                        
                        # Calcola la differenza percentuale
                        if prezzo_prima_float > 0:
                            diff_percentuale = abs(prezzo_dopo_float - prezzo_prima_float) / prezzo_prima_float * 100
                            
                            # Mostra solo se la differenza è superiore al 5%
                            if diff_percentuale > 5:
                                cambi.append({
                                    'data_cambio': linea.data_scadenza,
                                    'prezzo_prima': prezzo_precedente,
                                    'prezzo_dopo': linea.prezzo_ea,
                                    'diff_percentuale': round(diff_percentuale, 2)
                                })
                    except (ValueError, AttributeError):
                        # Se non riesco a convertire i prezzi, ignoro il cambio
                        pass
                prezzo_precedente = linea.prezzo_ea
            
            if cambi:  # Solo se ci sono effettivamente cambi
                try:
                    anagrafica = Anagrafica.objects.get(articolo=ac['articolo'])
                    description = anagrafica.description or ''
                    prezzo_anagrafica = anagrafica.prezzo
                except Anagrafica.DoesNotExist:
                    description = 'N/A'
                    prezzo_anagrafica = 'N/A'
                
                articoli_cambiati.append({
                    'articolo': ac['articolo'],
                    'description': description,
                    'prezzo_anagrafica': prezzo_anagrafica,
                    'cambi': cambi
                })
    
    if articolo:
        # Prendi tutte le linee per l'articolo ordinando per data_scadenza
        linee = Linea.objects.filter(articolo=articolo)
        if dtFrom and dtTo:
            linee = linee.filter(data_scadenza__range=[dtFrom, dtTo])
        linee = linee.order_by('data_scadenza')
        
        for l in linee:
            storico.append({
                'ordine': f"{l.serie}.{l.rif_ordine}.{l.appendice}-{l.anno}",
                'data_scadenza': l.data_scadenza,
                'prezzo_ea': l.prezzo_ea,
                'variante': l.variante,
                'qta': l.qta,
            })
    
    # Paginazione per storico prezzi
    page_storico = request.GET.get('page_storico', 1)
    paginator_storico = Paginator(storico, 100)
    page_obj_storico = paginator_storico.get_page(page_storico)
    
    # Paginazione per articoli cambiati
    page_cambiati = request.GET.get('page_cambiati', 1)
    paginator_cambiati = Paginator(articoli_cambiati, 100)
    page_obj_cambiati = paginator_cambiati.get_page(page_cambiati)
    
    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle': f'Storico Prezzi Articolo {articolo}' if articolo else 'Storico Prezzi Articolo',
        'articolo': articolo,
        'anagrafiche': anagrafiche,
        'storico': storico,
        'page_obj_storico': page_obj_storico,
        'page_obj_cambiati': page_obj_cambiati,
        'show_changed': show_changed,
        'articoli_cambiati': articoli_cambiati,
        'dtFrom': dtFrom,
        'dtTo': dtTo,
    }
    return render(request, "Reports/produzione/storico_prezzi_articolo.html", context)

@user_passes_test(isGekoAdmin)
@login_required
def vwAnalisiDDT(request):
    # Range date con fallback
    today = datetime.date.today()
    default_from = (today - datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    default_to = today.strftime("%Y-%m-%d")
    dtsFrom = request.GET.get('dtSFrom', default_from)
    dtsTo = request.GET.get('dtSTo', default_to)
    
    # Filtri per tutti i campi
    no_ddt = request.GET.get('no_ddt', '').strip()
    rif_ordine = request.GET.get('rif_ordine', '').strip()
    serie = request.GET.get('serie', '').strip()
    anno = request.GET.get('anno', '').strip()
    appendice = request.GET.get('appendice', '').strip()
    articolo = request.GET.get('articolo', '').strip()
    variante = request.GET.get('variante', '').strip()
    cliente = request.GET.get('cliente', '').strip()
    n_riga = request.GET.get('n_riga', '').strip()
    inviato = request.GET.get('inviato', '')
    
    # Query base per i Documenti di Trasporto
    ddt = DocumentiTrasporto.objects.filter(
        data_ddt__range=[dtsFrom, dtsTo]
    )
    
    # Applica filtri se specificati
    if no_ddt:
        ddt = ddt.filter(no_ddt__icontains=no_ddt)
    if rif_ordine:
        ddt = ddt.filter(rif_ordine__icontains=rif_ordine)
    if serie:
        ddt = ddt.filter(serie__icontains=serie)
    if anno:
        ddt = ddt.filter(anno__icontains=anno)
    if appendice:
        ddt = ddt.filter(appendice__icontains=appendice)
    if articolo:
        ddt = ddt.filter(articolo__icontains=articolo)
    if variante:
        ddt = ddt.filter(variante__icontains=variante)
    if cliente:
        ddt = ddt.filter(cliente__icontains=cliente)
    if n_riga:
        ddt = ddt.filter(n_riga__icontains=n_riga)
    if inviato:
        if inviato == 'si':
            ddt = ddt.filter(inviato=True)
        elif inviato == 'no':
            ddt = ddt.filter(inviato=False)
    
    ddt = ddt.values(
        "no_ddt", "data_ddt", "data_inserimento", "serie", "anno", 
        "appendice", "rif_ordine", "n_riga", "qta",
        "articolo", "variante", "cliente", "inviato"
    ).order_by('-data_ddt')

    if request.GET.get("export"):
        # Export to Excel
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=AnalisiDDT.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"No DDT")
        ws.write(0,1,"Data DDT")
        ws.write(0,2,"Data Inserimento")
        ws.write(0,3,"Serie")
        ws.write(0,4,"Ordine")
        ws.write(0,5,"Appendice")
        ws.write(0,6,"Anno")
        ws.write(0,7,"N. Riga")
        ws.write(0,8,"Articolo")
        ws.write(0,9,"Variante")
        ws.write(0,10,"Quantita")
        ws.write(0,11,"Cliente")
        ws.write(0,12,"Inviato DMG")

        for instance in ddt:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,instance['no_ddt'] or '')
            ws.write(row,1,instance['data_ddt'], format2)
            ws.write(row,2,instance['data_inserimento'], format2)
            ws.write(row,3,instance['serie'] or '')
            ws.write(row,4,instance['rif_ordine'] or '')
            ws.write(row,5,instance['appendice'] or '')
            ws.write(row,6,instance['anno'] or '')
            ws.write(row,7,instance['n_riga'] or '')
            ws.write(row,8,instance['articolo'] or '')
            ws.write(row,9,instance['variante'] or '')
            ws.write(row,10,instance['qta'])
            ws.write(row,11,instance['cliente'] or '')
            ws.write(row,12,'Sì' if instance['inviato'] else 'No')
            row = row + 1

        wb.close()
        return response

    # Paginazione - 100 record per pagina
    paginator = Paginator(ddt, 100)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Analisi DDT',
        'page_obj': page_obj,
        'ddt': page_obj,
        'dtF': dtsFrom,
        'dtT': dtsTo,
        'no_ddt': no_ddt,
        'rif_ordine': rif_ordine,
        'serie': serie,
        'anno': anno,
        'appendice': appendice,
        'articolo': articolo,
        'variante': variante,
        'cliente': cliente,
        'n_riga': n_riga,
        'inviato': inviato,
    }

    return render(request, "Reports/produzione/tplAnalisiDDT.html", context)

@user_passes_test(isGekoAdmin)
@login_required
def vwLineeOrdine(request):
    # Range date con fallback
    today = datetime.date.today()
    default_from = (today - datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    default_to = today.strftime("%Y-%m-%d")
    dtFrom = request.GET.get('dtFrom', default_from)
    dtTo = request.GET.get('dtTo', default_to)
    
    # Filtri per tutti i campi
    rif_ordine = request.GET.get('rif_ordine', '').strip()
    serie = request.GET.get('serie', '').strip()
    anno = request.GET.get('anno', '').strip()
    appendice = request.GET.get('appendice', '').strip()
    articolo = request.GET.get('articolo', '').strip()
    variante = request.GET.get('variante', '').strip()
    cliente = request.GET.get('cliente', '').strip()
    n_riga = request.GET.get('n_riga', '').strip()
    magazzino = request.GET.get('magazzino', '').strip()
    emessa_bolla = request.GET.get('emessa_bolla', '')
    annullata = request.GET.get('annullata', '')
    blocca_linea = request.GET.get('blocca_linea', '')
    scorporato = request.GET.get('scorporato', '')

    # Query base per le Linee
    linee = Linea.objects.filter(
        data_scadenza__range=[dtFrom, dtTo]
    )
    
    # Applica filtri se specificati
    if rif_ordine:
        linee = linee.filter(rif_ordine__icontains=rif_ordine)
    if serie:
        linee = linee.filter(serie__icontains=serie)
    if anno:
        linee = linee.filter(anno__icontains=anno)
    if appendice:
        linee = linee.filter(appendice__icontains=appendice)
    if articolo:
        linee = linee.filter(articolo__icontains=articolo)
    if variante:
        linee = linee.filter(variante__icontains=variante)
    if cliente:
        linee = linee.filter(cliente__icontains=cliente)
    if n_riga:
        linee = linee.filter(n_riga__icontains=n_riga)
    if magazzino:
        linee = linee.filter(magazzino__icontains=magazzino)
    if emessa_bolla:
        if emessa_bolla == 'si':
            linee = linee.filter(emessa_bolla=True)
        elif emessa_bolla == 'no':
            linee = linee.filter(emessa_bolla=False)
    if annullata:
        if annullata == 'si':
            linee = linee.filter(annullata=True)
        elif annullata == 'no':
            linee = linee.filter(annullata=False)
    if blocca_linea:
        if blocca_linea == 'si':
            linee = linee.filter(blocca_linea=True)
        elif blocca_linea == 'no':
            linee = linee.filter(blocca_linea=False)
    if scorporato:
        if scorporato == 'si':
            linee = linee.filter(scorporato=True)
        elif scorporato == 'no':
            linee = linee.filter(scorporato=False)

    linee = linee.values(
        "id", "data_scadenza", "data_inserimento", "data_consegna",
        "serie", "anno", "appendice", "rif_ordine", "n_riga",
        "articolo", "variante", "qta", "prezzo_ea", "cliente",
        "magazzino", "emessa_bolla", "annullata", "blocca_linea", "scorporato"
    ).order_by('-data_scadenza')

    if request.GET.get("export"):
        # Export to Excel
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=LineeOrdine.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"Ordine")
        ws.write(0,1,"Data Scadenza")
        ws.write(0,2,"Data Inserimento")
        ws.write(0,3,"Data Consegna")
        ws.write(0,4,"N. Riga")
        ws.write(0,5,"Articolo")
        ws.write(0,6,"Variante")
        ws.write(0,7,"Quantita")
        ws.write(0,8,"Prezzo")
        ws.write(0,9,"Importo")
        ws.write(0,10,"Cliente")
        ws.write(0,11,"Magazzino")
        ws.write(0,12,"Bolla Emessa")
        ws.write(0,13,"Annullata")
        ws.write(0,14,"Bloccata")
        ws.write(0,15,"Scorporata")

        for instance in linee:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            format_prezzo = wb.add_format({'num_format': '0.00'})
            ordine = f"{instance['serie']}.{instance['rif_ordine']}.{instance['appendice']}-{instance['anno']}"
            ws.write(row,0, ordine)
            ws.write(row,1, instance['data_scadenza'], format2)
            ws.write(row,2, instance['data_inserimento'], format2)
            ws.write(row,3, instance['data_consegna'], format2)
            ws.write(row,4, instance['n_riga'] or '')
            ws.write(row,5, instance['articolo'] or '')
            ws.write(row,6, instance['variante'] or '')
            ws.write(row,7, instance['qta'])
            prezzo_value = float(str(instance['prezzo_ea']).replace(',', '.')) if instance['prezzo_ea'] else 0
            ws.write_number(row,8, prezzo_value, format_prezzo)
            importo_value = prezzo_value * instance['qta']
            ws.write_number(row,9, importo_value, format_prezzo)
            ws.write(row,10, instance['cliente'] or '')
            ws.write(row,11, instance['magazzino'] or '')
            ws.write(row,12, 'Sì' if instance['emessa_bolla'] else 'No')
            ws.write(row,13, 'Sì' if instance['annullata'] else 'No')
            ws.write(row,14, 'Sì' if instance['blocca_linea'] else 'No')
            ws.write(row,15, 'Sì' if instance['scorporato'] else 'No')
            row = row + 1

        wb.close()
        return response

    # Paginazione - 100 record per pagina
    paginator = Paginator(linee, 100)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    # Calcola l'importo per ogni linea
    for linea in page_obj:
        prezzo_value = float(str(linea['prezzo_ea']).replace(',', '.')) if linea['prezzo_ea'] else 0
        linea['importo'] = prezzo_value * linea['qta']

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Linee Ordine',
        'page_obj': page_obj,
        'linee': page_obj,
        'dtFrom': dtFrom,
        'dtTo': dtTo,
        'rif_ordine': rif_ordine,
        'serie': serie,
        'anno': anno,
        'appendice': appendice,
        'articolo': articolo,
        'variante': variante,
        'cliente': cliente,
        'n_riga': n_riga,
        'magazzino': magazzino,
        'emessa_bolla': emessa_bolla,
        'annullata': annullata,
        'blocca_linea': blocca_linea,
        'scorporato': scorporato,
    }

    return render(request, "Reports/produzione/tplLineeOrdine.html", context)

MESI_RIEPILOGO = ['Gen', 'Feb', 'Mar', 'Apr', 'Mag', 'Giu', 'Lug', 'Ago', 'Set', 'Ott', 'Nov', 'Dic']


def _parse_prezzo(valore):
    try:
        return float(str(valore).replace(',', '.').strip())
    except (TypeError, ValueError):
        return None


def _build_riepilogo_mensile_fatturazione(anno):
    """
    Riepilogo mensile dell'anno: ritorna una lista di righe, ognuna con 12 valori (gen-dic) e il totale.
    - ticket: numero di ticket inseriti nel mese
    Tutte le voci su linee consegnate nel mese (data_consegna) con emessa_bolla, non annullate né duplicate:
    - articoli T: somma delle quantità delle linee con appendice T (T1, T2 incluse)
    - valore R: qta * prezzo delle linee con appendice R (R1, R2 incluse)
    - bolle: qta * prezzo di tutte le linee in bolla del mese
    - valore da scorporare: qta * prezzo delle linee scorporate consegnate nel mese (indipendentemente dalla bolla)
    - ore risorse pagate ad ore: ore timbrate nel mese dalle risorse con percentuale oraria inferiore a 100, al netto della mensa
    - conguaglio: somma di qta * (prezzo anagrafica - prezzo linea) sulle linee in bolla (emessa_bolla) per data scadenza, come nell'export Controllo Prezzi
    """
    tickets = [0] * 12
    for row in (
        Ticket.objects.filter(data_inserimento__year=anno)
        .annotate(mese=ExtractMonth('data_inserimento'))
        .values('mese')
        .annotate(n=Count('id'))
    ):
        tickets[row['mese'] - 1] = row['n']

    articoli_t = [0.0] * 12
    valore_r = [0.0] * 12
    valore_bolle = [0.0] * 12
    valore_scorporo = [0.0] * 12
    linee_consegnate = (
        Linea.objects.filter(data_consegna__year=anno)
        .exclude(annullata=True)
        .exclude(duplicata=True)
        .values('data_consegna', 'appendice', 'qta', 'prezzo_ea', 'emessa_bolla', 'scorporato')
    )
    for linea in linee_consegnate:
        idx = linea['data_consegna'].month - 1
        qta = linea['qta'] or 0
        prezzo = _parse_prezzo(linea['prezzo_ea']) or 0
        if linea['scorporato']:
            valore_scorporo[idx] += prezzo * qta
        if not linea['emessa_bolla']:
            continue
        appendice = (linea['appendice'] or '').upper()
        valore_bolle[idx] += prezzo * qta
        if 'T' in appendice:
            articoli_t[idx] += qta
        if 'R' in appendice:
            valore_r[idx] += prezzo * qta

    prezzi_anagrafica = dict(Anagrafica.objects.values_list('articolo', 'prezzo'))

    conguaglio = [0.0] * 12
    linee_in_bolla = (
        Linea.objects.filter(emessa_bolla=True, data_scadenza__year=anno)
        .exclude(annullata=True)
        .exclude(duplicata=True)
        .values('data_scadenza', 'articolo', 'qta', 'prezzo_ea')
    )
    for linea in linee_in_bolla:
        prezzo_linea = _parse_prezzo(linea['prezzo_ea'])
        prezzo_anag = prezzi_anagrafica.get(linea['articolo'])
        if prezzo_linea is None or prezzo_anag is None or prezzo_linea == prezzo_anag:
            continue
        idx = linea['data_scadenza'].month - 1
        conguaglio[idx] += (linea['qta'] or 0) * (prezzo_anag - prezzo_linea)

    risorse_ad_ore = ResourcePayrollSettings.objects.filter(percentuale_oraria__lt=100).values_list('resource_id', flat=True)
    ore_pagate_ad_ore = [0.0] * 12
    timbrature_ad_ore = Timbratura.objects.filter(
        resource_id__in=risorse_ad_ore, date__year=anno, duration__isnull=False
    ).annotate(mese=ExtractMonth('date'))
    for row in timbrature_ad_ore.values('mese').annotate(totale=Sum('duration')):
        ore_pagate_ad_ore[row['mese'] - 1] += row['totale'].total_seconds() / 3600
    for row in timbrature_ad_ore.filter(location__area='Mensa').values('mese').annotate(totale=Sum('duration')):
        ore_pagate_ad_ore[row['mese'] - 1] -= row['totale'].total_seconds() / 3600

    righe = [
        ('Fatturato Netto', valore_bolle, 2),
        ('Numero Articoli T', articoli_t, 0),
        ('Valore Commesse R', valore_r, 2),
        ('Numero Ticket', [float(v) for v in tickets], 0),
        ('Conguaglio Bolle', conguaglio, 2),
        ('Ore Risorse', ore_pagate_ad_ore, 2),
        ('Valore da Scorporare', valore_scorporo, 2),
    ]

    return [
        {
            'label': label,
            'valori': valori,
            'totale': sum(valori),
            'decimali': decimali,
        }
        for label, valori, decimali in righe
    ]


@user_passes_test(isGekoAdmin)
@login_required
def vwDatiFatturazione(request):
    today = datetime.date.today()
    start_of_year = datetime.date(today.year, 1, 1)

    dtc_from_raw = request.GET.get('dtCFrom')
    dtc_to_raw = request.GET.get('dtCTo')
    anno_raw = request.GET.get('anno')

    try:
        period_from = datetime.date.fromisoformat(dtc_from_raw) if dtc_from_raw else start_of_year
    except (TypeError, ValueError):
        period_from = start_of_year

    try:
        period_to = datetime.date.fromisoformat(dtc_to_raw) if dtc_to_raw else today
    except (TypeError, ValueError):
        period_to = today

    if period_from > period_to:
        period_from, period_to = period_to, period_from

    try:
        anno_riferimento = int(anno_raw) if anno_raw else today.year
    except (TypeError, ValueError):
        anno_riferimento = today.year

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle': 'Dati Fatturazione',
        'period_from': period_from,
        'period_to': period_to,
        'anno_riferimento': anno_riferimento,
        'mesi_riepilogo': MESI_RIEPILOGO,
        'riepilogo_mensile': _build_riepilogo_mensile_fatturazione(anno_riferimento),
    }

    return render(request, "Reports/produzione/tplDatiFatturazione.html", context)

@user_passes_test(isGekoAdmin)
@login_required
def exportTimbratureFatturazione(request):
    from Timbratura.models import Timbratura

    today = datetime.date.today()
    anno_raw = request.GET.get('anno')
    dtc_from_raw = request.GET.get('dtCFrom')
    dtc_to_raw = request.GET.get('dtCTo')
    
    try:
        anno_riferimento = int(anno_raw) if anno_raw else today.year
    except (TypeError, ValueError):
        anno_riferimento = today.year
    
    # Usa il periodo selezionato se disponibile, altrimenti l'intero anno
    try:
        dt_start_date = datetime.date.fromisoformat(dtc_from_raw) if dtc_from_raw else datetime.date(anno_riferimento, 1, 1)
    except (TypeError, ValueError):
        dt_start_date = datetime.date(anno_riferimento, 1, 1)
    
    try:
        dt_end_date = datetime.date.fromisoformat(dtc_to_raw) if dtc_to_raw else datetime.date(anno_riferimento, 12, 31)
    except (TypeError, ValueError):
        dt_end_date = datetime.date(anno_riferimento, 12, 31)
    
    dt_start = datetime.datetime.combine(dt_start_date, datetime.time.min)
    dt_end = datetime.datetime.combine(dt_end_date, datetime.time.max)

    subquery = (
        Timbratura.objects
        .filter(resource=OuterRef('resource'))
        .filter(location__area='Mensa')
        .filter(date__date=OuterRef('date__date'))
        .values('resource')
        .annotate(score=Sum('duration'))
        .values('score')
    )

    timbrature_inout = (
        Timbratura.objects
        .filter(date__range=[dt_start, dt_end])
        .values('resource', 'date__date', 'resource__name', 'resource__lastname', 'resource__code')
        .annotate(
            first_timbratura=ExpressionWrapper(Min('date'), output_field=fields.DateTimeField()),
            last_timbratura=ExpressionWrapper(Max('date'), output_field=fields.DateTimeField()),
            time_difference=ExpressionWrapper(F('last_timbratura') - F('first_timbratura'), output_field=fields.DurationField()),
            time_mensa=Subquery(subquery)
        )
        .order_by('date__date')
    )

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=Timbrture.xlsx'

    wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
    ws = wb.add_worksheet('Timbrature')

    date_format = wb.add_format({'num_format': 'dd/mm/yyyy'})
    datetime_format = wb.add_format({'num_format': 'dd/mm/yyyy hh:mm:ss'})
    duration_format = wb.add_format({'num_format': 'hh:mm:ss'})

    headers = [
        'Nome',
        'Cognome',
        'Codice',
        'Data',
        'Prima Timbratura',
        'Ultima Timbratura',
        'Ore Totali',
        'Ore in Mensa',
    ]

    for col, header in enumerate(headers):
        ws.write(0, col, header)

    row = 1
    for timbratura in timbrature_inout:
        ws.write(row, 0, timbratura.get('resource__name', ''))
        ws.write(row, 1, timbratura.get('resource__lastname', ''))
        ws.write(row, 2, timbratura.get('resource__code', ''))

        date_val = timbratura.get('date__date')
        if date_val:
            ws.write_datetime(row, 3, datetime.datetime.combine(date_val, datetime.time.min), date_format)
        else:
            ws.write(row, 3, '')

        first_t = timbratura.get('first_timbratura')
        if first_t:
            ws.write_datetime(row, 4, first_t, datetime_format)
        else:
            ws.write(row, 4, '')

        last_t = timbratura.get('last_timbratura')
        if last_t:
            ws.write_datetime(row, 5, last_t, datetime_format)
        else:
            ws.write(row, 5, '')

        time_diff = timbratura.get('time_difference')
        if time_diff:
            ws.write(row, 6, time_diff, duration_format)
        else:
            ws.write(row, 6, '')

        time_mensa = timbratura.get('time_mensa')
        if time_mensa:
            ws.write(row, 7, time_mensa, duration_format)
        else:
            ws.write(row, 7, '')

        row += 1

    wb.close()
    return response

@user_passes_test(isGekoAdmin)
@login_required
def exportOrdiniFatturazione(request):
    today = datetime.date.today()
    start_of_year = datetime.date(today.year, 1, 1)

    dtc_from_raw = request.GET.get('dtCFrom')
    dtc_to_raw = request.GET.get('dtCTo')

    try:
        dtc_from = datetime.date.fromisoformat(dtc_from_raw) if dtc_from_raw else start_of_year
    except (TypeError, ValueError):
        dtc_from = start_of_year

    try:
        dtc_to = datetime.date.fromisoformat(dtc_to_raw) if dtc_to_raw else today
    except (TypeError, ValueError):
        dtc_to = today

    if dtc_from > dtc_to:
        dtc_from, dtc_to = dtc_to, dtc_from

    # Regola business: valore calcolato solo sulle linee consegnate nel periodo,
    # escludendo annullate e duplicate, indipendentemente dallo stato ordine.
    linee_consegnate = (
        Linea.objects
        .filter(data_consegna__range=[dtc_from, dtc_to])
        .exclude(annullata=True)
        .exclude(duplicata=True)
        .annotate(prezzo_float=Cast(Replace(F('prezzo_ea'), Value(','), Value('.')), FloatField()))
        .annotate(valore_linea=F('qta') * F('prezzo_float'))
    )

    ordine_ref = Ordine.objects.filter(
        rif_ordine=OuterRef('rif_ordine'),
        serie=OuterRef('serie'),
        anno=OuterRef('anno'),
        appendice=OuterRef('appendice'),
    ).order_by('-data_consegna', '-id')

    ordini = (
        linee_consegnate
        .values('serie', 'rif_ordine', 'appendice', 'anno')
        .annotate(
            num_articoli=Sum('qta'),
            valore_commessa=Sum('valore_linea'),
            data_consegna=Max('data_consegna'),
            stato=Subquery(ordine_ref.values('stato')[:1]),
            data_scadenza=Subquery(ordine_ref.values('data_scadenza')[:1]),
            data_inserimento=Subquery(ordine_ref.values('data_inserimento')[:1]),
        )
        .order_by('data_consegna', 'serie', 'rif_ordine', 'appendice', 'anno')
    )

    response = HttpResponse(content_type='application/vnd.ms-excel')
    response['Content-Disposition'] = 'attachment; filename=Ordini.xls'

    wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
    ws = wb.add_worksheet('Ordini')

    date_format = wb.add_format({'num_format': 'dd/mm/yyyy'})
    value_format = wb.add_format({'num_format': '0.00'})

    headers = [
        'Serie',
        'Ordine',
        'Appendice',
        'Anno',
        'Numero Articoli',
        'Valore Commessa',
        'Stato',
        'Data Consegna',
        'Data Scadenza',
        'Data Inserimento',
    ]

    for col, header in enumerate(headers):
        ws.write(0, col, header)

    row = 1
    for ordine in ordini:
        ws.write(row, 0, ordine.get('serie') or '')
        ws.write(row, 1, ordine.get('rif_ordine') or '')
        ws.write(row, 2, ordine.get('appendice') or '')
        ws.write(row, 3, ordine.get('anno') or '')
        ws.write(row, 4, ordine.get('num_articoli') or 0)
        ws.write_number(row, 5, float(ordine.get('valore_commessa') or 0), value_format)
        ws.write(row, 6, ordine.get('stato') or '')

        if ordine.get('data_consegna'):
            ws.write_datetime(row, 7, datetime.datetime.combine(ordine['data_consegna'], datetime.time.min), date_format)
        else:
            ws.write(row, 7, '')

        if ordine.get('data_scadenza'):
            ws.write_datetime(row, 8, datetime.datetime.combine(ordine['data_scadenza'], datetime.time.min), date_format)
        else:
            ws.write(row, 8, '')

        if ordine.get('data_inserimento'):
            ws.write_datetime(row, 9, ordine['data_inserimento'], date_format)
        else:
            ws.write(row, 9, '')

        row += 1

    wb.close()
    return response

@user_passes_test(isGekoAdmin)
@login_required
def exportLineeScorporateFatturazione(request):
    today = datetime.date.today()
    start_of_year = datetime.date(today.year, 1, 1)

    dtc_from_raw = request.GET.get('dtCFrom')
    dtc_to_raw = request.GET.get('dtCTo')

    try:
        dtc_from = datetime.date.fromisoformat(dtc_from_raw) if dtc_from_raw else start_of_year
    except (TypeError, ValueError):
        dtc_from = start_of_year

    try:
        dtc_to = datetime.date.fromisoformat(dtc_to_raw) if dtc_to_raw else today
    except (TypeError, ValueError):
        dtc_to = today

    if dtc_from > dtc_to:
        dtc_from, dtc_to = dtc_to, dtc_from

    linee = Linea.objects.filter(
        data_consegna__range=[dtc_from, dtc_to],
        scorporato=True,
    ).values(
        "data_scadenza", "data_inserimento", "data_consegna",
        "serie", "anno", "appendice", "rif_ordine", "n_riga",
        "articolo", "variante", "qta", "prezzo_ea", "cliente", "magazzino",
    ).order_by('data_consegna', 'serie', 'rif_ordine')

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=LineeScorporate.xlsx'

    wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
    ws = wb.add_worksheet('Linee Scorporate')

    date_format = wb.add_format({'num_format': 'dd/mm/yyyy'})
    value_format = wb.add_format({'num_format': '0.00'})

    headers = [
        'Ordine', 'Data Scadenza', 'Data Inserimento', 'Data Consegna',
        'N. Riga', 'Articolo', 'Variante', 'Quantita', 'Prezzo', 'Importo',
        'Cliente', 'Magazzino',
    ]
    for col, header in enumerate(headers):
        ws.write(0, col, header)

    row = 1
    for instance in linee:
        ordine = f"{instance['serie']}.{instance['rif_ordine']}.{instance['appendice']}-{instance['anno']}"
        ws.write(row, 0, ordine)

        if instance['data_scadenza']:
            ws.write_datetime(row, 1, datetime.datetime.combine(instance['data_scadenza'], datetime.time.min), date_format)
        else:
            ws.write(row, 1, '')

        if instance['data_inserimento']:
            ws.write_datetime(row, 2, instance['data_inserimento'], date_format)
        else:
            ws.write(row, 2, '')

        if instance['data_consegna']:
            ws.write_datetime(row, 3, datetime.datetime.combine(instance['data_consegna'], datetime.time.min), date_format)
        else:
            ws.write(row, 3, '')

        ws.write(row, 4, instance['n_riga'] or '')
        ws.write(row, 5, instance['articolo'] or '')
        ws.write(row, 6, instance['variante'] or '')
        ws.write(row, 7, instance['qta'])

        prezzo_value = float(str(instance['prezzo_ea']).replace(',', '.')) if instance['prezzo_ea'] else 0
        ws.write_number(row, 8, prezzo_value, value_format)
        ws.write_number(row, 9, prezzo_value * instance['qta'], value_format)

        ws.write(row, 10, instance['cliente'] or '')
        ws.write(row, 11, instance['magazzino'] or '')

        row += 1

    wb.close()
    return response


def _summarize_delivered_values(linee_queryset):
    """Somma i prezzi delle Linee (totale e per appendice T/R/CL/Altre)."""
    totals = {
        'total_price': 0,
        'price_t': 0,
        'price_r': 0,
        'price_cl': 0,
        'price_other': 0,
    }

    for linea in linee_queryset:
        if not linea.prezzo_ea:
            continue

        try:
            prezzo_float = float(linea.prezzo_ea.replace(',', '.').strip())
            line_total = prezzo_float * linea.qta
        except (ValueError, AttributeError, TypeError):
            continue

        appendice = (linea.appendice or '').upper()
        if 'CL' in appendice:
            totals['price_cl'] += line_total
        elif 'T' in appendice:
            totals['price_t'] += line_total
        elif 'R' in appendice:
            totals['price_r'] += line_total
        else:
            totals['price_other'] += line_total

        totals['total_price'] += line_total

    for key in totals:
        totals[key] = round(totals[key], 2)

    return totals


def _weighted_hours_by_resource(period_start_dt, period_end_dt):
    """
    Ore lavorate nel periodo raggruppate per risorsa, pesate con la percentuale
    oraria della risorsa (ResourcePayrollSettings.percentuale_oraria): una risorsa
    al 100% conta tutte le ore fatte, una al 50% ne conta la metà.
    Ritorna (total_hours_pesate, lista_per_risorsa).
    """
    timbrature_period = Timbratura.objects.filter(
        date__range=[period_start_dt, period_end_dt],
        duration__isnull=False
    )

    hours_by_resource = list(timbrature_period.values(
        'resource', 'resource__name', 'resource__lastname'
    ).annotate(
        total_duration=Sum('duration')
    ).order_by('resource__lastname', 'resource__name'))

    percentuali = dict(
        ResourcePayrollSettings.objects.filter(
            resource_id__in=[r['resource'] for r in hours_by_resource]
        ).values_list('resource_id', 'percentuale_oraria')
    )

    total_hours = 0
    for res in hours_by_resource:
        raw_hours = res['total_duration'].total_seconds() / 3600 if res['total_duration'] else 0
        percentuale = float(percentuali.get(res['resource'], 100))
        res['raw_hours'] = raw_hours
        res['percentuale'] = percentuale
        res['hours'] = raw_hours * percentuale / 100
        total_hours += res['hours']

    return total_hours, hours_by_resource


def _build_period_summary(period_start, period_end, week_num, year_num):
    """Aggrega DDT/Linee/ore/prezzi per l'intervallo [period_start, period_end] (una settimana o un singolo giorno)."""
    period_start_dt = datetime.datetime.combine(period_start, datetime.time.min)
    period_end_dt = datetime.datetime.combine(period_end, datetime.time.max)

    # Query per oggetti consegnati nel periodo.
    # Se data_ddt manca, usa data_inserimento.
    ddt_period = DocumentiTrasporto.objects.annotate(
        data_rif=Coalesce('data_ddt', 'data_inserimento')
    ).filter(
        data_rif__range=[period_start, period_end]
    )

    total_objects = ddt_period.aggregate(total=Sum('qta'))['total'] or 0
    objects_t = ddt_period.filter(appendice__icontains='T').aggregate(total=Sum('qta'))['total'] or 0
    objects_r = ddt_period.filter(appendice__icontains='R').aggregate(total=Sum('qta'))['total'] or 0
    objects_cl = ddt_period.filter(appendice__icontains='CL').aggregate(total=Sum('qta'))['total'] or 0
    objects_other = total_objects - (objects_t + objects_r + objects_cl)

    # Oggetti totali dalle Linee: considera solo commesse consegnate nel periodo.
    linee_period = Linea.objects.filter(
        data_consegna__range=[period_start, period_end]
    ).filter(
        ~Q(annullata=True), ~Q(duplicata=True), ~Q(scorporato=True)
    )
    total_objects_linee = linee_period.aggregate(total=Sum('qta'))['total'] or 0
    objects_t_linee = linee_period.filter(appendice__icontains='T').aggregate(total=Sum('qta'))['total'] or 0
    objects_r_linee = linee_period.filter(appendice__icontains='R').aggregate(total=Sum('qta'))['total'] or 0
    objects_cl_linee = linee_period.filter(appendice__icontains='CL').aggregate(total=Sum('qta'))['total'] or 0
    objects_other_linee = total_objects_linee - (objects_t_linee + objects_r_linee + objects_cl_linee)

    price_data = _summarize_delivered_values(linee_period)

    total_hours, hours_by_resource = _weighted_hours_by_resource(period_start_dt, period_end_dt)

    price_per_hour = 0
    if total_hours > 0:
        price_per_hour = round(price_data['total_price'] / total_hours, 4)

    return {
        'week_num': week_num,
        'year': year_num,
        'week_start': period_start,
        'week_end': period_end,
        'total_objects': total_objects,
        'total_objects_linee': total_objects_linee,
        'objects_t': objects_t,
        'objects_t_linee': objects_t_linee,
        'objects_r': objects_r,
        'objects_r_linee': objects_r_linee,
        'objects_cl': objects_cl,
        'objects_cl_linee': objects_cl_linee,
        'objects_other': objects_other,
        'objects_other_linee': objects_other_linee,
        'total_hours': round(total_hours, 2),
        'hours_by_resource': hours_by_resource,
        'total_price': price_data['total_price'],
        'price_t': price_data['price_t'],
        'price_r': price_data['price_r'],
        'price_cl': price_data['price_cl'],
        'price_other': price_data['price_other'],
        'price_per_hour': price_per_hour,
    }


@user_passes_test(isGekoAdmin)
@login_required
def vwAnalisiProduttivitaGiornaliero(request):
    """
    Endpoint AJAX: dettaglio giornaliero di una settimana per il report
    Analisi Produttività (click sulla riga di una settimana -> tabella giorni).
    """
    week_start_str = request.GET.get('week_start', '')
    try:
        week_start = datetime.datetime.strptime(week_start_str, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Parametro week_start non valido (atteso YYYY-MM-DD)'}, status=400)

    GIORNI_IT = ['Lunedì', 'Martedì', 'Mercoledì', 'Giovedì', 'Venerdì', 'Sabato', 'Domenica']

    days = []
    for i in range(7):
        day = week_start + datetime.timedelta(days=i)
        summary = _build_period_summary(day, day, day.isocalendar()[1], day.isocalendar()[0])
        days.append({
            'date': day.strftime('%Y-%m-%d'),
            'date_label': day.strftime('%d/%m/%Y'),
            'day_name': GIORNI_IT[i],
            'total_objects': summary['total_objects'],
            'total_objects_linee': summary['total_objects_linee'],
            'total_hours': summary['total_hours'],
            'total_price': summary['total_price'],
            'price_per_hour': summary['price_per_hour'],
        })

    return JsonResponse({'week_start': week_start.strftime('%Y-%m-%d'), 'days': days})


@user_passes_test(isGekoAdmin)
@login_required
def vwAnalisiProduttivita(request):
    """
    Analisi della produttività settimanale:
    - Totale oggetti consegnati per settimana (ultimi 2 mesi + settimana corrente)
    - Split per appendice (T, R, CL)
    - Comparazione con una settimana specifica
    - Ore di lavoro dipendenti per settimana

    Metriche chiave:
    - Totale DDT (total_objects): somma delle quantità presenti nei DocumentiTrasporto
      nella settimana → oggetti effettivamente spediti/consegnati al cliente.
        - Totale Linee (total_objects_linee): somma delle quantità delle Linea d'ordine
            con data_consegna nella settimana (escluse righe annullate e duplicate)
            → oggetti effettivamente consegnati in quella settimana.
    Il confronto tra i due valori indica l'allineamento tra consegne pianificate
    e consegne effettive: un DDT inferiore alle Linee segnala ritardi o inevasi.
    """

    # Parametri per la settimana di confronto
    compare_week = request.GET.get('compare_week', '')
    compare_year = request.GET.get('compare_year', '')
    debug_mode = request.GET.get('debug', '') in ('1', 'true', 'True')

    # Contenitore per dati di debug raw
    debug_info = {
        'today': str(datetime.date.today()),
        'sources': {},
        'anchor': {},
        'weeks': [],
    }
    
    today = datetime.date.today()
    last_ddt = DocumentiTrasporto.objects.annotate(
        data_rif=Coalesce('data_ddt', 'data_inserimento')
    ).aggregate(max_date=Max('data_rif'))['max_date']
    last_linea = Linea.objects.annotate(
        data_rif=Coalesce('data_consegna', 'data_scadenza')
    ).aggregate(max_date=Max('data_rif'))['max_date']
    last_timbratura_dt = Timbratura.objects.aggregate(max_date=Max('date'))['max_date']
    # L'ancoraggio delle "ultime settimane" deve seguire i dati di produzione,
    # non le timbrature, altrimenti si ottengono settimane recenti con ore ma senza produzione.
    available_dates = [d for d in [last_ddt, last_linea] if d]
    anchor_date = max(available_dates) if available_dates else today

    if debug_mode:
        debug_info['sources'] = {
            'last_ddt_data': str(last_ddt) if last_ddt else None,
            'last_linea_data': str(last_linea) if last_linea else None,
            'last_timbratura_date': str(last_timbratura_dt) if last_timbratura_dt else None,
            'count_ddt_total': DocumentiTrasporto.objects.count(),
            'count_linee_total': Linea.objects.count(),
            'count_linee_valide': Linea.objects.filter(
                ~Q(annullata=True), ~Q(duplicata=True), ~Q(scorporato=True)
            ).count(),
            'count_linee_emessa_bolla': Linea.objects.filter(emessa_bolla=True).count(),
            'count_timbrature_total': Timbratura.objects.count(),
        }
        debug_info['anchor'] = {
            'anchor_date': str(anchor_date),
            'anchor_weekday': anchor_date.weekday(),
        }

    def aggregate_weeks(weeks):
        totals = {
            'total_objects': 0,
            'total_objects_linee': 0,
            'objects_t': 0,
            'objects_t_linee': 0,
            'objects_r': 0,
            'objects_r_linee': 0,
            'objects_cl': 0,
            'objects_cl_linee': 0,
            'objects_other': 0,
            'objects_other_linee': 0,
            'total_hours': 0,
            'total_price': 0,
            'price_t': 0,
            'price_r': 0,
            'price_cl': 0,
            'price_other': 0,
            'price_per_hour': 0,
            'productivity': 0,
        }

        for week in weeks:
            for key in [
                'total_objects', 'total_objects_linee',
                'objects_t', 'objects_t_linee',
                'objects_r', 'objects_r_linee',
                'objects_cl', 'objects_cl_linee',
                'objects_other', 'objects_other_linee',
                'total_hours', 'total_price',
                'price_t', 'price_r', 'price_cl', 'price_other',
            ]:
                totals[key] += week[key]

        totals['total_hours'] = round(totals['total_hours'], 2)
        totals['total_price'] = round(totals['total_price'], 2)
        totals['price_t'] = round(totals['price_t'], 2)
        totals['price_r'] = round(totals['price_r'], 2)
        totals['price_cl'] = round(totals['price_cl'], 2)
        totals['price_other'] = round(totals['price_other'], 2)

        if totals['total_hours'] > 0:
            totals['price_per_hour'] = round(totals['total_price'] / totals['total_hours'], 4)
            totals['productivity'] = round(totals['total_objects'] / totals['total_hours'], 2)

        return totals

    def month_range(year, month):
        month_start = datetime.date(year, month, 1)
        if month == 12:
            month_end = datetime.date(year + 1, 1, 1) - datetime.timedelta(days=1)
        else:
            month_end = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
        return month_start, month_end

    def month_price_subtotal(year, month):
        month_start, month_end = month_range(year, month)
        month_linee = Linea.objects.filter(
            data_consegna__range=[month_start, month_end]
        ).filter(
            ~Q(annullata=True), ~Q(duplicata=True), ~Q(scorporato=True)
        )
        return _summarize_delivered_values(month_linee)

    def split_week_by_month(week):
        """
        Se la settimana ricade interamente in un mese, la ritorna così com'è
        (in un elenco con un solo elemento). Se invece è a cavallo tra due mesi,
        la taglia in due segmenti (uno per mese), ricalcolando i totali solo
        sui giorni effettivamente compresi in ciascun mese.
        """
        week_start = week['week_start']
        week_end = week['week_end']

        if (week_start.year, week_start.month) == (week_end.year, week_end.month):
            segment = dict(week)
            segment['is_partial'] = False
            segment['iso_week_start'] = week_start
            return [segment]

        _, first_month_end = month_range(week_start.year, week_start.month)
        second_month_start = first_month_end + datetime.timedelta(days=1)

        seg1 = _build_period_summary(week_start, first_month_end, week['week_num'], week['year'])
        seg1['is_partial'] = True
        seg1['iso_week_start'] = week_start

        seg2 = _build_period_summary(second_month_start, week_end, week['week_num'], week['year'])
        seg2['is_partial'] = True
        seg2['iso_week_start'] = week_start

        return [seg1, seg2]

    # Calcola le settimane degli ultimi 2 mesi + la settimana corrente (ancorate a oggi)
    weeks_data = []

    current_week_start = today - datetime.timedelta(days=today.weekday())

    cutoff_month = today.month - 2
    cutoff_year = today.year
    while cutoff_month <= 0:
        cutoff_month += 12
        cutoff_year -= 1
    weeks_cutoff = datetime.date(cutoff_year, cutoff_month, 1)

    week_start = current_week_start
    while week_start >= weeks_cutoff:
        week_end = week_start + datetime.timedelta(days=6)
        week_num = week_start.isocalendar()[1]
        year_num = week_start.isocalendar()[0]

        weeks_data.append(_build_period_summary(week_start, week_end, week_num, year_num))
        week_start -= datetime.timedelta(days=7)

    weeks_data.reverse()

    weeks_totals = aggregate_weeks(weeks_data)

    # Raggruppa le settimane per mese con subtotali
    MESI_IT = ['Gennaio', 'Febbraio', 'Marzo', 'Aprile', 'Maggio', 'Giugno',
               'Luglio', 'Agosto', 'Settembre', 'Ottobre', 'Novembre', 'Dicembre']
    weeks_by_month = []
    current_month_key = None
    current_month_weeks = []
    for week in weeks_data:
        for segment in split_week_by_month(week):
            month_key = (segment['week_start'].year, segment['week_start'].month)
            if month_key != current_month_key:
                if current_month_weeks:
                    weeks_by_month.append({
                        'month': f"{MESI_IT[current_month_key[1] - 1]} {current_month_key[0]}",
                        'year': current_month_key[0],
                        'month_num': current_month_key[1],
                        'weeks': current_month_weeks,
                        'subtotals': aggregate_weeks(current_month_weeks),
                    })
                    month_subtotals = weeks_by_month[-1]['subtotals']
                    month_prices = month_price_subtotal(current_month_key[0], current_month_key[1])
                    month_subtotals['total_price'] = month_prices['total_price']
                    month_subtotals['price_t'] = month_prices['price_t']
                    month_subtotals['price_r'] = month_prices['price_r']
                    month_subtotals['price_cl'] = month_prices['price_cl']
                    month_subtotals['price_other'] = month_prices['price_other']
                    if month_subtotals['total_hours'] > 0:
                        month_subtotals['price_per_hour'] = round(month_subtotals['total_price'] / month_subtotals['total_hours'], 4)
                    else:
                        month_subtotals['price_per_hour'] = 0
                current_month_key = month_key
                current_month_weeks = [segment]
            else:
                current_month_weeks.append(segment)
    if current_month_weeks:
        weeks_by_month.append({
            'month': f"{MESI_IT[current_month_key[1] - 1]} {current_month_key[0]}",
            'year': current_month_key[0],
            'month_num': current_month_key[1],
            'weeks': current_month_weeks,
            'subtotals': aggregate_weeks(current_month_weeks),
        })
        month_subtotals = weeks_by_month[-1]['subtotals']
        month_prices = month_price_subtotal(current_month_key[0], current_month_key[1])
        month_subtotals['total_price'] = month_prices['total_price']
        month_subtotals['price_t'] = month_prices['price_t']
        month_subtotals['price_r'] = month_prices['price_r']
        month_subtotals['price_cl'] = month_prices['price_cl']
        month_subtotals['price_other'] = month_prices['price_other']
        if month_subtotals['total_hours'] > 0:
            month_subtotals['price_per_hour'] = round(month_subtotals['total_price'] / month_subtotals['total_hours'], 4)
        else:
            month_subtotals['price_per_hour'] = 0
    
    # Dati per la settimana di confronto (se selezionata)
    compare_data = None
    if compare_week and compare_year:
        try:
            compare_week_int = int(compare_week)
            compare_year_int = int(compare_year)
            
            # Calcolo ISO corretto della settimana richiesta
            compare_week_start = datetime.date.fromisocalendar(compare_year_int, compare_week_int, 1)
            compare_week_end = compare_week_start + datetime.timedelta(days=6)
            compare_week_start_dt = datetime.datetime.combine(compare_week_start, datetime.time.min)
            compare_week_end_dt = datetime.datetime.combine(compare_week_end, datetime.time.max)
            
            # Query per la settimana di confronto con fallback su data inserimento
            ddt_compare = DocumentiTrasporto.objects.annotate(
                data_rif=Coalesce('data_ddt', 'data_inserimento')
            ).filter(
                data_rif__range=[compare_week_start, compare_week_end]
            )
            
            compare_total = ddt_compare.aggregate(total=Sum('qta'))['total'] or 0
            compare_t = ddt_compare.filter(appendice__icontains='T').aggregate(total=Sum('qta'))['total'] or 0
            compare_r = ddt_compare.filter(appendice__icontains='R').aggregate(total=Sum('qta'))['total'] or 0
            compare_cl = ddt_compare.filter(appendice__icontains='CL').aggregate(total=Sum('qta'))['total'] or 0
            compare_other = compare_total - (compare_t + compare_r + compare_cl)
            
            # Oggetti totali dalle Linee per confronto: solo consegnate nella settimana.
            linee_compare = Linea.objects.filter(
                data_consegna__range=[compare_week_start, compare_week_end]
            ).filter(
                ~Q(annullata=True), ~Q(duplicata=True), ~Q(scorporato=True)
            )
            compare_total_linee = linee_compare.aggregate(total=Sum('qta'))['total'] or 0
            
            # Split per appendice anche per le Linee di confronto
            compare_t_linee = linee_compare.filter(appendice__icontains='T').aggregate(total=Sum('qta'))['total'] or 0
            compare_r_linee = linee_compare.filter(appendice__icontains='R').aggregate(total=Sum('qta'))['total'] or 0
            compare_cl_linee = linee_compare.filter(appendice__icontains='CL').aggregate(total=Sum('qta'))['total'] or 0
            compare_other_linee = compare_total_linee - (compare_t_linee + compare_r_linee + compare_cl_linee)
            
            compare_price_data = _summarize_delivered_values(linee_compare)
            compare_total_price = compare_price_data['total_price']
            
            # Ore lavorate nella settimana di confronto (pesate per percentuale oraria della risorsa)
            compare_hours, _ = _weighted_hours_by_resource(compare_week_start_dt, compare_week_end_dt)

            # Calcola il rapporto prezzo/ore per confronto
            compare_price_per_hour = 0
            if compare_hours > 0:
                compare_price_per_hour = round(compare_total_price / compare_hours, 4)
            
            compare_data = {
                'week_num': compare_week_int,
                'year': compare_year_int,
                'week_start': compare_week_start,
                'week_end': compare_week_end,
                'total_objects': compare_total,
                'total_objects_linee': compare_total_linee,
                'objects_t': compare_t,
                'objects_t_linee': compare_t_linee,
                'objects_r': compare_r,
                'objects_r_linee': compare_r_linee,
                'objects_cl': compare_cl,
                'objects_cl_linee': compare_cl_linee,
                'objects_other': compare_other,
                'objects_other_linee': compare_other_linee,
                'total_hours': round(compare_hours, 2),
                'total_price': compare_total_price,
                'price_t': compare_price_data['price_t'],
                'price_r': compare_price_data['price_r'],
                'price_cl': compare_price_data['price_cl'],
                'price_other': compare_price_data['price_other'],
                'price_per_hour': compare_price_per_hour,
            }
        except (ValueError, OverflowError):
            compare_data = None
    
    # Export Excel
    if request.GET.get("export"):
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=AnalisiProduttivita.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet('Produttività')
        
        # Formati
        date_format = wb.add_format({'num_format': 'dd/mm/yyyy'})
        header_format = wb.add_format({'bold': True, 'bg_color': '#D9E1F2'})
        subtotal_format = wb.add_format({'bold': True, 'bg_color': '#E2EFDA'})
        
        # Headers
        headers = [
            "Mese", "Settimana", "Anno", "Dal", "Al",
            "Totale Oggetti (DDT)", "Totale Oggetti (Linee)",
            "Appendice T (DDT)", "Appendice T (Linee)",
            "Appendice R (DDT)", "Appendice R (Linee)",
            "Appendice CL (DDT)", "Appendice CL (Linee)",
            "Altre (DDT)", "Altre (Linee)",
            "Ore Lavorate", "Prezzo Totale",
            "€ T", "€ R", "€ CL", "€ Altre", "€/Ora",
        ]
        for col, h in enumerate(headers):
            ws.write(0, col, h, header_format)
        
        row = 1
        for month_group in weeks_by_month:
            for week in month_group['weeks']:
                ws.write(row, 0, month_group['month'])
                ws.write(row, 1, week['week_num'])
                ws.write(row, 2, week['year'])
                ws.write(row, 3, week['week_start'], date_format)
                ws.write(row, 4, week['week_end'], date_format)
                ws.write(row, 5, week['total_objects'])
                ws.write(row, 6, week['total_objects_linee'])
                ws.write(row, 7, week['objects_t'])
                ws.write(row, 8, week['objects_t_linee'])
                ws.write(row, 9, week['objects_r'])
                ws.write(row, 10, week['objects_r_linee'])
                ws.write(row, 11, week['objects_cl'])
                ws.write(row, 12, week['objects_cl_linee'])
                ws.write(row, 13, week['objects_other'])
                ws.write(row, 14, week['objects_other_linee'])
                ws.write(row, 15, week['total_hours'])
                ws.write(row, 16, week['total_price'])
                ws.write(row, 17, week['price_t'])
                ws.write(row, 18, week['price_r'])
                ws.write(row, 19, week['price_cl'])
                ws.write(row, 20, week['price_other'])
                ws.write(row, 21, week['price_per_hour'])
                row += 1
            # Subtotale mensile
            sub = month_group['subtotals']
            ws.write(row, 0, f"SUBTOTALE {month_group['month']}", subtotal_format)
            ws.write(row, 5, sub['total_objects'], subtotal_format)
            ws.write(row, 6, sub['total_objects_linee'], subtotal_format)
            ws.write(row, 7, sub['objects_t'], subtotal_format)
            ws.write(row, 8, sub['objects_t_linee'], subtotal_format)
            ws.write(row, 9, sub['objects_r'], subtotal_format)
            ws.write(row, 10, sub['objects_r_linee'], subtotal_format)
            ws.write(row, 11, sub['objects_cl'], subtotal_format)
            ws.write(row, 12, sub['objects_cl_linee'], subtotal_format)
            ws.write(row, 13, sub['objects_other'], subtotal_format)
            ws.write(row, 14, sub['objects_other_linee'], subtotal_format)
            ws.write(row, 15, sub['total_hours'], subtotal_format)
            ws.write(row, 16, sub['total_price'], subtotal_format)
            ws.write(row, 17, sub['price_t'], subtotal_format)
            ws.write(row, 18, sub['price_r'], subtotal_format)
            ws.write(row, 19, sub['price_cl'], subtotal_format)
            ws.write(row, 20, sub['price_other'], subtotal_format)
            ws.write(row, 21, sub['price_per_hour'], subtotal_format)
            row += 1
        
        # Aggiungi dati di confronto se presenti
        if compare_data:
            row += 1
            compare_format = wb.add_format({'bold': True, 'bg_color': '#FFF2CC'})
            ws.write(row, 0, f"CONFRONTO Sett. {compare_data['week_num']} / {compare_data['year']}", compare_format)
            ws.write(row, 1, compare_data['week_num'], compare_format)
            ws.write(row, 2, compare_data['year'], compare_format)
            ws.write(row, 3, compare_data['week_start'], date_format)
            ws.write(row, 4, compare_data['week_end'], date_format)
            ws.write(row, 5, compare_data['total_objects'], compare_format)
            ws.write(row, 6, compare_data['total_objects_linee'], compare_format)
            ws.write(row, 7, compare_data['objects_t'], compare_format)
            ws.write(row, 8, compare_data['objects_t_linee'], compare_format)
            ws.write(row, 9, compare_data['objects_r'], compare_format)
            ws.write(row, 10, compare_data['objects_r_linee'], compare_format)
            ws.write(row, 11, compare_data['objects_cl'], compare_format)
            ws.write(row, 12, compare_data['objects_cl_linee'], compare_format)
            ws.write(row, 13, compare_data['objects_other'], compare_format)
            ws.write(row, 14, compare_data['objects_other_linee'], compare_format)
            ws.write(row, 15, compare_data['total_hours'], compare_format)
            ws.write(row, 16, compare_data['total_price'], compare_format)
            ws.write(row, 17, compare_data['price_t'], compare_format)
            ws.write(row, 18, compare_data['price_r'], compare_format)
            ws.write(row, 19, compare_data['price_cl'], compare_format)
            ws.write(row, 20, compare_data['price_other'], compare_format)
            ws.write(row, 21, compare_data['price_per_hour'], compare_format)
        
        wb.close()
        return response
    
    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle': 'Analisi Produttività',
        'weeks_data': weeks_data,
        'weeks_by_month': weeks_by_month,
        'weeks_totals': weeks_totals,
        'compare_data': compare_data,
        'compare_week': compare_week,
        'compare_year': compare_year,
    }
    
    return render(request, "Reports/produzione/tplAnalisiProduttivita.html", context)


def _get_reparti_materiale():
    """Elenco dei reparti (Location.area) assegnati come 'Reparto di Competenza' in Anagrafica."""
    aree = Anagrafica.objects.exclude(location__isnull=True) \
        .exclude(location__area__isnull=True) \
        .values_list('location__area', flat=True).distinct()
    return sorted(set(a for a in aree if a))


def _build_materiale_week(reparti, week_start, week_end, fResa):
    """
    Ore teoriche a scadenza/consegnate nella settimana, per reparto (via Anagrafica.location).
    Tempo (ore) = Sum(qta * prezzo_ea) / PREZZO_RESA_ORARIA, stesso calcolo usato in Analisi Produttivita'.
    """
    linee_base = Linea.objects.filter(~Q(annullata=True), ~Q(duplicata=True))

    anag_area = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values('location__area')[:1]

    def ore_per_reparto(qs):
        rows = qs.annotate(reparto=Subquery(anag_area)) \
            .annotate(prezzoFloat=Cast(Replace(F('prezzo_ea'), Value(","), Value(".")), FloatField())) \
            .annotate(prezzoLinea=F('qta') * F('prezzoFloat')) \
            .values('reparto').annotate(tot_prezzo=Sum('prezzoLinea'))
        return {
            (r['reparto'] or 'Non Assegnato'): (round((r['tot_prezzo'] or 0) / fResa, 2) if fResa else 0)
            for r in rows
        }

    scadenza_map = ore_per_reparto(linee_base.filter(data_scadenza__range=[week_start, week_end]))
    consegnato_map = ore_per_reparto(linee_base.filter(data_consegna__range=[week_start, week_end]))

    righe_reparto = []
    tot_scadenza = 0
    tot_consegnato = 0
    for reparto in reparti:
        sca = scadenza_map.get(reparto, 0)
        con = consegnato_map.get(reparto, 0)
        righe_reparto.append({'nome': reparto, 'scadenza': sca, 'consegnato': con})
        tot_scadenza += sca
        tot_consegnato += con

    return {
        'week_start': week_start,
        'week_end': week_end,
        'week_num': week_start.isocalendar()[1],
        'year': week_start.isocalendar()[0],
        'reparti': righe_reparto,
        'tot_scadenza': round(tot_scadenza, 2),
        'tot_consegnato': round(tot_consegnato, 2),
    }


@user_passes_test(isGekoAdmin)
@login_required
def vwAnalisiMateriale(request):
    """
    Ore di materiale a scadenza e consegnato per reparto e per settimana.
    - Scadenza: ore teoriche (qta*prezzo_ea / resa oraria) delle Linea con data_scadenza nella settimana
    - Consegnato: ore teoriche delle Linea con data_consegna nella settimana
    (in entrambi i casi si escludono le linee annullate/duplicate)
    Il reparto e' determinato tramite Anagrafica.location (Reparto di Competenza dell'articolo).
    Stesso calcolo ore (qta*prezzo_ea / PREZZO_RESA_ORARIA) usato in Analisi Produttivita'.
    """
    resa_oraria = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
    fResa = float(resa_oraria.valore.replace(",", "."))

    today = datetime.date.today()
    this_monday = today - datetime.timedelta(days=today.weekday())
    default_from = this_monday - datetime.timedelta(weeks=7)  # ultime 8 settimane (inclusa quella corrente)

    dtsFrom_raw = request.GET.get('dtSFrom', default_from.strftime("%Y-%m-%d"))
    dtsTo_raw = request.GET.get('dtSTo', today.strftime("%Y-%m-%d"))

    try:
        dtsFrom = datetime.datetime.strptime(dtsFrom_raw, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        dtsFrom = default_from
    try:
        dtsTo = datetime.datetime.strptime(dtsTo_raw, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        dtsTo = today

    reparti = _get_reparti_materiale()
    reparti.append('Non Assegnato')

    weeks_data = []
    week_start = dtsFrom - datetime.timedelta(days=dtsFrom.weekday())
    while week_start <= dtsTo:
        week_end = week_start + datetime.timedelta(days=6)
        weeks_data.append(_build_materiale_week(reparti, week_start, week_end, fResa))
        week_start += datetime.timedelta(days=7)

    totali_reparto = {reparto: {'scadenza': 0, 'consegnato': 0} for reparto in reparti}
    tot_scadenza_generale = 0
    tot_consegnato_generale = 0
    for week in weeks_data:
        for r in week['reparti']:
            totali_reparto[r['nome']]['scadenza'] += r['scadenza']
            totali_reparto[r['nome']]['consegnato'] += r['consegnato']
        tot_scadenza_generale += week['tot_scadenza']
        tot_consegnato_generale += week['tot_consegnato']

    if request.GET.get("export"):
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=MaterialeRepartoSettimana.xlsx"

        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet('Materiale')

        header_format = wb.add_format({'bold': True, 'bg_color': '#D9E1F2'})
        total_format = wb.add_format({'bold': True, 'bg_color': '#E2EFDA'})
        date_format = wb.add_format({'num_format': 'dd/mm/yyyy'})
        ore_format = wb.add_format({'num_format': '0.00'})
        ore_total_format = wb.add_format({'bold': True, 'bg_color': '#E2EFDA', 'num_format': '0.00'})

        col = 0
        ws.write(0, col, "Settimana", header_format); col += 1
        ws.write(0, col, "Anno", header_format); col += 1
        ws.write(0, col, "Dal", header_format); col += 1
        ws.write(0, col, "Al", header_format); col += 1
        for reparto in reparti:
            ws.write(0, col, f"{reparto} - Scadenza (ore)", header_format); col += 1
            ws.write(0, col, f"{reparto} - Consegnato (ore)", header_format); col += 1
        ws.write(0, col, "Totale Scadenza (ore)", header_format); col += 1
        ws.write(0, col, "Totale Consegnato (ore)", header_format)

        row = 1
        for week in weeks_data:
            col = 0
            ws.write(row, col, week['week_num']); col += 1
            ws.write(row, col, week['year']); col += 1
            ws.write(row, col, week['week_start'], date_format); col += 1
            ws.write(row, col, week['week_end'], date_format); col += 1
            for r in week['reparti']:
                ws.write_number(row, col, r['scadenza'], ore_format); col += 1
                ws.write_number(row, col, r['consegnato'], ore_format); col += 1
            ws.write_number(row, col, week['tot_scadenza'], ore_format); col += 1
            ws.write_number(row, col, week['tot_consegnato'], ore_format)
            row += 1

        ws.write(row, 0, "TOTALE PERIODO", total_format)
        col = 4
        for reparto in reparti:
            ws.write_number(row, col, totali_reparto[reparto]['scadenza'], ore_total_format); col += 1
            ws.write_number(row, col, totali_reparto[reparto]['consegnato'], ore_total_format); col += 1
        ws.write_number(row, col, tot_scadenza_generale, ore_total_format); col += 1
        ws.write_number(row, col, tot_consegnato_generale, ore_total_format)

        wb.close()
        return response

    totali_reparto_list = [
        {'nome': reparto, 'scadenza': totali_reparto[reparto]['scadenza'], 'consegnato': totali_reparto[reparto]['consegnato']}
        for reparto in reparti
    ]

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle': 'Ore Materiale a Scadenza / Consegnato per Reparto',
        'resaOraria': resa_oraria.valore,
        'weeks_data': weeks_data,
        'reparti': reparti,
        'totali_reparto_list': totali_reparto_list,
        'tot_scadenza_generale': tot_scadenza_generale,
        'tot_consegnato_generale': tot_consegnato_generale,
        'dtF': dtsFrom.strftime("%Y-%m-%d"),
        'dtT': dtsTo.strftime("%Y-%m-%d"),
    }

    return render(request, "Reports/produzione/tplMaterialeReparto.html", context)