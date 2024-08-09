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
    #duplicated lines - set duplicata flag.
    lineeDuplicate = Linea.objects.values('rif_ordine','serie','appendice','anno','n_riga','articolo','variante','qta').annotate(Count('n_riga')).filter(n_riga__count__gt =1)
    
    for l in lineeDuplicate:
        linee = Linea.objects.filter(rif_ordine = l['rif_ordine'], serie = l['serie'], anno = l['anno'], appendice = l['appendice'], n_riga = l['n_riga'] )
        for linea in linee:
            linea.duplicata = True
            linea.save()



