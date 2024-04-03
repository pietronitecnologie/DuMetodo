from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum
import zipfile
import os
import datetime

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


    if request.POST:
        #filter the search
        stato = request.POST.get('state',None)
        urgenza = request.POST.get('priority',None)
        reparto = request.POST.get('location',None)
        rif = request.POST.get('order', None)
        articolo = request.POST.get('article', None)
        dtsFrom = request.POST.get('dtSFrom', None)
        dtsTo = request.POST.get('dtSTo', None)
        dtcFrom = request.POST.get('dtCFrom', None)
        dtcTo = request.POST.get('dtCTo', None)

        ordini = Ordine.objects
        if stato:
            ordini = ordini.filter(stato = stato)
        
        if urgenza: 
            ordini = ordini.filter(urgenza = urgenza)

        if reparto: 
            ordini = ordini.filter(location__area = reparto)

        if rif: 
            ordini = ordini.filter(rif_ordine__contains = rif)

        if articolo: 
            ordini = ordini.filter(linee__articolo__contains = articolo)
    
        if dtsFrom and dtsTo:
            ordini = ordini.filter(data_scadenza__range = [dtsFrom, dtsTo])

        if dtcFrom and dtcTo:
            ordini = ordini.filter(data_scadenza__range = [dtcFrom, dtcTo])

        ordini = ordini.annotate(totale = Sum('linee__qta'))
        
    else:
        ordini = []


     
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
    
    nota = request.POST.get("nota", None)
    if nota:
        n = Note(user=request.user, testo=nota)
        n.save()
        rif = request.POST.get("ordine", None)
        ordine = ordine = Ordine.objects.get(rif_ordine= rif)
        ordine.note.add(n)

        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Modal Ordine',
            'ordine': ordine,
            'action': 'note',
        }
        return render(request, template_name='Ordini/uxReply.html', context=context)

    rif = request.GET.get('order', None)
    if rif:
        ordine = Ordine.objects.get(rif_ordine= rif)
        tracce = Tracciabilita.objects.filter(rif_ordine__rif_ordine = rif)
    else:
        ordine = {}
        tracce = []

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Modal Ordine',
        'ordine': ordine,
        'tracce': tracce,
    }

    print = request.GET.get("print", None)
    if print:
        context['action'] = 'ordine'
        return render(request, template_name='tplPrint.html', context=context)
    else:
        return render(request, template_name='Ordini/mdlOrdine.html', context=context)

@user_passes_test(isGeko)
@login_required
def vwloadOrders(request):
    ordine = []
    
    
    files = request.FILES.getlist('files', None)
    print(files)
    if files:
        data = parseOrderFromFiles(files)
        for d in data:
            #02042024
            data_scadenza = datetime.datetime.strptime(d['Data consegna'].strip(), "%d%m%Y") 
            
            insertLinea(ordine=d['N.ro Ordine'].strip(), data_consegna=None, data_scadenza=data_scadenza, anno=d['Periodo riferimento'].strip(), articolo=d['Cod. Articolo'].strip(), 
                        qta=d['Quantita'].strip(), prezzo_ea=d['Prezzo finale'].strip(), variante=d['Variante'].strip(), sconto=d['Sconto unitario'].strip(), 
                        magazzino='', cliente='', serie=d['Serie numerazione'].strip(), n_riga=d['N.ro prog. riga'].strip(), stato='INS')
        
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Carica Ordini',
        'ordine': ordine,
    }
    return render(request, template_name='Ordini/tplLoadOrder.html', context=context)

@user_passes_test(isGeko)
@login_required
def setOrdine(request):
    rif = request.GET.get("ordine", None)
    action = request.GET.get("a", None)
    ordine = Ordine.objects.get(rif_ordine= rif)
    
    if action == 'stato':
        ordine.stato = request.GET.get('s')
        ordine.save()

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Set Ordini',
        'ordine': ordine,
    }
    return render(request, template_name='Ordini/uxReply.html', context=context)

def insertLinea(ordine, data_consegna, data_scadenza, anno, articolo, qta, prezzo_ea, variante, sconto, magazzino, cliente, serie, n_riga, stato):
    try:
        l = Linea.objects.get(articolo=articolo, qta = qta, prezzo_ea=prezzo_ea, variante = variante, sconto_uni = sconto, magazzino = magazzino, cliente = cliente, serie=serie, n_riga=n_riga)
    except:
        l = Linea(articolo=articolo, qta = qta, prezzo_ea=prezzo_ea, variante = variante, sconto_uni = sconto, magazzino = magazzino, cliente = cliente, serie=serie, n_riga=n_riga)
        l.save()
    try:
        ord = Ordine.objects.get(rif_ordine=ordine, anno=anno)
        ord.data_consegna = data_consegna
        ord.data_scadenza = data_scadenza
        ord.anno = anno
        ord.stato = stato
        ord.linee.add(l)
        ord.save()
    except:
        ord, created = Ordine.objects.get_or_create(rif_ordine=ordine,data_consegna = data_consegna, data_scadenza = data_scadenza, anno = anno, stato = stato)
        ord.linee.add(l)
        ord.save()
    return

def parseOrderFromFiles(files):
    data = []
    for file in files:
        lines = file.readlines()
        if lines:
            headers = lines[0].decode('utf-8').strip().split('@')
            for line in lines[1:]:
                data_dict = {}
                values = line.decode('utf-8').strip().split('@')
                for i in range(len(headers)):
                    data_dict[headers[i]] = values[i]
                data.append(data_dict)

    return data
