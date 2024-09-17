from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery, Max
import os
import datetime
import logging
from .models import *
from .mailing import sendEmail
from django.http import HttpResponse
import xlsxwriter

loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')
loggerOrdini = logging.getLogger('ordini')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwInventario(request):
    
    if request.POST:
        articolo = request.POST.get('articolo', False)
        variante = request.POST.get('variante', False)
        qta = request.POST.get('qta', False)
        data = datetime.datetime.now()

        dati = [articolo, variante, qta, data]

        context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Inventario',
        'dati': dati,
        }

        return render(request, template_name='Inventario/uixLista.html', context=context)


    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Inventario',
    }

    return render(request, template_name='Inventario/tplInventario.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwAddInventario(request):
    
    articolo = request.POST.get('articolo', False)
    variante = request.POST.get('variante', False)
    qta = request.POST.get('qta', False)
    data = datetime.datetime.now()

    item = Inventario(articolo=articolo, variante = variante, qta = qta, data= data)
    item.save()

    dati = Inventario.objects.all().order_by('-data')

    context = {
    'site': 'METODO',
    'app': 'Production',
    'pageTitle':'Inventario',
    'dati': dati,
    }

    return render(request, template_name='Inventario/uixLista.html', context=context)

