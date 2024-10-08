from django.shortcuts import render
from Plan.models import WorkOrder
from Prod.admin import AnagraficaAdmin, LineaAdmin
from Timbratura.models import Timbratura
from Prod.models import Ordine, Anagrafica, ControlloQlta, Tracciabilita, Linea
from django.db.models import Max
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import F, Subquery, OuterRef, Sum, Q, Count
from django.db.models.functions import ExtractWeek
import datetime

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

@user_passes_test(isGeko)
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
    


    tplStats['noArt']=nArtEA['qta__sum'] + nArtM['qta__count']
    tplStats['noOre']=nOre 
    tplStats['noOrd']=ord.count()

    context = {
            "site": "Metodo",
            "app": "REPORTS",
            "dateIn": request.GET.get("dateIn"),
            "dateOut": request.GET.get("dateOut"),
            "tplStats":tplStats
        }

    return render(request, "Reports/dashboard/uxTotalizzatori.html", context)

@user_passes_test(isGeko)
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

@user_passes_test(isGeko)
@login_required
def vwChart(request):
    dtF = request.GET.get("dtFrom", datetime.datetime.today() - datetime.timedelta(days=30))
    dtT = request.GET.get("dtTo", datetime.datetime.today())
    
    # Articoli per ogni area
    anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")


    # oggetti giornalieri
    anaPrice = ( Anagrafica.objects.filter(articolo = OuterRef('articolo')).values('prezzo'))

    ordList = Ordine.objects.filter(data_consegna__range = [dtF,dtT], stato="CON").values_list('rif_ordine',flat=True)
    ordCons = Ordine.objects.filter(data_consegna__range = [dtF,dtT], \
                                    anno=OuterRef('anno'), \
                                    serie=OuterRef('serie'), \
                                    rif_ordine=OuterRef('rif_ordine'), \
                                    appendice=OuterRef('appendice')).values('data_consegna')

    dataChart = (Linea.objects.filter(~Q(annullata=True)).filter(~Q(duplicata=True))
            .filter(rif_ordine__in = ordList)
            .annotate(data_consegna=Subquery(ordCons))
            .values("articolo")
            .annotate(
                location = Subquery(anag),
                week = ExtractWeek('data_consegna'),
                )
            .values("location", "week")
            .annotate(totale = Sum(Subquery(anaPrice) * F('qta')))
            .values('location', 'week', 'totale')
            
    )

    lenXAxis = {}
    nyAxis = {}
    data = []

    for d in dataChart:
        #popolo le assi x di tutte le aree
        if d['location'] not in lenXAxis:
            lenXAxis[d['location']] = []

        if d['week']: 
            lenXAxis[d['location']].append(d['week'])
    
    
    #trovo l'asse x piu lungo
    max = 0
    maxKey = '' 
    for key,val in lenXAxis.items():
        if len(val) > max:
            max = len(val)
            maxKey = key

    xAxis = lenXAxis[maxKey]
        
#popolo nyAxis con le liste giuste.
    nyAxis['Other'] = []
    for d in dataChart:
        area = d['location']
        if area == None:
            area = 'Other'
        if area not in nyAxis:
            nyAxis[area] = [0 * len(xAxis) for x in xAxis]
        
    for d in dataChart:
        area = d['location']
        if area == None:
            area = 'Other'
        try:
            idx = xAxis.index(d['week'])
            nyAxis[area][idx] = d['totale']
        except:
            pass
    

    context = {
            "site": "Metodo",
            "app": "REPORTS",
            "dateIn": request.GET.get("dateIn"),
            "dateOut": request.GET.get("dateOut"),            
            "dataChart":dataChart,
            "xAxis":xAxis,
            "nyAxis":nyAxis
        }

    return render(request, "Reports/dashboard/uxChart.html", context)