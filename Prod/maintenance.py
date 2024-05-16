from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *
from .orders import *
from .migrateDb import *
from django.db.models import Q,F
import os
import logging

loggerScheduler = logging.getLogger('schedule')
loggerError = logging.getLogger('metodo')


def scMaintenance():
    #remove duplicated orders
    ords = Ordine.objects.all()
    for o in ords:
        if Ordine.objects.filter(rif_ordine = o.rif_ordine, anno=o.anno, serie=o.serie, appendice = o.appendice).count() > 1:
            o.delete()

    #remove duplicated tracciabilita
    trcc = Tracciabilita.objects.all()
    for t in trcc:
        if Tracciabilita.objects.filter(rif_ordine = t.rif_ordine, chiave=t.chiave, valore=t.valore, data=t.data).count() > 1:
            t.delete()
