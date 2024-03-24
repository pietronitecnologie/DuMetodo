from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
@login_required
def vwListaOrdini(request):
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Ordini',
    }

    return render(request, template_name='Ordini\\tplLista.html', context=context)


@user_passes_test(isGeko)
@login_required
def vwOrdine(request):

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Modal Ordine',
    }

    return render(request, template_name='Ordini\\mdlOrdine.html', context=context)