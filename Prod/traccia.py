from pickle import FALSE
from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render, redirect
from .forms import TracciabilitaForm
from .models import Check, Reclami, Tracciabilita, Stored_Item, Ordine, Linea, Configuration, WorkOrderTraccia, ControlloQlta, Test, DisplayTest
from Plan.models import Location, Asset, Coding
import uuid 
import xlsxwriter
import datetime
from django.db.models import Max, Count
from Plan.views import index
from django.contrib.auth.decorators import login_required, user_passes_test
import datetime
import logging
import re
from django.template.loader import render_to_string

loggerScheduler = logging.getLogger('schedule')
loggerError = logging.getLogger('metodo')

try:
    ARTICOLO_BATTERIE = Configuration.objects.get(chiave='ARTICOLO_TRACCIA_BATTERIE').valore
except:
    ARTICOLO_BATTERIE = ''

try:
    ARTICOLO_CAVI = Configuration.objects.get(chiave='ARTICOLO_TRACCIA_CAVI').valore
except:
    ARTICOLO_CAVI = ''

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()


@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwListaQlta(request):

    if request.POST:
        #filter the search
        ordine = request.POST.get('ordine', None)
        dtFrom = request.POST.get('dataInserimentoFrom', None)
        dtTo = request.POST.get('dataInserimentoTo', None)
        codiceProdotto = request.POST.get('codiceProdotto', None)

        controlli = ControlloQlta.objects

        if ordine: 
            controlli = controlli.filter(ordine__contains = ordine)

        if codiceProdotto: 
            controlli = controlli.filter(codiceProdotto__contains = codiceProdotto)

        if dtFrom and dtTo:
            controlli = controlli.filter(data_inserimento__range = [dtFrom, dtTo])
        
    else:
        controlli = []


     
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Controlli Qualita',
        'controlli': controlli,
    }

    return render(request, template_name='Tracciabilita/Qualita/tplLista.html', context=context)

@user_passes_test(isGeko)
@login_required
def vwControlloQlta(request):
    if request.method == "POST":
        trr = []
        state = True
        error = ''
        tr = ''
        data = request.POST
        data_inserimento = data.get('data_inserimento')
        ordine = data.get('ordine')
        codiceProdotto = data.get('codiceProdotto')
        qtaInOrdine = data.get('qtaInOrdine')
        idTest = data.get('idTest')
        distinta = data.get('distinta', False)
        disegno = data.get('disegno', False)
        nTest = Test.objects.get(id=int(idTest))
        
        for c in nTest.checks.all() :
            campione = data.get(f'qtaControllo_{c.id}', None)
            ko = data.get(f'qtaKo_{c.id}', None)

            if campione and ko:
                tr = ControlloQlta(ordine=ordine.zfill(7), campione = campione, ko = ko, codiceProdotto=codiceProdotto, check_rif=c, data_inserimento = data_inserimento, qtaInOrdine=qtaInOrdine)
                tr.save()
                trr.append(tr)

        #Inserisco controllo distinta e disegno
        if nTest.checkDisegno:
            check = Check.objects.get(id=9)
            ret = "Assente"
            if disegno == 'on':
                ret = "Presente"
            tr = ControlloQlta(ordine=ordine.zfill(7), check_rif=check, campione = '0', ko = ret, codiceProdotto=codiceProdotto,  data_inserimento = data_inserimento)
            tr.save()
        if nTest.checkDistinta:
            check = Check.objects.get(id=8)
            ret = "Assente"
            if distinta == 'on':
                ret = "Presente"
            tr = ControlloQlta(ordine=ordine.zfill(7), check_rif=check, campione = '0', ko = ret, codiceProdotto=codiceProdotto,  data_inserimento = data_inserimento)
            tr.save()

        test = Test.objects.all()
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Controllo Qualita',
            'action':'saveBatteria',
            'error': error,
            'result': 'Success' if state else 'Error',
            'traccia': trr,
            'test': test
        }
    
    if request.GET.get('idTest'):
        test = Test.objects.get(id = int(request.GET.get('idTest')))

        context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Controllo Qualita',
        'test': test
        }

        return render(request, template_name='Tracciabilita/Qualita/uxReply.html', context=context) 

    if request.method == "GET":

        test = Test.objects.all()

        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Controllo Qualita',
            'now': datetime.datetime.now(),
            'test': test
        }

    return render(request, template_name='Tracciabilita/Qualita/tplCrea.html', context=context)    

@user_passes_test(isGeko)
@login_required
def vwCreaTraccia(request):
    if request.method == "POST":
        state = True
        error = ''
        tr = ''
        data = request.POST
        codice = data.get("codice")
        ordine = data.get('ordine').zfill(7)
        data_cst = data.get('data')
        data_inserimento = datetime.datetime.now()
        chiave = data.get('chiave')
        valore = data.get('valore')
        location = data.get('location')

        #retrieve order
        try:
            #TODO:gestire la stringa ordine per le casistiche serie.ordine-appendice -> ordine
            rOrdine = Ordine.objects.filter(rif_ordine__contains = ordine).first()
        except: 
            rOrdine = False

        location = Location.objects.get(path__code = location)
        
        #retrieve or create codice
        try:
            coding = Coding.objects.get(internalCode = codice)
            error = "Codice esistente."
            state = False
        except:
            coding = Coding(internalCode = codice)
            coding.save()
                
        if state:    
            #create item
            item = Stored_Item(codice = coding, data_in=data_inserimento)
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
            'pageTitle':'Crea Tracciatura',
            'action':'saveBatteria',
            'error': error,
            'result': 'Success' if state else 'Error',
            'traccia': tr
        }
        

    if request.method == "GET":
        codice = request.GET.get('codice', False)
        ordine = request.GET.get('ordine', False)
        chiave = request.GET.get('chiave', False)
        valore = request.GET.get('valore', False)
        locations = Location.objects.all()

        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Crea Tracciatura',
            'now': datetime.datetime.now(),
            'codice': codice,
            'locations': locations,
            'ordine': ordine,
            'chiave': chiave,
            'valore': valore,
        }

    return render(request, template_name='Tracciabilita/Generale/tplCrea.html', context=context)    

@user_passes_test(isGeko)
@login_required
def vwTracciaBatteria(request):
    if request.method == "POST":
        state = True
        error = ''
        tr = ''
        data = request.POST
        codice = data.get("codice")
        ordine = data.get('ordine').zfill(7)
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
        try:
            linea = Linea.objects.get(articolo=ARTICOLO_BATTERIE)
        except:
            linea = Linea(articolo=ARTICOLO_BATTERIE, qta=0, prezzo_ea=0)
            linea.save()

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
            'pageTitle':'Crea Tracciatura Batteria',
            'action':'saveBatteria',
            'error': error,
            'result': 'Success' if state else 'Error',
            'traccia': tr
        }
        

    if request.method == "GET":
        codice = request.GET.get('codice', None)
        locations = Location.objects.all()
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Crea Tracciatura Batteria',
            'action':'createBatteria',
            'now': datetime.datetime.now(),
            'codice': codice,
            'locations': locations
        }

    return render(request, template_name='Tracciabilita/Batterie/tplCrea.html', context=context)

@user_passes_test(isGeko)
@login_required
def vwListaTracce(request):

    traces = Tracciabilita.objects.all()
    
    item = request.POST.get('item', None)
    if item:
        traces = traces.filter(stored_item__codice__internalCode__contains = item)
    
    ordine = request.POST.get('ordine', None)
    if ordine:
        traces = traces.filter(rif_ordine__rif_ordine__contains = ordine)

    if request.GET.get("export", False):
        dataFrom = request.GET.get('dataFrom', (datetime.datetime.today()-datetime.timedelta(days=2)).strftime("%Y-%m-%d"))
        dataTo = request.GET.get('dataTo', datetime.datetime.today().strftime("%Y-%m-%d")) 
    else:
        dataFrom = request.POST.get('dataFrom', (datetime.datetime.today()-datetime.timedelta(days=2)).strftime("%Y-%m-%d"))
        dataTo = request.POST.get('dataTo', datetime.datetime.today().strftime("%Y-%m-%d"))
    
    traces = traces.filter(data__range = [dataFrom,dataTo])


    dataIFrom = request.POST.get('dataInserimentoFrom', None)
    dataITo = request.POST.get('dataInserimentoTo', None)
    if dataIFrom and dataITo:
        traces = traces.filter(data_inserimento__range = [dataIFrom,dataITo])

    if request.GET.get("export", False):
        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ListaTracce.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"N")
        ws.write(0,1,"Codice")
        ws.write(0,2,"Ordine")
        ws.write(0,3,"Data Inserimento")
        ws.write(0,4,"Data")
        ws.write(0,5,"Chiave")
        ws.write(0,6,"Valore")
        ws.write(0,7,"Area")

        for instance in traces:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,row)
            try:
                ws.write(row,1,instance.stored_item.codice.internalCode)
            except:
                ws.write(row,1,"None")
            if instance.rif_ordine:
                ws.write(row,2,instance.rif_ordine.rif_ordine)
            else:
                ws.write(row,2,'')
            ws.write(row,3,instance.data_inserimento,format2)
            ws.write(row,4,instance.data,format2)
            ws.write(row,5,instance.chiave)
            ws.write(row,6,instance.valore)
            ws.write(row,7,instance.location.area)
            row = row +1

        
        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Tracciature',
        'action':'listBatterie',
        'traces': traces,
        'item':item,
        'ordine': ordine,
        'dataFrom': dataFrom,
        'dataTo': dataTo,
        'dataIFrom': dataIFrom,
        'dataITo': dataITo
    }
    return render(request, template_name='Tracciabilita/Generale/tplLista.html', context=context)

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwListBatterie(request):

    traces = Tracciabilita.objects.filter(stored_item__linea__articolo = ARTICOLO_BATTERIE)
    
    item = request.POST.get('item', None)
    if item:
        traces = traces.filter(stored_item__codice__internalCode__contains = item)
    
    ordine = request.POST.get('ordine', None)
    if ordine:
        traces = traces.filter(rif_ordine__rif_ordine__contains = ordine)

    dataFrom = request.POST.get('dataFrom', None)
    dataTo = request.POST.get('dataTo', None)
    if dataFrom and dataTo:
        traces = traces.filter(data__range = [dataFrom,dataTo])

    dataIFrom = request.POST.get('dataInserimentoFrom', None)
    dataITo = request.POST.get('dataInserimentoTo', None)
    if dataIFrom and dataITo:
        traces = traces.filter(data__range = [dataIFrom,dataITo])

    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ListaBatterie.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"N")
        ws.write(0,1,"Codice")
        ws.write(0,2,"Ordine")
        ws.write(0,3,"Data Inserimento")
        ws.write(0,4,"Data Ricarica")
        ws.write(0,5,"Azione")
        ws.write(0,6,"Area")

        for instance in traces:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,row)
            ws.write(row,1,instance.stored_item.codice.internalCode)
            if instance.rif_ordine:
                ws.write(row,2,instance.rif_ordine.rif_ordine)
            else:
                ws.write(row,2,'')
            ws.write(row,3,instance.data_inserimento,format2)
            ws.write(row,4,instance.data,format2)
            ws.write(row,5,instance.chiave)
            ws.write(row,6,instance.location.area)
            row = row +1

        
        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Batterie',
        'action':'listBatterie',
        'traces': traces,
        'item':item,
        'ordine': ordine,
        'dataFrom': dataFrom,
        'dataTo': dataTo,
        'dataIFrom': dataIFrom,
        'dataITo': dataITo
    }
    return render(request, template_name='Tracciabilita/Batterie/tplLista.html', context=context)

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwListCavi(request):

    traces = Tracciabilita.objects.filter(stored_item__linea__articolo = ARTICOLO_CAVI)
    
    item = request.POST.get('item', None)
    if item:
        traces = traces.filter(stored_item__codice__internalCode__contains = item)
    
    ordine = request.POST.get('ordine', None)
    if ordine:
        traces = traces.filter(rif_ordine__rif_ordine__contains = ordine)

    if request.GET.get("export", False):
        dataFrom = request.GET.get('dataFrom', (datetime.datetime.today()-datetime.timedelta(days=2)).strftime("%Y-%m-%d"))
        dataTo = request.GET.get('dataTo', datetime.datetime.today().strftime("%Y-%m-%d")) 
    else:
        dataFrom = request.POST.get('dataFrom', (datetime.datetime.today()-datetime.timedelta(days=2)).strftime("%Y-%m-%d"))
        dataTo = request.POST.get('dataTo', datetime.datetime.today().strftime("%Y-%m-%d"))
    
    traces = traces.filter(data__range = [dataFrom, dataTo])

    dataIFrom = request.POST.get('dataInserimentoFrom', False)
    dataITo = request.POST.get('dataInserimentoTo', False)
    if dataIFrom and dataITo:
        traces = traces.filter(data_inserimento__range = [dataIFrom,dataITo])

    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ListaCavi.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"N")
        ws.write(0,1,"Codice")
        ws.write(0,2,"Ordine")
        ws.write(0,3,"Data Inserimento")
        ws.write(0,4,"Data Lavorazione")
        ws.write(0,5,"Azione")
        ws.write(0,5,"Lunghezza")
        ws.write(0,6,"Area")

        for instance in traces:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            format3 = wb.add_format({'num_format': 'dd/mm/yyyy hh:mm'})
            ws.write(row,0,row)
            ws.write(row,1,instance.stored_item.codice.internalCode)
            if instance.rif_ordine:
                ws.write(row,2,instance.rif_ordine.rif_ordine)
            else:
                ws.write(row,2,'')
            ws.write(row,3,instance.data_inserimento,format2)
            ws.write(row,4,instance.data,format3)
            ws.write(row,5,instance.chiave)
            ws.write(row,5,instance.valore)
            ws.write(row,6,instance.location.area)
            row = row +1

        
        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Cavi',
        'action':'listBatterie',
        'traces': traces,
        'item':item,
        'ordine': ordine,
        'dataFrom': dataFrom,
        'dataTo': dataTo,
        'dataIFrom': dataIFrom,
        'dataITo': dataITo
    }
    return render(request, template_name='Tracciabilita/Cavi/tplLista.html', context=context)

@user_passes_test(isGeko)
@login_required
def vwPrint(request):
    barcode = request.GET.get("barcode", None)
    if barcode:
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Pagina di Stampa',
            'action':'barcode',
            'barcode': barcode
        }

    return render(request, template_name='tplPrint.html', context=context)

#Function scheduled every 8 hours
def scCreateWorkOrders():

    loggerScheduler.info(f"AVVIO GENRAZIONE WORKORDER DA TRACCIATURA")
    
    tracce = Tracciabilita.objects.filter(stored_item__linea__articolo = ARTICOLO_BATTERIE)
    for t in tracce:
        te = Tracciabilita.objects.filter(stored_item__codice__internalCode = t.stored_item.codice.internalCode).order_by('-data')
        if te[0].data.date() <= (datetime.date.today() - datetime.timedelta(115,0,0)):
            exists = WorkOrderTraccia.objects.filter(traccia__stored_item__codice__internalCode = t.stored_item.codice.internalCode).filter(stato="OPN")
            if len(exists) == 0:
                wo = WorkOrderTraccia(traccia = t)
                wo.save()
    loggerScheduler.info(f"FINE GENRAZIONE WORKORDER DA TRACCIATURA")

def wotHandle(request):
    action = request.GET.get("action")             
    if action == 'close':
        id = request.GET.get('id')
        wo = WorkOrderTraccia.objects.get(id = id)
        wo.stato = "CLS"
        wo.save()
    return redirect(index) 
    
def genCodiceBatteria(request):
    radix = request.GET.get('radix', None)
    extension = uuid.uuid4().hex[:6].upper()
    context = {
            'action':'genCodiceBatteria',
            'codice': radix+extension
            }
    return render(request, template_name='Tracciabilita/Batterie/uxReply.html', context=context)

def insertTracciaCavi(request):
    ordine = request.GET.get('ordine', None)
    lottoCavo = request.GET.get('lottoCavo', 'None')
    codiceCavo = request.GET.get('prodotto', '---')
    misura = request.GET.get('misura', None)
    data = request.GET.get('data', None)
    asset = request.GET.get('asset', None)
    location = request.GET.get('location', None)

    try:
        data = datetime.datetime.strptime(data,"%Y/%m/%d,%H:%M:%S")
    except:
        data = datetime.datetime.strptime(data,"%Y/%m/%d")

    anno = str(data.year)

    #GET ASSET
    a = Asset.objects.get(code = asset)

    #GET LOCATION
    l = Location.objects.get(path__code = location)

    #GET ORDINE
    p = re.compile('[0-9]{5}\.([0-9]{7})-[0-9]{4}')
    ret = p.match(ordine)
    if ret:
        ordine= ret.group(1)
    o, created = Ordine.objects.get_or_create(rif_ordine = ordine.zfill(7), anno = anno)

    #check if already inserted
    exists = Tracciabilita.objects.filter(rif_ordine = o, data = data, chiave = codiceCavo, valore = misura)
    
    if not exists:
        #GET ITEM
        articolo = Configuration.objects.get(chiave = "ARTICOLO_TRACCIA_CAVI")
        codeCavi = Configuration.objects.get(chiave = "ITEM_CODE_CAVI") 
        extension = uuid.uuid4().hex[:6].upper()

        code, created = Coding.objects.get_or_create(internalCode = codeCavi.valore+extension)
        code.rawMaterialCode = lottoCavo
        code.save()

        linea, created = Linea.objects.get_or_create(articolo = articolo.valore, qta = 1, prezzo_ea = 0)
        s, created = Stored_Item.objects.get_or_create(codice = code, linea = linea, data_in = data)

        #CREATE TRACCIA
        t = Tracciabilita(stored_item = s, rif_ordine = o, data = data, chiave = codiceCavo, valore = misura, location = l, asset=a)
        t.save()
    else:
        t = []
        
    context = {
            'action':'insertTracciaCavi',
            'traccia': t
            }
    return render(request, template_name='Tracciabilita/Cavi/uxReply.html', context=context)

@user_passes_test(isGeko)
@login_required
def vwCreaReclamo(request):
    if request.method == "POST":
        ref = request.POST.get('rif', False)
        codiceProdotto = request.POST.get('codiceProdotto', False)
        ordine = request.POST.get('ordine', False)
        location = request.POST.get('location', False)
        data = request.POST.get('data', False)
        note = request.POST.get('note', False)
        file = request.FILES.get('file',False)

        l = Location.objects.get(path__code = location)
        reclamo = Reclami(codice = ref, articolo = codiceProdotto, ordine = ordine, data=data, reparto = l, note = note, file = file)
        reclamo.save()

        locations = Location.objects.all()
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Crea Reclamo',
            'now': datetime.datetime.now(),
            'locations': locations,
        }

    if request.method == "GET":
        locations = Location.objects.all()
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Crea Reclamo',
            'now': datetime.datetime.now(),
            'locations': locations,
        }

    return render(request, template_name='Tracciabilita/Reclamo/tplCrea.html', context=context)  

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwListaReclamo(request):
    articolo = request.GET.get('codiceProdotto',False)
    ordine = request.GET.get('ordine',False)
    rif = request.GET.get('rif', False)
    dataFrom = request.GET.get("dataFrom", datetime.datetime.today()-datetime.timedelta(days=30))
    dataTo = request.GET.get("dataTo", datetime.datetime.today())
    
    reclami = Reclami.objects
    
    if articolo:
        reclami = reclami.filter(articolo__contains=articolo)
    if ordine:
        reclami = reclami.filter(ordine__contains = ordine)
    if rif:
        reclami = reclami.filter(codice__contains = rif)

    reclami = reclami.filter(data__range=[dataFrom,dataTo])
    

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Reclami',
        'reclami':reclami,
        'dataFrom':dataFrom,
        'dataTo':dataTo
        }
    
    return render(request, template_name='Tracciabilita/Reclamo/tplLista.html', context=context)


@user_passes_test(isGeko)
@login_required
def vwCreaLottoCommessa(request):
    if request.method == "POST":
        state = True
        tr = ''
        data = request.POST
        ordine = data.get('ordine').zfill(7)
        serie = data.get('serie')
        appendice = data.get('appendice')
        anno = data.get('anno')
        lotto = data.get('lotto')
        busta = data.get('busta')

        #retrieve order
        try:
            rOrdine = Ordine.objects.get(rif_ordine__contains = ordine, serie = serie, appendice = appendice, anno=anno)
        except: 
            rOrdine = False

        location = Location.objects.get(path__code ="GK01-PLS")
                    

        #create traccia
        if rOrdine:
            tr = Tracciabilita(rif_ordine=rOrdine,  chiave = "LOTTO", valore =lotto, location=location, data = datetime.datetime.now())
            tr.save()
            tr = Tracciabilita(rif_ordine=rOrdine,  chiave = "BUSTA", valore =busta, location=location, data = datetime.datetime.now())
            tr.save()
        else:
            tr = False
            

        context = {
            'traccia': tr,
            'now': datetime.datetime.now(),
        }
        

    return render(request, template_name='Tracciabilita/Lotti/uxReply.html', context=context)


@user_passes_test(isGeko)
@login_required
def vwCreaDisplay(request):
    """Vista per creare un nuovo test Display"""
    success_message = None
    
    if request.method == "POST":
        prodotto = request.POST.get('prodotto')
        sito = request.POST.get('sito')
        articolo = request.POST.get('articolo')
        esito = request.POST.get('esito')
        fw = request.POST.get('fw', '')
        lotto = request.POST.get('lotto', '')
        data = request.POST.get('data')
        note = request.POST.get('note', '')
        
        display_test = DisplayTest(
            prodotto=prodotto,
            sito=sito,
            articolo=articolo,
            esito=esito,
            fw=fw,
            lotto=lotto,
            data=data,
            note=note,
            utente=request.user
        )
        display_test.save()
        
        success_message = f"Test salvato: {sito} - {articolo} - Esito: {display_test.get_esito_display()}"
        
        # Ritorna al form mantenendo i valori di prodotto, fw, lotto e data
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle': 'Crea Test Display',
            'now': datetime.datetime.now(),
            'success_message': success_message,
            'prodotto': prodotto,
            'fw': fw,
            'lotto': lotto,
            'data': data,
        }
        return render(request, template_name='Tracciabilita/Display/tplCrea.html', context=context)
    
    # GET request
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Crea Test Display',
        'now': datetime.datetime.now(),
    }
    return render(request, template_name='Tracciabilita/Display/tplCrea.html', context=context)


@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def vwListaDisplay(request):
    """Vista per visualizzare ed esportare la lista dei test Display"""
    display_tests = DisplayTest.objects.all()
    
    # Filtri
    if request.method == "POST":
        prodotto = request.POST.get('prodotto', None)
        if prodotto:
            display_tests = display_tests.filter(prodotto=prodotto)
        
        sito = request.POST.get('sito', None)
        if sito:
            display_tests = display_tests.filter(sito__icontains=sito)
        
        articolo = request.POST.get('articolo', None)
        if articolo:
            display_tests = display_tests.filter(articolo__icontains=articolo)
        
        esito = request.POST.get('esito', None)
        if esito:
            display_tests = display_tests.filter(esito=esito)
        
        dataFrom = request.POST.get('dataFrom', None)
        dataTo = request.POST.get('dataTo', None)
        if dataFrom and dataTo:
            display_tests = display_tests.filter(data__range=[dataFrom, dataTo])
    
    # Esportazione Excel
    if request.GET.get("export"):
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=TestDisplay.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()
        
        # Header
        headers = ['N', 'Prodotto', 'Sito', 'Articolo', 'Esito', 'FW', 'Lotto', 'Data', 'Note', 'Data Inserimento', 'Utente']
        for col, header in enumerate(headers):
            ws.write(0, col, header)
        
        # Data
        row = 1
        format_date = wb.add_format({'num_format': 'dd/mm/yyyy'})
        format_datetime = wb.add_format({'num_format': 'dd/mm/yyyy hh:mm'})
        
        for instance in display_tests:
            ws.write(row, 0, row)
            ws.write(row, 1, instance.get_prodotto_display())
            ws.write(row, 2, instance.sito)
            ws.write(row, 3, instance.articolo)
            ws.write(row, 4, instance.get_esito_display())
            ws.write(row, 5, instance.fw or '')
            ws.write(row, 6, instance.lotto or '')
            ws.write(row, 7, instance.data, format_date)
            ws.write(row, 8, instance.note or '')
            ws.write(row, 9, instance.data_inserimento, format_datetime)
            ws.write(row, 10, instance.utente.username if instance.utente else '')
            row += 1
        
        wb.close()
        return response
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Lista Test Display',
        'display_tests': display_tests,
    }
    return render(request, template_name='Tracciabilita/Display/tplLista.html', context=context)    

