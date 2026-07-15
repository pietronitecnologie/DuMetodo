from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from .forms import TracciabilitaForm, PosticipoScadenzaOrdineForm
from .models import Tracciabilita, Stored_Item, Ordine, Linea, Configuration, WorkOrderTraccia, StoricoScadenza
from Plan.models import Location, Asset, Coding, Annunci
import uuid
import xlsxwriter
import datetime
from django.db.models import Max, Q
from Plan.views import index
from django.contrib.auth.decorators import login_required, user_passes_test

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

def vwProductionHome(request):
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Production Home'
    }

    return render(request, template_name='tplProductionHome.html', context=context)


def vwAnnuncioGeko(request):
    annunci = []
    if request.user.is_authenticated and isGeko(request.user):
        soglia = datetime.datetime.now() - datetime.timedelta(days=1)
        annunci = Annunci.objects.filter(active=True).filter(Q(permanente=True) | Q(activatedAt__gte=soglia))

    context = {"annunci": annunci}
    return render(request, 'annuncioGeko.html', context)


@login_required
def posticipa_scadenza_ordine(request, ordine_id):
    """View per posticipare la data di scadenza di un ordine mantenendo lo storico"""
    ordine = get_object_or_404(Ordine, pk=ordine_id)
    
    if request.method == 'POST':
        form = PosticipoScadenzaOrdineForm(request.POST)
        if form.is_valid():
            nuova_data = form.cleaned_data['nuova_data_scadenza']
            motivo = form.cleaned_data.get('motivo', '')
            
            # Salva nello storico solo se c'è una data precedente
            if ordine.data_scadenza:
                StoricoScadenza.objects.create(
                    ordine=ordine,
                    data_scadenza_precedente=ordine.data_scadenza,
                    data_scadenza_nuova=nuova_data,
                    utente=request.user,
                    motivo=motivo
                )
            
            # Aggiorna la data di scadenza
            ordine.data_scadenza = nuova_data
            ordine.save()
            
            return redirect('ListaOrdini')
    else:
        initial_data = {}
        if ordine.data_scadenza:
            initial_data['nuova_data_scadenza'] = ordine.data_scadenza
        form = PosticipoScadenzaOrdineForm(initial=initial_data)
    
    # Recupera lo storico
    storico = StoricoScadenza.objects.filter(ordine=ordine).order_by('-data_modifica')
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': f'Posticipa Scadenza - Ordine {ordine}',
        'ordine': ordine,
        'form': form,
        'storico': storico
    }
    
    return render(request, 'Prod/tplPosticipoScadenzaOrdine.html', context)


@login_required
def storico_scadenze_ordine(request, ordine_id):
    """View per visualizzare lo storico delle scadenze di un ordine"""
    ordine = get_object_or_404(Ordine, pk=ordine_id)
    storico = StoricoScadenza.objects.filter(ordine=ordine).order_by('-data_modifica')
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': f'Storico Scadenze - Ordine {ordine}',
        'ordine': ordine,
        'storico': storico
    }
    
    return render(request, 'Prod/tplStoricoScadenzeOrdine.html', context)

