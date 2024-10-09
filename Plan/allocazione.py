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
    idRisorsa_listaArticoli =  request.GET.get("articoli",False)
    idLocation =  request.GET.get("location",False)

    #ricerca articoli assegnati alla risorsa idRisorsa_listaArticoli
    if idRisorsa_listaArticoli:

        resource = Resource.objects.get(id=idRisorsa_listaArticoli)
        articoli = Anagrafica.objects.filter(Q(risorsa_1= idRisorsa_listaArticoli) | Q(risorsa_2= idRisorsa_listaArticoli) | Q(risorsa_3= idRisorsa_listaArticoli) )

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

        #seleziona solo gli articoli di livello 1
        startDay = dt.fromisocalendar(isocal[currentWeek][0],isocal[currentWeek][1],1)
        stopDay = dt.fromisocalendar(isocal[currentWeek][0],isocal[currentWeek][1],7)
        
        ordini = Ordine.objects.filter(data_scadenza__range = [startDay, stopDay]) \
        .filter(~Q(appendice='0')) \
        .filter(~Q(stato = "CON")) \
        .filter(~Q(stato = "ANN")) \
        .values_list("rif_ordine", flat=True)

        listArticoli_1 = Anagrafica.objects.filter(risorsa_1 = idRisorsa_listaArticoli).values_list("articolo", flat=True)
        listArticoli_2 = Anagrafica.objects.filter(risorsa_2 = idRisorsa_listaArticoli).values_list("articolo", flat=True)
        listArticoli_3 = Anagrafica.objects.filter(risorsa_3 = idRisorsa_listaArticoli).values_list("articolo", flat=True)
        listArticoli_none = Anagrafica.objects.filter(location = idLocation).values_list("articolo", flat=True)
        #TODO: non assegnati non funzionanti
        anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")

        resa_oraria = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
        fResa = float(resa_oraria.valore)

        articoli_1 = Linea.objects.filter(data_scadenza__range = [startDay, stopDay], rif_ordine__in = ordini) \
            .filter(~Q(annullata=True)) \
            .filter(~Q(duplicata=True)) \
            .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
            .filter(articolo__in = listArticoli_1) \
            .values("articolo","variante","data_scadenza", "prezzo_ea", "qta") \
            .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
            .annotate(prezzoLinea= F('qta') * F('prezzoFloat') ) \
            .annotate(location = Subquery(anag)) \
            .values('location', 'articolo', 'variante', 'qta') \
            .annotate(qtaSum = Sum('qta')) \
            .annotate(sumPrezzo= Sum('prezzoLinea')) \
            .annotate(tempo = F('sumPrezzo')/fResa) 

        articoli_2 = Linea.objects.filter(data_scadenza__range = [startDay, stopDay], rif_ordine__in = ordini) \
            .filter(~Q(annullata=True)) \
            .filter(~Q(duplicata=True)) \
            .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
            .filter(articolo__in = listArticoli_2) \
            .values("articolo","variante","data_scadenza", "prezzo_ea", "qta") \
            .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
            .annotate(prezzoLinea= F('qta') * F('prezzoFloat') ) \
            .annotate(location = Subquery(anag)) \
            .values('location', 'articolo', 'variante', 'qta') \
            .annotate(qtaSum = Sum('qta')) \
            .annotate(sumPrezzo= Sum('prezzoLinea')) \
            .annotate(tempo = F('sumPrezzo')/fResa) 
        
        articoli_3 = Linea.objects.filter(data_scadenza__range = [startDay, stopDay], rif_ordine__in = ordini) \
            .filter(~Q(annullata=True)) \
            .filter(~Q(duplicata=True)) \
            .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
            .filter(articolo__in = listArticoli_3) \
            .values("articolo","variante","data_scadenza", "prezzo_ea", "qta") \
            .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
            .annotate(prezzoLinea= F('qta') * F('prezzoFloat') ) \
            .annotate(location = Subquery(anag)) \
            .values('location', 'articolo', 'variante', 'qta') \
            .annotate(qtaSum = Sum('qta')) \
            .annotate(sumPrezzo= Sum('prezzoLinea')) \
            .annotate(tempo = F('sumPrezzo')/fResa) 
        
        articoli_none = Linea.objects.filter(data_scadenza__range = [startDay, stopDay], rif_ordine__in = ordini) \
            .filter(~Q(annullata=True)) \
            .filter(~Q(duplicata=True)) \
            .filter(Q(appendice__contains='T') | Q(appendice__contains='R')) \
            .filter(articolo__in = listArticoli_none) \
            .values("articolo","variante","data_scadenza", "prezzo_ea", "qta") \
            .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
            .annotate(prezzoLinea= F('qta') * F('prezzoFloat') ) \
            .annotate(location = Subquery(anag)) \
            .values('location', 'articolo', 'variante', 'qta') \
            .annotate(qtaSum = Sum('qta')) \
            .annotate(sumPrezzo= Sum('prezzoLinea')) \
            .annotate(tempo = F('sumPrezzo')/fResa) 
        
        #articoli 
        articoli = {}
        articoli['1'] = articoli_1
        articoli['2'] = articoli_2
        articoli['3'] = articoli_3
        articoli['none'] = articoli_none

        #calcolo somma delle ore
        oreTotali = {}
        oreTotali['1'] = articoli_1.values('tempo').aggregate(ore=Sum('tempo'))
        oreTotali['2'] = articoli_2.values('tempo').aggregate(ore=Sum('tempo'))
        oreTotali['3'] = articoli_3.values('tempo').aggregate(ore=Sum('tempo'))
        oreTotali['none'] = articoli_none.values('tempo').aggregate(ore=Sum('tempo'))
    

        return render(request, "Plan/allocazione/uxArticoli.html", {"articoli":articoli,"resource":resource, "oreTotali":oreTotali})


    allocazioni = AllocazionePersonale.objects.all()

    context = {
        "site": "Metodo",
        "app": "PLAN",
        'allocazioni': allocazioni,
    }

    return render(request, "Plan/allocazione/tplGestionePostazioni.html", context)

def rangeofdates(startdate, enddate):
    for n in range(int ((enddate - startdate).days)+1):
        yield startdate + datetime.timedelta(n)