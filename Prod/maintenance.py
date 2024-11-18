from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *
from .orders import *
from .migrateDb import *
import os
import logging
from django.db.models import Q,F, Value, FloatField, Max
from django.db.models.functions import Extract, ExtractWeek, ExtractYear, Cast, Trim, Replace

loggerScheduler = logging.getLogger('schedule')
loggerError = logging.getLogger('metodo')


def scMaintenance():
    #Aggiorna il databse anagrafica

    loggerMetodo.info('AVVIO MANUALE: AGGIORNAMENTO ANAGRAFICA') 

    #strippo le stringe e comparo i prezzi
    anaAll = Anagrafica.objects.all()
    for a in anaAll:
        a.articolo = a.articolo.strip()
        l = Linea.objects.filter(articolo = a.articolo).aggregate( prezzo_max = Max(Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField())) )
        a.prezzo = l['prezzo_max']
        a.save()

    # se articolo non esiste
    ana = Anagrafica.objects.values_list('articolo',flat=True)
    ll = Linea.objects.filter(~Q(articolo__in=ana)).values('articolo','prezzo_ea').distinct()
    

    for l in ll:
        a = Anagrafica(articolo=l['articolo'], prezzo = float(l['prezzo_ea'].replace(",",".")))
        a.save()
    
    #remove duplicates
    
    for a in anaAll.reverse():
        if Anagrafica.objects.filter(articolo = a.articolo).count() > 1:
            a.delete()

    loggerMetodo.info('AVVIO MANUALE: FINE AGGIORNAMENTO ANAGRAFICA') 
    
   
