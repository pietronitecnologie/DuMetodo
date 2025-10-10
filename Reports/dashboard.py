from django.shortcuts import render
from Plan.models import WorkOrder
from Prod.admin import AnagraficaAdmin, LineaAdmin
from Timbratura.models import Timbratura
from Prod.models import Ordine, Anagrafica, ControlloQlta, Tracciabilita, Linea
from django.db.models import Max
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import F, Subquery, OuterRef, Sum, Q, Count, ExpressionWrapper, DurationField, Avg, Value, FloatField, F, Case, When, CharField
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
    if len(woCreated)>0:
        tplStats['rWO']=len(woClosed)/len(woCreated)
    else:
        tplStats['rWO']=0

    # Controllo Qualita
    qlta = ControlloQlta.objects.filter(data_inserimento__range = [dtF,dtT] )

    # Tracciabilita
    trcc = Tracciabilita.objects.filter(data_inserimento__range = [dtF,dtT])
     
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
    tplStats['noQlta']=qlta.count() 
    tplStats['noTrcc']=trcc.count()
    tplStats['noArt']=NumeroArticoliConsegnati(dtF, dtT)
    tplStats['noOre']=NumeroOreLavorate(dtF, dtT) 
    tplStats['noOrd']=NumeroOrdiniConsegnati(dtF, dtT)
    tplStats['inTimeOrd']=ordConInTime.count() 
    tplStats['outTimeOrd']=ordConNotInTime.count()
    tplStats['outTimeNote']=ordConNotInTimeWithNote.count()
    tplStats['ordInsRit']=ordInsRit.count()
    tplStats['ordInsCon']=ordInsCon.count()
    tplStats['delayAvg']=media_ritardo
    tplStats['OTD']=tplStats['inTimeOrd'] / tplStats['noOrd'] * 100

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

    
    # Aree Produttive
    locations = Anagrafica.objects.values_list('location__area', flat=True).distinct()

    # Articoli per ogni area
    anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")
    
    orderList = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato="CON").values_list('rif_ordine',flat=True)
    nArea = (
        Linea.objects.filter(~Q(annullata=True), ~Q(duplicata=True))
        .filter(rif_ordine__in=orderList, data_scadenza__range=[dtF, dtT])
        .annotate(
            location=Subquery(anag),
            um=Subquery(
                Anagrafica.objects.filter(articolo=OuterRef('articolo')).values('um')[:1]
            )
        )
        .values('location')
        .annotate(
            totale=Sum(
                Case(
                    When(um='M', then=Value(1)),
                    default=F('qta'),
                    output_field=FloatField()
                )
            )
        )
    )
    combined_data = []

    # Processing Areas
    for t_entry in locations:
        area_name = t_entry
        combined_entry = {
            'location': area_name,
            'locationN': 0
        }

        # Find corresponding nArea entry
        for n_entry in nArea:
            if n_entry['location'] == area_name:
                total = n_entry['totale']
                combined_entry['locationN'] = total
        
        combined_data.append(combined_entry)
        

    
    tplStats['tArea']=locations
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

def NumeroArticoliConsegnati(dtF,dtT):

       # tutti gli articoli Consegnati
    # Ordini consegnati
    ordini = Ordine.objects.filter(data_scadenza__range=[dtF, dtT]) \
        .filter(~Q(appendice='0')) \
        .filter(Q(stato="CON")) \
        .filter(~Q(stato="ANN")) \
        .filter(~Q(stato="LAV")) \
        .filter(~Q(stato="SPE")) \
        .filter(~Q(stato="SPP")) \
        .values_list("rif_ordine", flat=True)

    # Articoli con UM = "EA"
    articoli_ea = Linea.objects.filter(
        data_scadenza__range=[dtF, dtT],
        rif_ordine__in=ordini
    ).filter(
        ~Q(annullata=True),
        ~Q(duplicata=True),
        articolo__in=Anagrafica.objects.filter(um="EA").values_list("articolo", flat=True)
    ).aggregate(qta_sum=Sum('qta'))['qta_sum'] or 0

    # Articoli con UM = "M"
    articoli_m = Linea.objects.filter(
        data_scadenza__range=[dtF, dtT],
        rif_ordine__in=ordini,
    ).filter(
        ~Q(annullata=True),
        ~Q(duplicata=True),
        articolo__in=Anagrafica.objects.filter(um="M").values_list("articolo", flat=True)
    ).count()

    articoli = articoli_ea + articoli_m

    return articoli

def NumeroOreLavorate(dtF, dtT):
    """
    Calcola il numero di ore lavorate tra due date.
    """
    nOre = (Timbratura.objects.filter(date__range=[dtF, dtT])
                    .aggregate(time_spent=Sum('duration'))
        )
    if nOre['time_spent'] is not None:
        return '{:.2f}'.format(nOre['time_spent'].total_seconds() / 3600)
    return 0

def NumeroOrdiniConsegnati(dtF, dtT):
    """
    Calcola il numero di ordini consegnati tra due date.
    """
    ordini = Ordine.objects.filter(data_scadenza__range=[dtF, dtT], stato="CON")
    return ordini.count()