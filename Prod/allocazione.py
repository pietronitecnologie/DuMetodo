from django.shortcuts import render
from django.http import HttpResponse
from Plan.models import AllocazionePersonale, Location
from Prod.models import Anagrafica, Ordine, Linea, Configuration
import datetime
import xlsxwriter
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q, Subquery, OuterRef, Sum, Value, FloatField, F, Case, When, CharField
from django.db.models.functions import  Cast, Replace
from datetime import timedelta

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

# Calcolo settimana precedente e successiva
def get_previous_and_next_week(current_date):
    # Calcolare il lunedì della settimana corrente
    start_of_current_week = current_date - timedelta(days=current_date.weekday())

    # Settimana precedente
    previous_week_start = start_of_current_week - timedelta(weeks=1)
    previous_week_end = previous_week_start + timedelta(days=6)

    # Settimana successiva
    next_week_start = start_of_current_week + timedelta(weeks=1)
    next_week_end = next_week_start + timedelta(days=6)

    return previous_week_start, previous_week_end, start_of_current_week, start_of_current_week + timedelta(days=6), next_week_start, next_week_end

@user_passes_test(isGeko)
@login_required
def vwTabulatiSettimanali(request):
    listArticoli = request.GET.get("articoli", False)
    idLocation = request.GET.get("location", False)

    # Ottieni la settimana corrente (o quella passata come parametro)
    current_date = datetime.date.today()
    week_start, week_end = get_previous_and_next_week(current_date)[2], get_previous_and_next_week(current_date)[3]

    # Parametri GET per determinare la settimana
    week_param = request.GET.get('week', None)

    if week_param:
        # Se è passato un parametro per la settimana, calcoliamo la data di inizio e fine della settimana
        current_date = datetime.date.fromisoformat(week_param)
        week_start, week_end = get_previous_and_next_week(current_date)[2], get_previous_and_next_week(current_date)[3]


    if listArticoli:
        iLocation = Location.objects.get(id=idLocation) if idLocation else None

    # Filtra gli ordini per la settimana selezionata
        ordini_qs = Ordine.objects.filter(
            data_scadenza__range=[week_start, week_end]
        ).filter(
            ~Q(appendice='0'),
            ~Q(stato="CON"),
            ~Q(stato="ANN"),
            ~Q(stato="LAV"),
            ~Q(stato="SPE")
            #~Q(stato="SPP")
        ).values("rif_ordine", "serie", "appendice", "anno")

        # Articoli dell'area
        listArticoli = Anagrafica.objects.filter(location=iLocation).values_list("articolo", flat=True)

        anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")
        um_subquery = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values('um')[:1]

        fResa = float(Configuration.objects.get(chiave="PREZZO_RESA_ORARIA").valore)

        # Costruisci una Q per filtrare Linea con la combinazione di chiavi degli ordini
        ordini_filter = Q()
        for ordine in ordini_qs:
            ordini_filter |= (
            Q(rif_ordine=ordine["rif_ordine"]) &
            Q(serie=ordine["serie"]) &
            Q(appendice=ordine["appendice"]) &
            Q(anno=ordine["anno"])
            )

        articoli = Linea.objects.filter(
            data_scadenza__range=[week_start, week_end],
        ).filter(
            ordini_filter,
            ~Q(annullata=True),
            ~Q(duplicata=True),
            ~Q(emessa_bolla=True),
            Q(appendice__contains='T') | Q(appendice__contains='R'),
            articolo__in=listArticoli
        ).annotate(
            um=Subquery(um_subquery),  # Otteniamo l'unità di misura dell'articolo
            prezzoFloat=Cast(Replace(F('prezzo_ea'), Value(","), Value(".")), FloatField()),
            prezzoLinea=F('qta') * F('prezzoFloat'),
            location=Subquery(anag),
            # Definiamo un campo per raggruppare i dati
            group_key=Case(
                When(um="M", then=F('articolo')),  # Se UM è "M", non aggregare
                default=Value("aggregated"),  # Se UM ≠ "M", aggrega tutto sotto "aggregated"
                output_field=CharField()
            ),
            # Mostriamo il rif_ordine solo se UM è "M", altrimenti lo impostiamo a NULL
            rif_ordine_filtered=Case(
                When(um="M", then=F('rif_ordine')),
                default=Value(None),
                output_field=CharField()
            ),
        ).values(
            'location', 'group_key', 'articolo', 'variante', 'um', 'rif_ordine_filtered'  # Inclusione condizionale di rif_ordine
        ).annotate(
            qtaSum=Sum('qta'),
            sumPrezzo=Sum('prezzoLinea'),
            tempo=F('sumPrezzo') / fResa
        )


        oreTotali = articoli.aggregate(ore=Sum('tempo'))

        # Gestione esportazione Excel
        if request.GET.get('export') == 'excel':
            # Crea il file Excel
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = f'attachment; filename=Articoli_{iLocation.area if iLocation else "Area"}_{week_start}_{week_end}.xlsx'
            
            wb = xlsxwriter.Workbook(response, {'in_memory': True})
            ws = wb.add_worksheet('Articoli')
            
            # Header
            headers = ['Reparto', 'Articolo', 'Variante', 'Ordine', 'Qta', 'Tempo (ore)']
            for col, header in enumerate(headers):
                ws.write(0, col, header)
            
            # Dati
            for row, articolo in enumerate(articoli, 1):
                ws.write(row, 0, str(articolo['location']) if articolo['location'] else '')
                ws.write(row, 1, str(articolo['articolo']))
                ws.write(row, 2, str(articolo['variante']) if articolo['variante'] else '')
                ws.write(row, 3, str(articolo['rif_ordine_filtered']) if articolo['rif_ordine_filtered'] else '')
                ws.write(row, 4, articolo['qtaSum'])
                ws.write(row, 5, round(float(articolo['tempo']), 2) if articolo['tempo'] else 0)
            
            wb.close()
            return response

        template = f"allocazioneProd/{'printArticoli.html' if request.GET.get('print', False) else 'uxArticoli.html'}"

        previous_week_start, previous_week_end,current_week_start, current_week_end, next_week_start, next_week_end = get_previous_and_next_week(current_date)
        
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Tabulato Settimanale',
            "articoli": articoli,  # risultati della query sugli articoli
            "oreTotali": oreTotali,
            "location": iLocation,
            "current_week": current_date,
            "previous_week_start": previous_week_start,
            "previous_week_end": previous_week_end,
            "current_week_start": current_week_start,
            "current_week_end": current_week_end,
            "next_week_start": next_week_start,
            "next_week_end": next_week_end,
        }
        return render(request, template, context)

    allocazioni = AllocazionePersonale.objects.all()
    
    context = {"site": "Metodo", 
               "app": "PROD", 
               "allocazioni": allocazioni}

    return render(request, f"allocazioneProd/tplTabulatoSettimanale.html", context)


@user_passes_test(isGeko)
@login_required
def vwTabulatiScorte(request):
    listArticoli = request.GET.get("articoli", False)
    idLocation = 4 # Area Pulsanti

    # Ottieni la settimana corrente (o quella passata come parametro)
    current_date = datetime.date.today()
    week_start, week_end = get_previous_and_next_week(current_date)[2], get_previous_and_next_week(current_date)[3]

    # Parametri GET per determinare la settimana
    week_param = request.GET.get('week', None)

    if week_param:
        # Se è passato un parametro per la settimana, calcoliamo la data di inizio e fine della settimana
        current_date = datetime.date.fromisoformat(week_param)
        week_start, week_end = get_previous_and_next_week(current_date)[2], get_previous_and_next_week(current_date)[3]

    iLocation = Location.objects.get(id=idLocation) if idLocation else None

# Filtra gli ordini per la settimana selezionata
    # Ottimizzazione della subquery
    lineeSum = Linea.objects.filter(
        rif_ordine=OuterRef('rif_ordine'),
        appendice=OuterRef('appendice'),
        serie=OuterRef('serie'),
        anno=OuterRef('anno')
    ).exclude(
        annullata=True
    ).exclude(
        duplicata=True
    ).exclude(
        emessa_bolla = True
    ).values('rif_ordine').annotate(
        totale=Sum('qta')
    ).values('totale')

    # Query principale per gli ordini
    ordini = Ordine.objects.filter(
        data_scadenza__range=[week_start, week_end]
    ).exclude(
        appendice='0', stato__in=["CON", "ANN", "SPE", "SPP"]
    ).annotate(
        totale=Subquery(lineeSum)
    ).filter(
        totale__lte=60
    ).values_list('rif_ordine', flat=True)

    # Articoli dell'area
    listArticoli = Anagrafica.objects.filter(location=iLocation).values_list("articolo", flat=True)

    anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")
    um_subquery = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values('um')[:1]

    fResa = float(Configuration.objects.get(chiave="PREZZO_RESA_ORARIA").valore)

    articoli = Linea.objects.filter(
        data_scadenza__range=[week_start, week_end],
        rif_ordine__in=ordini
    ).filter(
        ~Q(annullata=True),
        ~Q(duplicata=True),
        ~Q(emessa_bolla=True),
        Q(appendice__contains='T') | Q(appendice__contains='R'),
        articolo__in=listArticoli
    ).annotate(
        um=Subquery(um_subquery),  # Otteniamo l'unità di misura dell'articolo
        prezzoFloat=Cast(Replace(F('prezzo_ea'), Value(","), Value(".")), FloatField()),
        prezzoLinea=F('qta') * F('prezzoFloat'),
        location=Subquery(anag),
        # Definiamo un campo per raggruppare i dati
        group_key=Case(
            When(um="M", then=F('articolo')),  # Se UM è "M", non aggregare
            default=Value("aggregated"),  # Se UM ≠ "M", aggrega tutto sotto "aggregated"
            output_field=CharField()
        ),
        # Mostriamo il rif_ordine solo se UM è "M", altrimenti lo impostiamo a NULL
        rif_ordine_filtered=Case(
            When(um="M", then=F('rif_ordine')),
            default=Value(None),
            output_field=CharField()
        ),
    ).values(
        'location', 'group_key', 'articolo', 'variante', 'um', 'rif_ordine_filtered'  # Inclusione condizionale di rif_ordine
    ).annotate(
        qtaSum=Sum('qta'),
        sumPrezzo=Sum('prezzoLinea'),
        tempo=F('sumPrezzo') / fResa
    )


    oreTotali = articoli.aggregate(ore=Sum('tempo'))

    template = f"allocazioneProd/{'printArticoli.html' if request.GET.get('print', False) else 'tplTabulatoScorte.html'}"

    previous_week_start, previous_week_end,current_week_start, current_week_end, next_week_start, next_week_end = get_previous_and_next_week(current_date)
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Tabulato Scorte',
        "articoli": articoli,  # risultati della query sugli articoli
        "oreTotali": oreTotali,
        "location": iLocation,
        "current_week": current_date,
        "previous_week_start": previous_week_start,
        "previous_week_end": previous_week_end,
        "current_week_start": current_week_start,
        "current_week_end": current_week_end,
        "next_week_start": next_week_start,
        "next_week_end": next_week_end,
    }
    return render(request, template, context)


@user_passes_test(isGeko)
@login_required
def vwCommessePerTabulati(request):
    # Intervallo di tempo dai parametri GET
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")
    tabulato_num = request.GET.get("tabulato")

    # Lista tabulati per la select
    tabulati_list = list(Anagrafica.objects.values_list('tabulato', flat=True).distinct().order_by('tabulato'))
    articoli_tabulato = []
    if tabulato_num:
        articoli_tabulato = list(Anagrafica.objects.filter(tabulato=tabulato_num).values_list("articolo", flat=True))

    if not start_date or not end_date or not tabulato_num:
        # Se mancano i parametri, usa tabulato=0 e la settimana corrente
        tabulato_num = 0
        today = datetime.date.today()
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=6)
    else:
        start_date = datetime.date.fromisoformat(start_date)
        end_date = datetime.date.fromisoformat(end_date)

    # Recupera tutte le commesse (Ordine) nell'intervallo di tempo che contengono articoli associati al tabulato
    commesse = Ordine.objects.filter(
        data_scadenza__range=[start_date, end_date]
    ).filter(
        ~Q(appendice='0'),
        ~Q(stato__in=["CON", "ANN", "SPE"])
    )

    # Ottieni le tuple chiave delle commesse
    commesse_keys = commesse.values_list("rif_ordine", "anno", "appendice", "serie")

    # Filtra le commesse che hanno almeno una linea con articolo associato al tabulato
    linee_qs = Linea.objects.filter(
        articolo__in=articoli_tabulato
    )

    # Costruisci una Q per tutte le chiavi delle commesse
    commesse_filter = Q()
    for rif_ordine, anno, appendice, serie in commesse_keys:
        commesse_filter |= (
            Q(rif_ordine=rif_ordine) &
            Q(anno=anno) &
            Q(appendice=appendice) &
            Q(serie=serie)
        )

    linee_matched = linee_qs.filter(commesse_filter).values_list(
        "rif_ordine", "anno", "appendice", "serie"
    ).distinct()

    # Filtra le commesse usando tutte le chiavi
    if linee_matched:
        q_filter = Q()
        for ro, a, ap, s in linee_matched:
            q_filter |= Q(rif_ordine=ro, anno=a, appendice=ap, serie=s)
        commesse_filtrate = commesse.filter(q_filter)
    else:
        commesse_filtrate = commesse.none()

    # Gestione esportazione Excel
    if request.GET.get('export') == 'excel':
        # Crea il file Excel
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename=CommesseTabulato_{tabulato_num}_{start_date}_{end_date}.xlsx'
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True})
        ws = wb.add_worksheet('Commesse')
        
        # Header
        headers = ['Commessa', 'Articolo', 'Variante', 'Quantità', 'Stato', 'Data Scadenza']
        for col, header in enumerate(headers):
            ws.write(0, col, header)
        
        # Dati - per ogni commessa, ottieni le relative linee
        row = 1
        for ordine in commesse_filtrate:
            # Ottieni le linee della commessa che contengono articoli del tabulato
            linee_ordine = Linea.objects.filter(
                rif_ordine=ordine.rif_ordine,
                anno=ordine.anno,
                appendice=ordine.appendice,
                serie=ordine.serie,
            ).exclude(annullata=True).exclude(duplicata=True)
            
            for linea in linee_ordine:
                # Formato: serie.rif_ordine.appendice-anno
                commessa_str = f"{ordine.serie}.{ordine.rif_ordine}.{ordine.appendice}-{ordine.anno}"
                ws.write(row, 0, commessa_str)
                ws.write(row, 1, linea.articolo)
                ws.write(row, 2, linea.variante or '')
                ws.write(row, 3, linea.qta)
                ws.write(row, 4, ordine.stato)
                ws.write(row, 5, ordine.data_scadenza.strftime('%d/%m/%Y') if ordine.data_scadenza else '')
                row += 1
        
        wb.close()
        return response

    context = {
        "site": "METODO",
        "app": "Production",
        "pageTitle": "Commesse per Tabulati",
        "commesse": commesse_filtrate,
        "start_date": start_date,
        "end_date": end_date,
        "tabulato": tabulato_num,
        "tabulati_list": tabulati_list,
        "articoli_tabulato": articoli_tabulato,
    }
    return render(request, "allocazioneProd/tplCommessePerTabulati.html", context)
