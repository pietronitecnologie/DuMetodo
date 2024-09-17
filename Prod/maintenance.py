from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *
from .orders import *
from .migrateDb import *
from django.db.models import Q,F, Count
import os
import logging

loggerScheduler = logging.getLogger('schedule')
loggerError = logging.getLogger('metodo')


def scMaintenance():
    #check order consistencey
    ordini = Ordine.objects.filter(data_scadenza__range=[datetime.datetime.today(),datetime.datetime.today() + datetime.timedelta(days=15)])
    for o in ordini:
        linee = Linea.objects.filter(rif_ordine=o.rif_ordine, anno=o.anno, serie=o.serie, appendice=o.appendice)
        maxDate = linee[0].data_inserimento.date()
        for l in linee:
            if l.data_inserimento:
                if l.data_inserimento.date() > maxDate:
                    maxDate = l.data_inserimento.date()
        for l in linee:
            if l.data_inserimento:
                if l.data_inserimento.date() < maxDate:
                    if not l.duplicata:
                        print(o.rif_ordine)
   
