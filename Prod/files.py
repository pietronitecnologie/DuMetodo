from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery
import os
import logging

from Metodo import settings
from .models import *
from django.shortcuts import redirect


loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')
loggerOrdini = logging.getLogger('ordini')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
def vwCreaPhoto(request):

    if request.method == 'POST':
        file = request.FILES.get('file')
        rif_ordine = request.POST.get('rif_ordine')
        anno = request.POST.get('anno')
        serie = request.POST.get('serie')
        appendice = request.POST.get('appendice')
        
        if file and rif_ordine:
            FileOrdini.objects.create(
                file=file,
                rif_ordine=rif_ordine,
                anno=anno,
                serie=serie,
                appendice=appendice
            )

            return redirect('ListaFoto')  # Redirect to a page showing the uploaded files
    
    if request.method == 'GET':
        pass
        
        
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Carica Foto',

    }
    return render(request, template_name='Tracciabilita/Foto/tplCrea.html', context=context)


@user_passes_test(isGeko)
def vwListaPhoto(request):

    if request.POST:
        #filter the search
        rif = request.POST.get('order', None)
        serie = request.POST.get('serie', None)
        anno = request.POST.get('anno', None)
        appendice = request.POST.get('appendice', None)
        dtFrom = request.POST.get('dataInserimentoFrom', None)
        dtTo = request.POST.get('dataInserimentoTo', None)

        files = FileOrdini.objects

        if rif:
            files = files.filter(rif_ordine__contains = rif)
        if dtFrom and dtTo:
            files = files.filter(data_inserimento__range = [dtFrom,dtTo])
        if serie:
            files = files.filter(serie__contains = serie)
        if anno:
            files = files.filter(anno__contains = anno)
        if appendice:
            files = files.filter(appendice__contains = appendice)

    else:
        files = FileOrdini.objects.filter(data_inserimento__range=[datetime.datetime.today() -datetime.timedelta(days=2), datetime.datetime.today() + datetime.timedelta(days=1)])

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Foto',
        'files': files

    }
    return render(request, template_name='Tracciabilita/Foto/tplLista.html', context=context)