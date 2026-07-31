from django.conf import settings
from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from .forms import TracciabilitaForm, CambiaOrdineForm
from .models import Tracciabilita, Stored_Item, Ordine, Linea, Configuration, WorkOrderTraccia, StoricoScadenza
from Plan.models import Location, Asset, Coding, Annunci
import uuid
import xlsxwriter
import datetime
from django.db import transaction
from django.db.models import Max, Q
from django.contrib import messages
from Plan.views import index
from django.contrib.auth.decorators import login_required, user_passes_test

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()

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


@user_passes_test(lambda u: isGeko(u) or isGekoAdmin(u))
@login_required
def vwCambiaOrdine(request, ordine_id):
    """View per cambiare numero, serie, appendice e data di scadenza di un ordine,
    propagando le stesse modifiche a tutte le linee della commessa in modo che
    ordine e linee restino coerenti tra loro."""
    ordine = get_object_or_404(Ordine, pk=ordine_id)

    # Le linee della commessa sono legate all'ordine solo tramite la chiave
    # rif_ordine/serie/appendice/anno (non c'è una FK), quindi vanno individuate
    # con gli stessi valori attuali dell'ordine prima di qualsiasi modifica.
    linee_correlate = Linea.objects.filter(
        rif_ordine=ordine.rif_ordine,
        serie=ordine.serie,
        appendice=ordine.appendice,
        anno=ordine.anno,
    )

    if request.method == 'POST':
        form = CambiaOrdineForm(request.POST)
        if form.is_valid():
            nuovo_rif_ordine = form.cleaned_data['rif_ordine']
            nuova_serie = form.cleaned_data['serie']
            nuova_appendice = form.cleaned_data['appendice']
            nuova_data_scadenza = form.cleaned_data['data_scadenza']
            motivo = form.cleaned_data.get('motivo', '')

            conflitto = Ordine.objects.filter(
                rif_ordine=nuovo_rif_ordine,
                serie=nuova_serie,
                appendice=nuova_appendice,
                anno=ordine.anno,
            ).exclude(pk=ordine.pk).exists()

            if conflitto:
                form.add_error(None, "Esiste già un altro ordine con lo stesso Numero/Serie/Appendice per l'anno %s." % ordine.anno)
            else:
                n_linee = linee_correlate.count()
                vecchia_data_scadenza = ordine.data_scadenza

                with transaction.atomic():
                    linee_correlate.update(
                        rif_ordine=nuovo_rif_ordine,
                        serie=nuova_serie,
                        appendice=nuova_appendice,
                        data_scadenza=nuova_data_scadenza,
                    )

                    if vecchia_data_scadenza and vecchia_data_scadenza != nuova_data_scadenza:
                        StoricoScadenza.objects.create(
                            ordine=ordine,
                            data_scadenza_precedente=vecchia_data_scadenza,
                            data_scadenza_nuova=nuova_data_scadenza,
                            utente=request.user,
                            motivo=motivo or 'Cambio ordine (numero/serie/appendice)'
                        )

                    ordine.rif_ordine = nuovo_rif_ordine
                    ordine.serie = nuova_serie
                    ordine.appendice = nuova_appendice
                    ordine.data_scadenza = nuova_data_scadenza
                    ordine.save()

                messages.success(request, f"Ordine aggiornato: {n_linee} linee correlate allineate ai nuovi dati.")
                return redirect('ListaOrdini')
    else:
        form = CambiaOrdineForm(initial={
            'rif_ordine': ordine.rif_ordine,
            'serie': ordine.serie,
            'appendice': ordine.appendice,
            'data_scadenza': ordine.data_scadenza,
        })

    storico = StoricoScadenza.objects.filter(ordine=ordine).order_by('-data_modifica')

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': f'Cambia Ordine - {ordine}',
        'ordine': ordine,
        'form': form,
        'linee_correlate': linee_correlate,
        'n_linee_correlate': linee_correlate.count(),
        'storico': storico,
    }

    return render(request, 'Prod/tplCambiaOrdine.html', context)

