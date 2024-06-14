from http.client import TEMPORARY_REDIRECT
from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery

import logging
from .models import *
from .mailing import sendEmail
from django.http import HttpResponse



loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')
loggerOrdini = logging.getLogger('ordini')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
def vwDDT(request):
    ddts = DocumentiTrasporto.objects.filter(inviato=False)
    ddtFile = []
    if request.POST:
        noDDT = request.POST.get('noDDT', False)
        for d in ddts:
            cfr = f"linea_{d.pk}"
            if request.POST.get(cfr, False):
                 d.no_ddt = noDDT
                 d.data_ddt = datetime.date.today()
                 #d.inviato = True #TODO: decommentare per salvare i data in db
                 d.save()
                 ddtFile.append(d)

        fileResponse = generateFile(ddtFile)
        return fileResponse  #TODO: inviare il file invece di salvarlo.
        
        

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Genera File Tecnico',
        'ddts': ddts,
    }
    return render(request, template_name='Ordini/tplDDT.html', context=context)


def generateFile(ddts):
     #genero file consegna per DMG
        filename = f"consegnaDMG.txt"
        content = ""
        testata = "T+R"
        for l in ddts:
            content += f"{testata}@3649@{l.data_ddt}@{l.no_ddt}@{l.articolo}@{l.variante}@{l.qta}@{l.anno}.{l.serie}.{l.rif_ordine}.{l.n_riga}@1\r\n" 
            testata = "RIG"
                
        response = HttpResponse(content, content_type='text/plain')
        response['Content-Disposition'] = 'attachment; filename={0}'.format(filename)
        return response