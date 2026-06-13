import stat
from django.shortcuts import render, redirect
import xlsxwriter
from django.http import HttpResponse
from datetime import datetime
from django.db.models import Max
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Min, Max, F, ExpressionWrapper, fields, Avg, Subquery, OuterRef, Sum, DurationField, FloatField, Value, Count, Q, Exists
from django.db.models.functions import Extract, ExtractWeek, ExtractYear, Cast, Trim, Replace, Coalesce
from django.core.paginator import Paginator
import datetime
from Prod.models import Anagrafica, DocumentiTrasporto, Ordine, Linea, Configuration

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
    
    linee = linee.values(
        "id", "data_scadenza", "data_inserimento", "data_consegna",
        "serie", "anno", "appendice", "rif_ordine", "n_riga", 
        "articolo", "variante", "qta", "prezzo_ea", "cliente",
        "magazzino", "emessa_bolla", "annullata", "blocca_linea"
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
    }

    return render(request, "Reports/produzione/tplLineeOrdine.html", context)

@user_passes_test(isGekoAdmin)
@login_required
def vwDatiFatturazione(request):
    today = datetime.date.today()
    start_of_year = datetime.date(today.year, 1, 1)

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle': 'Dati Fatturazione',
        'period_from': start_of_year,
        'period_to': today,
    }

    return render(request, "Reports/produzione/tplDatiFatturazione.html", context)

@user_passes_test(isGekoAdmin)
@login_required
def exportTimbratureFatturazione(request):
    from Timbratura.models import Timbratura

    today = datetime.date.today()
    start_of_year = datetime.date(today.year, 1, 1)
    dt_start = datetime.datetime.combine(start_of_year, datetime.time.min)
    dt_end = datetime.datetime.combine(today, datetime.time.max)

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

    articoli_subquery = (
        Linea.objects
        .filter(
            rif_ordine=OuterRef('rif_ordine'),
            serie=OuterRef('serie'),
            anno=OuterRef('anno'),
            appendice=OuterRef('appendice'),
            emessa_bolla=True,
        )
        .values('rif_ordine')
        .annotate(num_articoli=Sum('qta'))
        .values('num_articoli')
    )

    valore_commessa_subquery = (
        Linea.objects
        .filter(
            rif_ordine=OuterRef('rif_ordine'),
            serie=OuterRef('serie'),
            anno=OuterRef('anno'),
            appendice=OuterRef('appendice'),
            emessa_bolla=True,
        )
        .annotate(prezzo_float=Cast(Replace(F('prezzo_ea'), Value(','), Value('.')), FloatField()))
        .annotate(valore_linea=F('qta') * F('prezzo_float'))
        .values('rif_ordine')
        .annotate(valore_commessa=Sum('valore_linea'))
        .values('valore_commessa')
    )

    linee_con_bolla = Linea.objects.filter(
        rif_ordine=OuterRef('rif_ordine'),
        serie=OuterRef('serie'),
        anno=OuterRef('anno'),
        appendice=OuterRef('appendice'),
        emessa_bolla=True,
    )

    ordini = Ordine.objects.filter(
        stato='CON',
        data_consegna__range=[start_of_year, today],
    ).filter(
        Exists(linee_con_bolla)
    ).annotate(
        num_articoli=Subquery(articoli_subquery),
        valore_commessa=Subquery(valore_commessa_subquery)
    ).order_by('data_consegna', 'serie', 'rif_ordine', 'appendice', 'anno')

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
        ws.write(row, 0, ordine.serie or '')
        ws.write(row, 1, ordine.rif_ordine or '')
        ws.write(row, 2, ordine.appendice or '')
        ws.write(row, 3, ordine.anno or '')
        ws.write(row, 4, ordine.num_articoli or 0)
        ws.write_number(row, 5, float(ordine.valore_commessa or 0), value_format)
        ws.write(row, 6, ordine.stato or '')

        if ordine.data_consegna:
            ws.write_datetime(row, 7, datetime.datetime.combine(ordine.data_consegna, datetime.time.min), date_format)
        else:
            ws.write(row, 7, '')

        if ordine.data_scadenza:
            ws.write_datetime(row, 8, datetime.datetime.combine(ordine.data_scadenza, datetime.time.min), date_format)
        else:
            ws.write(row, 8, '')

        if ordine.data_inserimento:
            ws.write_datetime(row, 9, ordine.data_inserimento, date_format)
        else:
            ws.write(row, 9, '')

        row += 1

    wb.close()
    return response

@user_passes_test(isGekoAdmin)
@login_required
def vwAnalisiProduttivita(request):
    """
    Analisi della produttività settimanale:
    - Totale oggetti consegnati per settimana (ultimi 5 settimane)
    - Split per appendice (T, R, CL)
    - Comparazione con una settimana specifica
    - Ore di lavoro dipendenti per settimana
    """
    from Timbratura.models import Timbratura
    from django.db.models.functions import TruncWeek
    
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
    
    # Calcola le ultime 5 settimane ancorandosi all'ultimo dato disponibile.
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
                ~Q(annullata=True), ~Q(duplicata=True)
            ).count(),
            'count_linee_emessa_bolla': Linea.objects.filter(emessa_bolla=True).count(),
            'count_timbrature_total': Timbratura.objects.count(),
        }
        debug_info['anchor'] = {
            'anchor_date': str(anchor_date),
            'anchor_weekday': anchor_date.weekday(),
        }

    weeks_data = []
    
    for i in range(4, -1, -1):  # Da 4 settimane fa a questa settimana
        # Calcola l'inizio della settimana (lunedì)
        week_start = anchor_date - datetime.timedelta(days=anchor_date.weekday() + (i * 7))
        week_end = week_start + datetime.timedelta(days=6)
        week_start_dt = datetime.datetime.combine(week_start, datetime.time.min)
        week_end_dt = datetime.datetime.combine(week_end, datetime.time.max)
        
        # Ottieni numero settimana e anno
        week_num = week_start.isocalendar()[1]
        year_num = week_start.isocalendar()[0]
        
        # Query per oggetti consegnati in questa settimana.
        # Se data_ddt manca, usa data_inserimento.
        ddt_week = DocumentiTrasporto.objects.annotate(
            data_rif=Coalesce('data_ddt', 'data_inserimento')
        ).filter(
            data_rif__range=[week_start, week_end]
        )
        
        # Totale oggetti
        total_objects = ddt_week.aggregate(total=Sum('qta'))['total'] or 0
        
        # Split per appendice
        # T = appendici contenenti 'T'
        objects_t = ddt_week.filter(appendice__icontains='T').aggregate(total=Sum('qta'))['total'] or 0
        
        # R = appendici contenenti 'R'
        objects_r = ddt_week.filter(appendice__icontains='R').aggregate(total=Sum('qta'))['total'] or 0
        
        # CL = appendici contenenti 'CL'
        objects_cl = ddt_week.filter(appendice__icontains='CL').aggregate(total=Sum('qta'))['total'] or 0
        
        # Altre appendici (tutto ciò che non è T, R o CL)
        objects_other = total_objects - (objects_t + objects_r + objects_cl)
        
        # Oggetti totali dalle Linee.
        # Se data_consegna manca, usa data_scadenza come fallback.
        linee_week = Linea.objects.annotate(
            data_rif=Coalesce('data_consegna', 'data_scadenza')
        ).filter(
            data_rif__range=[week_start, week_end]
        ).filter(
            ~Q(annullata=True), ~Q(duplicata=True)
        )
        total_objects_linee = linee_week.aggregate(total=Sum('qta'))['total'] or 0
        
        # Split per appendice anche per le Linee
        objects_t_linee = linee_week.filter(appendice__icontains='T').aggregate(total=Sum('qta'))['total'] or 0
        objects_r_linee = linee_week.filter(appendice__icontains='R').aggregate(total=Sum('qta'))['total'] or 0
        objects_cl_linee = linee_week.filter(appendice__icontains='CL').aggregate(total=Sum('qta'))['total'] or 0
        objects_other_linee = total_objects_linee - (objects_t_linee + objects_r_linee + objects_cl_linee)
        
        # Calcola il prezzo totale degli oggetti spediti (usando le Linee)
        total_price = 0
        for linea in linee_week:
            if linea.prezzo_ea:
                try:
                    prezzo_str = linea.prezzo_ea.replace(',', '.').strip()
                    prezzo_float = float(prezzo_str)
                    total_price += prezzo_float * linea.qta
                except (ValueError, AttributeError):
                    pass
        total_price = round(total_price, 2)
        
        # Calcola ore lavorate dai dipendenti in questa settimana
        timbrature_week = Timbratura.objects.filter(
            date__range=[week_start_dt, week_end_dt],
            duration__isnull=False
        )
        
        # Somma totale delle durate
        total_duration = timbrature_week.aggregate(total=Sum('duration'))['total']
        
        # Converti timedelta in ore
        if total_duration:
            total_hours = total_duration.total_seconds() / 3600
        else:
            total_hours = 0
        
        # Raggruppa per risorsa per vedere le ore per dipendente
        hours_by_resource = timbrature_week.values(
            'resource__name', 'resource__lastname'
        ).annotate(
            total_duration=Sum('duration')
        ).order_by('resource__lastname', 'resource__name')
        
        # Converti le durate in ore
        for res in hours_by_resource:
            if res['total_duration']:
                res['hours'] = res['total_duration'].total_seconds() / 3600
            else:
                res['hours'] = 0
        
        # Calcola il rapporto ore/prezzo
        price_per_hour = 0
        if total_hours > 0:
            price_per_hour = round(total_price / total_hours, 4)
        
        weeks_data.append({
            'week_num': week_num,
            'year': year_num,
            'week_start': week_start,
            'week_end': week_end,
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
            'total_price': total_price,
            'price_per_hour': price_per_hour,
        })
    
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
            
            # Oggetti totali dalle Linee per confronto
            linee_compare = Linea.objects.annotate(
                data_rif=Coalesce('data_consegna', 'data_scadenza')
            ).filter(
                data_rif__range=[compare_week_start, compare_week_end]
            ).filter(
                ~Q(annullata=True), ~Q(duplicata=True)
            )
            compare_total_linee = linee_compare.aggregate(total=Sum('qta'))['total'] or 0
            
            # Split per appendice anche per le Linee di confronto
            compare_t_linee = linee_compare.filter(appendice__icontains='T').aggregate(total=Sum('qta'))['total'] or 0
            compare_r_linee = linee_compare.filter(appendice__icontains='R').aggregate(total=Sum('qta'))['total'] or 0
            compare_cl_linee = linee_compare.filter(appendice__icontains='CL').aggregate(total=Sum('qta'))['total'] or 0
            compare_other_linee = compare_total_linee - (compare_t_linee + compare_r_linee + compare_cl_linee)
            
            # Calcola il prezzo totale per la settimana di confronto
            compare_total_price = 0
            for linea in linee_compare:
                if linea.prezzo_ea:
                    try:
                        prezzo_str = linea.prezzo_ea.replace(',', '.').strip()
                        prezzo_float = float(prezzo_str)
                        compare_total_price += prezzo_float * linea.qta
                    except (ValueError, AttributeError):
                        pass
            compare_total_price = round(compare_total_price, 2)
            
            # Ore lavorate nella settimana di confronto
            timbrature_compare = Timbratura.objects.filter(
                date__range=[compare_week_start_dt, compare_week_end_dt],
                duration__isnull=False
            )
            
            compare_duration = timbrature_compare.aggregate(total=Sum('duration'))['total']
            if compare_duration:
                compare_hours = compare_duration.total_seconds() / 3600
            else:
                compare_hours = 0
            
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
        
        # Headers
        ws.write(0, 0, "Settimana")
        ws.write(0, 1, "Anno")
        ws.write(0, 2, "Dal")
        ws.write(0, 3, "Al")
        ws.write(0, 4, "Totale Oggetti (DDT)")
        ws.write(0, 5, "Totale Oggetti (Linee)")
        ws.write(0, 6, "Appendice T (DDT)")
        ws.write(0, 7, "Appendice T (Linee)")
        ws.write(0, 8, "Appendice R (DDT)")
        ws.write(0, 9, "Appendice R (Linee)")
        ws.write(0, 10, "Appendice CL (DDT)")
        ws.write(0, 11, "Appendice CL (Linee)")
        ws.write(0, 12, "Altre (DDT)")
        ws.write(0, 13, "Altre (Linee)")
        ws.write(0, 14, "Ore Lavorate")
        ws.write(0, 15, "Prezzo Totale")
        ws.write(0, 16, "€/Ora")
        
        date_format = wb.add_format({'num_format': 'dd/mm/yyyy'})
        
        row = 1
        for week in weeks_data:
            ws.write(row, 0, week['week_num'])
            ws.write(row, 1, week['year'])
            ws.write(row, 2, week['week_start'], date_format)
            ws.write(row, 3, week['week_end'], date_format)
            ws.write(row, 4, week['total_objects'])
            ws.write(row, 5, week['total_objects_linee'])
            ws.write(row, 6, week['objects_t'])
            ws.write(row, 7, week['objects_t_linee'])
            ws.write(row, 8, week['objects_r'])
            ws.write(row, 9, week['objects_r_linee'])
            ws.write(row, 10, week['objects_cl'])
            ws.write(row, 11, week['objects_cl_linee'])
            ws.write(row, 12, week['objects_other'])
            ws.write(row, 13, week['objects_other_linee'])
            ws.write(row, 14, week['total_hours'])
            ws.write(row, 15, week['total_price'])
            ws.write(row, 16, week['price_per_hour'])
            row += 1
        
        # Aggiungi dati di confronto se presenti
        if compare_data:
            row += 1
            ws.write(row, 0, "CONFRONTO")
            row += 1
            ws.write(row, 0, compare_data['week_num'])
            ws.write(row, 1, compare_data['year'])
            ws.write(row, 2, compare_data['week_start'], date_format)
            ws.write(row, 3, compare_data['week_end'], date_format)
            ws.write(row, 4, compare_data['total_objects'])
            ws.write(row, 5, compare_data['total_objects_linee'])
            ws.write(row, 6, compare_data['objects_t'])
            ws.write(row, 7, compare_data['objects_t_linee'])
            ws.write(row, 8, compare_data['objects_r'])
            ws.write(row, 9, compare_data['objects_r_linee'])
            ws.write(row, 10, compare_data['objects_cl'])
            ws.write(row, 11, compare_data['objects_cl_linee'])
            ws.write(row, 12, compare_data['objects_other'])
            ws.write(row, 13, compare_data['objects_other_linee'])
            ws.write(row, 14, compare_data['total_hours'])
            ws.write(row, 15, compare_data['total_price'])
            ws.write(row, 16, compare_data['price_per_hour'])
        
        wb.close()
        return response
    
    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle': 'Analisi Produttività',
        'weeks_data': weeks_data,
        'compare_data': compare_data,
        'compare_week': compare_week,
        'compare_year': compare_year,
    }
    
    return render(request, "Reports/produzione/tplAnalisiProduttivita.html", context)