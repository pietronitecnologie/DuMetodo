import resource
from django.shortcuts import render, redirect
from .models import AllocazionePersonale, Resource, Location
from Prod.models import Anagrafica, Ordine, Linea, Configuration
import xlsxwriter
from django.http import HttpResponse
import datetime
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q, Subquery, OuterRef, Sum, Value, FloatField, F
from django.db.models.functions import  Cast, Replace

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

@user_passes_test(isGeko)
@login_required
def vwGestionePostazioni(request):
    listArticoli =  request.GET.get("articoli",False)
    idLocation =  request.GET.get("location",False)

    #ricerca articoli della settimana corrente
    if listArticoli:

        if idLocation:
            iLocation = Location.objects.get(id = idLocation)

        #seleziono settimane corrente
        dtsFrom = datetime.date.today()
        dtsTo = datetime.date.today()+datetime.timedelta(days=30)
        weeks = []
        isocal = {}
        for dt in rangeofdates(dtsFrom, dtsTo):
            w = str(dt.isocalendar()[1])
            if w not in weeks:
                weeks.append(w)
                isocal[w] = dt.isocalendar()

        currentWeek = weeks[0]

        #seleziona solo gli articoli dell'area
        startDay = dt.fromisocalendar(isocal[currentWeek][0],isocal[currentWeek][1],1)
        stopDay = dt.fromisocalendar(isocal[currentWeek][0],isocal[currentWeek][1],7)
        
        ordini = Ordine.objects.filter(data_scadenza__range = [startDay, stopDay]) \
        .filter(~Q(appendice='0')) \
        .filter(~Q(stato = "CON")) \
        .filter(~Q(stato = "ANN")) \
        .filter(~Q(stato="SPE")).filter(~Q(stato="SPP")) \
        .values_list("rif_ordine", flat=True)

        listArticoli = Anagrafica.objects.filter(location = iLocation).values_list("articolo", flat=True)
       
        anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")

        resa_oraria = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
        fResa = float(resa_oraria.valore)

        articoli = Linea.objects.filter(data_scadenza__range = [startDay, stopDay], rif_ordine__in = ordini) \
            .filter(~Q(annullata=True)) \
            .filter(~Q(duplicata=True)) \
            .filter(~Q(emessa_bolla=True)) \
            .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
            .filter(articolo__in = listArticoli) \
            .values("articolo","variante","data_scadenza", "prezzo_ea", "qta") \
            .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
            .annotate(prezzoLinea= F('qta') * F('prezzoFloat') ) \
            .annotate(location = Subquery(anag)) \
            .values('location', 'articolo', 'variante') \
            .annotate(qtaSum = Sum('qta')) \
            .annotate(sumPrezzo= Sum('prezzoLinea')) \
            .annotate(tempo = F('sumPrezzo')/fResa) 

        #calcolo somma delle ore
        oreTotali = articoli.values('tempo').aggregate(ore=Sum('tempo'))

        #richiesto da PROD
        if request.GET.get('app')=="prod":
            if request.GET.get('print',False):
                return render(request, "allocazioneProd/printArticoli.html", {"articoli":articoli, "oreTotali":oreTotali, "location": iLocation} )

            return render(request, "allocazioneProd/uxArticoli.html", {"articoli":articoli, "oreTotali":oreTotali, "location": iLocation} )

        #Richiesto da PLAN
        if request.GET.get('print',False):
            return render(request, "Plan/allocazione/printArticoli.html", {"articoli":articoli, "oreTotali":oreTotali, "location": iLocation} )

        return render(request, "Plan/allocazione/uxArticoli.html", {"articoli":articoli, "oreTotali":oreTotali, "location": iLocation} )


    allocazioni = AllocazionePersonale.objects.all()

    context = {
        "site": "Metodo",
        "app": "PROD",
        'allocazioni': allocazioni,
    }

    if request.GET.get('app')=="prod":
        return render(request, "allocazioneProd/tplGestionePostazioni.html", context)
    
    context = {
        "site": "Metodo",
        "app": "PLAN",
        'allocazioni': allocazioni,
    }
    return render(request, "Plan/allocazione/tplGestionePostazioni.html", context)

def rangeofdates(startdate, enddate):
    for n in range(int ((enddate - startdate).days)+1):
        yield startdate + datetime.timedelta(n)