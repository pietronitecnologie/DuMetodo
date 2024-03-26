from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
@login_required
def vwListaOrdini(request):
    #filters data
    stati = LIST_STATUS
    urgenze = LIST_URGENZA
    reparti = Location.objects.all()

    #filter the search
    stato = request.POST.get('state',None)
    if stato:
        ordini = Ordine.objects.filter(stato = stato)
    
    urgenza = request.POST.get('priority',None)
    if urgenza:
        ordini = ordini.filter(urgenza = urgenza)


     
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Ordini',
        'stati': stati,
        'ordini': ordini,
        'reparti': reparti,
        'urgenze': urgenze,
    }

    return render(request, template_name='Ordini/tplLista.html', context=context)


@user_passes_test(isGeko)
@login_required
def vwOrdine(request):

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Modal Ordine',
    }

    return render(request, template_name='Ordini/mdlOrdine.html', context=context)