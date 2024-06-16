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

        fileResponse = generateFile(ddtFile, noDDT)
        return fileResponse  #TODO: inviare il file invece di salvarlo.
        
        

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Genera File Tecnico',
        'ddts': ddts,
    }
    return render(request, template_name='Ordini/tplDDT.html', context=context)


def generateFile(ddts, noDDT):
     #genero file consegna per DMG

        filename = f"DDA_3649_{datetime.date.today().year}_{noDDT}.txt"
        content = ""
        testata = "T+R"
        for l in ddts:
            #format variante
            if l.variante:
                var = l.varainte
            else:
                 var = ''

            #format qta
            qta = str(l.qta).replace(".0","")
            qta = qta.replace(".",",")

            content += f"{testata}@3649@{l.data_ddt}@{l.no_ddt}@{l.articolo}@{var}@{qta}@"
            content +=f"{l.anno}.{l.serie.lstrip('0')}.{l.rif_ordine.lstrip('0')}"
            if l.appendice != '0':
                 content+= f".{l.appendice.lstrip('0')}"
            
            content+= f".{l.n_riga.lstrip('0')},00@1\r\n" 
            
            testata = "RIG"
                
        response = HttpResponse(content, content_type='text/plain')
        response['Content-Disposition'] = 'attachment; filename={0}'.format(filename)
        return response