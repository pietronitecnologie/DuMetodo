from django.shortcuts import render
from .forms import TracciabilitaForm
from .models import Tracciabilita, Stored_Item, Ordine, Linea
from Plan.models import Location, Asset, Coding
import uuid 

import datetime

ARTICOLO_BATTERIE = "DMGBT-12V"

def vwProductionHome(request):
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Production Home'
    }

    return render(request, template_name='tplProductionHome.html', context=context)


def vwTracciaBatteria(request):
    if request.method == "POST":
        state = True
        error = ''

        data = request.POST
        codice = data.get("codice")
        ordine = data.get('ordine')
        data_cst = data.get('data')
        data_inserimento = datetime.datetime.now()
        chiave = data.get('radioChiave')
        location = data.get('location')

        #retrieve order
        try:
            rOrdine = Ordine.objects.get(rif_ordine = ordine)
        except: 
            rOrdine = False
        #retrieve linea and location
        linea = Linea.objects.get(articolo=ARTICOLO_BATTERIE)
        location = Location.objects.get(path__code = location)
        
        
        #retrieve or create codice
        try:
            coding = Coding.objects.get(internalCode = codice)
            if chiave == "IN":
                state = False
                error = "Codice esistente, ingresso non possibile."
        except:
            coding = Coding(internalCode = codice)
            coding.save()
                
        if state:    
            #create item
            item = Stored_Item(codice = coding, linea = linea, data_in=data_inserimento)
            item.save()

        if state:
            #create traccia
            if rOrdine:
                tr = Tracciabilita(stored_item = item, rif_ordine=rOrdine, data = data_cst, chiave = chiave, valore = "", location=location)
            else:
                tr = Tracciabilita(stored_item = item, data = data_cst, chiave = chiave, valore = "", location=location) 
            tr.save()

        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Production Home',
            'action':'saveBatteria',
            'error': error,
            'result': 'Success' if state else 'Error' 
        }
        

    if request.method == "GET":
        codice = request.GET.get('codice', None)
        locations = Location.objects.all()
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Production Home',
            'action':'createBatteria',
            'now': datetime.datetime.now(),
            'codice': codice,
            'locations': locations
        }

    return render(request, template_name='tplTraceBatterie.html', context=context)

def vwListBatterie(request):
    traces = Tracciabilita.objects.filter(stored_item__linea__articolo = ARTICOLO_BATTERIE)
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Production Home',
        'action':'listBatterie',
        'traces': traces
    }
    return render(request, template_name='tplListaBatterie.html', context=context)


#Function scheduled every 8 hours
def scItems():
    pass

def genCodiceBatteria(request):
    radix = request.GET.get('radix', None)
    extension = uuid.uuid4().hex[:6].upper()
    context = {
            'action':'genCodiceBatteria',
            'codice': radix+extension
            }
    return render(request, template_name='uxReply.html', context=context)
    