from django.shortcuts import render
from Plan.models import WorkOrder
from Prod.admin import AnagraficaAdmin, LineaAdmin
from Timbratura.models import Timbratura
from Prod.models import Ordine, Anagrafica, ControlloQlta, Tracciabilita, Linea
from django.db.models import Max
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import F, Subquery, OuterRef, Sum, Q, Count, ExpressionWrapper, DurationField, Avg, DateField
from django.db.models.functions import ExtractWeek, ExtractWeekDay
import datetime

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwTotalizzatori(request):
    tplStats = {}

    dtF = request.GET.get("dtFrom", datetime.datetime.today() - datetime.timedelta(days=30))
    dtT = request.GET.get("dtTo", datetime.datetime.today())

    # Workorders
    woCreated = WorkOrder.objects.filter(date_created__range = [dtF,dtT])
    woClosed = WorkOrder.objects.filter(date_close__range = [dtF,dtT])
    
    tplStats['noWO']=len(woCreated) 
    tplStats['rWO']=len(woClosed)/len(woCreated)

    # Controllo Qualita
    qlta = ControlloQlta.objects.filter(data_inserimento__range = [dtF,dtT] )

    # Tracciabilita
    trcc = Tracciabilita.objects.filter(data_inserimento__range = [dtF,dtT])


    tplStats['noQlta']=qlta.count() 
    tplStats['noTrcc']=trcc.count()

    # ordini consegnati
    ord = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON") \
       
    # tutte le ore
    nOre = (Timbratura.objects.filter(date__range = [dtF,dtT])
                    .aggregate(time_spent = Sum('duration'))
        )
    nOre = '{:.2f}'.format( nOre['time_spent'].total_seconds()/3600 )

    # tutti gli articoli
    ordList = ord.values_list('rif_ordine',flat=True)
    anagEA = Anagrafica.objects.filter(um = "EA").values_list('articolo', flat=True)
    anagM = Anagrafica.objects.filter(um = "M").values_list('articolo', flat=True)
    nArtEA = Linea.objects.filter(rif_ordine__in = ordList).filter(articolo__in = anagEA).filter(~Q(annullata=True)).filter(~Q(duplicata=True)).aggregate(Sum('qta'))
    nArtM = Linea.objects.filter(rif_ordine__in = ordList).filter(articolo__in = anagM).filter(~Q(annullata=True)).filter(~Q(duplicata=True)).aggregate(Count('qta'))
    
    #Consegne
    #ordConInTime = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(Q(data_consegna__lte=F('data_scadenza')))
    ordConInTime = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON") \
    .annotate(
        scadenza_settimana=ExtractWeek('data_scadenza'),
        consegna_settimana=ExtractWeek('data_consegna')) \
    .filter(
        Q(data_consegna__isnull=False), 
        Q(consegna_settimana__lte=F('scadenza_settimana')) 
    )
    #ordConNotInTime = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(data_consegna__gt=F('data_scadenza'))
    ordConNotInTime = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON") \
    .annotate(
        scadenza_settimana=ExtractWeek('data_scadenza'),
        consegna_settimana=ExtractWeek('data_consegna')) \
    .filter(
        Q(data_consegna__isnull=False), 
        Q(consegna_settimana__gt=F('scadenza_settimana')) 
    )

    ordConNotInTimeWithNote = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON") \
    .annotate(
        scadenza_settimana=ExtractWeek('data_scadenza'),
        consegna_settimana=ExtractWeek('data_consegna')) \
    .filter(
        Q(data_consegna__isnull=False), 
        Q(consegna_settimana__gt=F('scadenza_settimana')),
        note__isnull=False) \
    .filter(
        Q(note__testo__icontains='manca') | Q(note__testo__icontains='blocca') | Q(note__testo__icontains='oropress') | Q(note__testo__icontains='attesa') | Q(note__testo__icontains='oropress') | Q(note__testo__icontains='annullato')
    ).distinct()

    ordInsRit = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(data_consegna__gt=F('data_scadenza')).filter(data_inserimento__gte=F('data_scadenza') - datetime.timedelta(days=1))
    ordInsCon = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(Q(data_consegna__lte=F('data_scadenza'))).filter(data_inserimento__gte=F('data_scadenza') - datetime.timedelta(days=1))
    media_ritardo = ordConNotInTime.annotate(ritardo=ExpressionWrapper(F('data_consegna') - F('data_scadenza'), output_field=DurationField())).aggregate(media=Avg('ritardo'))['media']

    #production_trend = getProductionTrend(dtF, dtT)

    tplStats['noArt']=nArtEA['qta__sum'] + nArtM['qta__count']
    tplStats['noOre']=nOre 
    tplStats['noOrd']=ord.count()
    tplStats['inTimeOrd']=ordConInTime.count() 
    tplStats['outTimeOrd']=ordConNotInTime.count()
    tplStats['outTimeNote']=ordConNotInTimeWithNote.count()
    tplStats['ordInsRit']=ordInsRit.count()
    tplStats['ordInsCon']=ordInsCon.count()
    tplStats['delayAvg']=media_ritardo
    #tplStats['production_trend'] = production_trend


    context = {
            "site": "Metodo",
            "app": "REPORTS",
            "dateIn": request.GET.get("dateIn"),
            "dateOut": request.GET.get("dateOut"),
            "tplStats":tplStats
        }

    return render(request, "Reports/dashboard/uxTotalizzatori.html", context)

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwAree(request):
    tplStats = {}

    dtF = request.GET.get("dtFrom", datetime.datetime.today() - datetime.timedelta(days=30))
    dtT = request.GET.get("dtTo", datetime.datetime.today())

    
    # timbratura per ogni area
    tArea = (Timbratura.objects
                    .filter(date__range = [dtF,dtT])
                    .values('location__area')
                    .annotate(time_spent = Sum('duration'))
                    .values('location__area', 'time_spent')
                    .order_by('location__area')
        )

    # Articoli per ogni area
    anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")
    
    orderList = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato="CON").values_list('rif_ordine',flat=True)
    nArea = (
            Linea.objects.filter(~Q(annullata=True)).filter(~Q(duplicata=True))
            .filter(rif_ordine__in=orderList)
            .annotate(location = Subquery(anag))
            .values('location')
            .annotate(totale = Sum('qta'))
    )
    combined_data = []

    # Processing Areas
    for t_entry in tArea:
        area_name = t_entry['location__area']
        time_spent = t_entry['time_spent']
        combined_entry = {
            'location': area_name,
            'locationT': time_spent,
            'locationN': 0
        }
        # Find corresponding nArea entry
        for n_entry in nArea:
            if n_entry['location'] == area_name:
                total = n_entry['totale']
                combined_entry['locationN'] = total
        
        combined_data.append(combined_entry)
        

    
    tplStats['tArea']=tArea
    tplStats['Areas']=combined_data
    

    context = {
            "site": "Metodo",
            "app": "REPORTS",
            "dateIn": request.GET.get("dateIn"),
            "dateOut": request.GET.get("dateOut"),
            "tplStats":tplStats
        }

    return render(request, "Reports/dashboard/uxAree.html", context)


def get_work_week_bounds(date):
    # Calcola il lunedì della settimana lavorativa
    start_of_week = date - datetime.timedelta(days=date.weekday())
    # Calcola la domenica della settimana lavorativa
    end_of_week = start_of_week + datetime.timedelta(days=6)
    return start_of_week, end_of_week

def getProductionTrend(dateStart, dateStop):
    if isinstance(dateStart, str):
        try:
            dateStart = datetime.datetime.strptime(dateStart, "%Y-%m-%d").date()
        except Exception:
            dateStart = datetime.datetime.today().date()
    elif isinstance(dateStart, datetime.datetime):
        dateStart = dateStart.date()

    if isinstance(dateStop, str):
        try:
            dateStop = datetime.datetime.strptime(dateStop, "%Y-%m-%d").date()
        except Exception:
            dateStop = datetime.datetime.today().date()
    elif isinstance(dateStop, datetime.datetime):
        dateStop = dateStop.date()
    
    production_data = []
    current_date = dateStart
    
    while current_date <= dateStop:
        week_start = current_date - datetime.timedelta(days=current_date.weekday())
        week_end = week_start + datetime.timedelta(days=6)
        ord = Ordine.objects.filter(data_scadenza__range = [week_start,week_end], stato = "CON")
        ordList = ord.values_list('rif_ordine',flat=True)
        anagEA = Anagrafica.objects.filter(um = "EA").values_list('articolo', flat=True)
        anagM = Anagrafica.objects.filter(um = "M").values_list('articolo', flat=True)
        nArtEA = Linea.objects.filter(rif_ordine__in = ordList).filter(articolo__in = anagEA).filter(~Q(annullata=True)).filter(~Q(duplicata=True)).aggregate(Sum('qta'))
        nArtM = Linea.objects.filter(rif_ordine__in = ordList).filter(articolo__in = anagM).filter(~Q(annullata=True)).filter(~Q(duplicata=True)).aggregate(Count('qta'))
    
        weekly_production = nArtEA['qta__sum'] + nArtM['qta__count']

        production_data.append({
            'week_start': week_start,
            'week_end': week_end,
            'week_number': week_start.isocalendar()[1],
            'year': week_start.year,
            'total_production': weekly_production or 0
        })
        current_date = week_end + datetime.timedelta(days=1)

    return production_data