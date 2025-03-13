from calendar import month
from time import strftime, strptime
from django.shortcuts import render, redirect
from .models import ditte, registrazioniTemp, registrazioni, ordini, operatori
from .tables import registrazioniTempTable, registrazioniTempForm, registrazioniFilter,registrazioniTable, SAPTable, SAPFilter, SAPTableGroup, SAPControlloGroup, SAPErrorTable
from datetime import datetime, timedelta
from django_tables2.config import RequestConfig
from django_tables2.export.export import TableExport
import pandas as pd
from django.http import JsonResponse
from django.core.files.storage import FileSystemStorage
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core import serializers
from django.db.models import  Sum, Count, F, Q
from django.utils import timezone
import re

def isDitta(user):
    return user.groups.filter(name='LXSDitta').exists()

def isInserimento(user):
    return user.groups.filter(name='LXSOperatore').exists()

def isLanxessAdmin(user):
    return user.groups.filter(name='Lanxess Admin').exists()

@user_passes_test(isInserimento)
@login_required
def index(request):

    now = datetime.now()
    dataInizio = now.replace(hour=8, minute=00, second=00)
    dataFine_str = timezone.localtime(timezone.now()).strftime("%d/%m/%Y %H:%M")
    dataFine = datetime.strptime(dataFine_str,"%d/%m/%Y %H:%M")
    init={'data_registrazione': timezone.localtime(timezone.now()), 'data_inizio':dataInizio, 'data_fine':dataFine}
    strError = False

    if request.method == "POST":
        

        payload = request.POST.copy() # to make it mutable
        ordernumber = payload['workorder_ref']
        odr = ordernumber[0:ordernumber.find("/")]
        
        payload['workorder_ref'] = odr

        error_oper = False
        no_wo = False

        try:
                operatori.objects.get(codice = payload['operatore'])
        except:
            print("Errore Operatore")
            error_oper = True


        try:
            ordini.objects.get(numero = payload['workorder_ref'], confirmation_ref = payload['confirmation_ref'])
        except:
            no_wo = True
    
        try: 
            concluso = payload['lavoro_concluso']
            concluso = True
        except:
            concluso = False   

        #test delle date
        data_inizio =datetime.strptime(payload['data_inizio'] ,"%Y-%m-%dT%H:%M")
        data_fine =datetime.strptime(payload['data_fine'] ,"%Y-%m-%dT%H:%M")
        data_registrazione =datetime.strptime(payload['data_registrazione'] ,"%Y-%m-%dT%H:%M:%S")
        if data_inizio <= data_fine <= data_registrazione:
            coeranza_date = True
        else:
            coeranza_date = False

        #test ore
        coerenza_ore = True
        ore_ordinarie = payload['ore_ordinarie']
        ore_straordinarie = payload['ore_straordinarie']
        ore_festive = payload['ore_festive']
        #ore_reperibili = payload['ore_reperibili']
        ore_totali = float(ore_straordinarie) + float(ore_festive) + float(ore_ordinarie)

        dateDiff = data_fine - data_inizio
        ore_lavoro = dateDiff.total_seconds() / 3600
        print(ore_totali, ore_lavoro)

        if float(ore_totali) > ore_lavoro+8:
            coerenza_ore = False
        else:
            coerenza_ore = True

        
        if not no_wo and not error_oper and coeranza_date and coerenza_ore:
            wo = ordini.objects.get(numero = payload['workorder_ref'], confirmation_ref = payload['confirmation_ref'])
            op = operatori.objects.get(codice = payload['operatore'])

            item = registrazioniTemp(
                workorder_ref = wo,
                confirmation_ref = payload['confirmation_ref'],
                operatore = op,
                ore_ordinarie = payload['ore_ordinarie'],
                ore_straordinarie = payload['ore_straordinarie'],
                ore_festive = payload['ore_festive'],
                ore_reperibili = payload['ore_reperibili'],
                data_inizio = payload['data_inizio'],
                data_fine =payload['data_fine'],
                data_registrazione =payload['data_registrazione'],
                lavoro_concluso = concluso,   
                tipo_prestazione = payload['tipo_prestazione'],
            )
            item.save()
        
        elif no_wo and not error_oper and coeranza_date:
            op = operatori.objects.get(codice = payload['operatore'])

            item = registrazioniTemp(
                confirmation_ref = payload['confirmation_ref'],
                operatore = op,
                ore_ordinarie = payload['ore_ordinarie'],
                ore_straordinarie = payload['ore_straordinarie'],
                ore_festive = payload['ore_festive'],
                ore_reperibili = payload['ore_reperibili'],
                data_inizio = payload['data_inizio'],
                data_fine =payload['data_fine'],
                data_registrazione =payload['data_registrazione'],
                lavoro_concluso = concluso,   
                tipo_prestazione = payload['tipo_prestazione'],
            )
            item.save()
        elif not coeranza_date:
            strError = "Errore nelle Date"
            print("Errore Date")
        elif not coerenza_ore:
            strError = "Errore: Ore segnate superiori a quelle del lavoro."
            print("Errore Ore")
        elif error_oper:
            strError = "Errore: Operatore Sconosciuto"
            print("Errore Operatore")
        else:
            strError = "Errore: Generico"
            print("Errore")
            

        wo_ref = request.POST['workorder_ref']
        conf_ref = request.POST['confirmation_ref']
        init['workorder_ref'] = wo_ref

        init['confirmation_ref'] = conf_ref
        init['data_inizio'] = request.POST.get('data_inizio', None)
        init['data_fine'] = request.POST.get('data_fine', None)
        init['lavoro_concluso'] = request.POST.get('lavoro_concluso',None)

    form = registrazioniTempForm(initial=init)

    table = registrazioniTempTable(registrazioniTemp.objects.all())

    context = {
        "site": "Lanxess",
        "app": "Ore",
        "form": form,
        "table": table,
        "error": strError
    }
    return render(request, "registro/index.html", context)

@user_passes_test(isInserimento)
@login_required
def getOrder(request):
    ordernumber = request.GET.get('order', None)
    lIdx = ordernumber.find("/")
    if lIdx >= 0:
        odr = ordernumber[0:lIdx]
    else:
        odr = ordernumber

    obj = ordini.objects.filter(numero = odr)
    data = serializers.serialize('json',obj)
    return JsonResponse(data, safe=False)

@user_passes_test(isInserimento)
@login_required
def getOrderOperation(request):
    ordernumber = request.GET.get('order', None)
    lIdx = ordernumber.find("/")
    if lIdx >= 0:
        odr = ordernumber[0:lIdx]
        act = ordernumber[lIdx+1:]

        actOk = re.search(".{2,5}",act)
        if not actOk:
            act = False
        
        odrOk = re.search("^600|700|900.{6,9}",odr)
        if not odr:
            odr = False

    else:
        odr = ordernumber
        act = False

    if odr and act:
        obj = ordini.objects.filter(numero = odr, activity=act)
        data = serializers.serialize('json',obj)
    elif odr and not act:
        data = {"error":"Inserire Operation."}
    
    return JsonResponse(data, safe=False)


@login_required
@user_passes_test(isInserimento)
def saveAll(request):
    objsA = registrazioniTemp.objects.all()
    for o in objsA:
        p = registrazioni(  workorder_ref       =o.workorder_ref,
                            confirmation_ref     =o.confirmation_ref,
                            operatore           =o.operatore,
                            ore_ordinarie       =o.ore_ordinarie,
                            ore_straordinarie   =o.ore_straordinarie,
                            ore_festive         =o.ore_festive,
                            ore_reperibili      =o.ore_reperibili,
                            data_inizio         =o.data_inizio,
                            data_fine           =o.data_fine,
                            data_registrazione  =o.data_registrazione,
                            lavoro_concluso     =o.lavoro_concluso,
                            tipo_prestazione    =o.tipo_prestazione,
                            esportata           =o.esportata,
                            data_esportazione   =o.data_esportazione )
        p.save()
        o.delete()


    return redirect(index)

@login_required
@user_passes_test(isInserimento)
def removeLast(request):
    obj = registrazioniTemp.objects.all()
    if len(obj) >0:
        obj = registrazioniTemp.objects.latest("pk")
        obj.delete()

    return redirect(index)

@login_required
@user_passes_test(isInserimento)
def consultazione(request):

    queryset = []
    table = registrazioniTable(queryset)

    if request.user.groups.filter(name='LXSOperatore').exists():
        auth = 1

    if request.user.groups.filter(name='LXSDitta').exists():
        auth = 2

    if request.user.groups.filter(name='Lanxess Admin').exists():
        auth = 3

    try: 
        codiceDitta = ditte.objects.get(user = request.user).codice
    except:
        codiceDitta = -1
    
    
    if request.method == 'GET'  and auth >= 2: 
        try:     
            codice = request.GET['ditta']
            if request.GET.get('monthDitta'):
                queryset = registrazioni.objects.filter(operatore__ditta__codice= codice).filter(data_registrazione__month = datetime.now().month)
            else:
                queryset = registrazioni.objects.filter(operatore__ditta__codice= codice)

            table = registrazioniTable(queryset)
        except:
            pass

    if request.method == 'GET'  and auth >= 1:        
        try:     
            codice = request.GET['operatore']
            if request.GET.get('monthOper'):
                queryset = registrazioni.objects.filter(operatore__codice= codice).filter(data_registrazione__month = datetime.now().month)
            else:
                queryset = registrazioni.objects.filter(operatore__codice= codice)
            table = registrazioniTable(queryset)
        except:
            pass

    if request.method == 'GET'  and auth >= 3: 
 
        db = request.GET.get('allDitte',False)
        if db:
            nMonth = request.GET.get('monthDB', False)
            print(nMonth)
            if db and nMonth:
                queryset = registrazioni.objects.filter(data_registrazione__gte = datetime.now()-timedelta(days=int(nMonth)*30))
            else:
                queryset = registrazioni.objects.all()
            table = registrazioniTable(queryset)


            
    link = request.get_full_path()

    if "?" in link:
        link += "&_export=xls"
    else:
        link += "?_export=xls"

    context = {
        "site": "Lanxess",
        "app": "Ore",
        "table": table,
        "exportlink": link,
        "auth": auth,
        "codiceDitta": codiceDitta,
    }

    export_format = request.GET.get("_export", None)
    if TableExport.is_valid_format(export_format):
        exporter = TableExport(export_format, table)
        return exporter.response(f"table.{export_format}")
    
    return render(request, "registro/consultazione.html", context)

@login_required
@user_passes_test(isLanxessAdmin)
def SAP(request):
    
    data =[]
    dataE=[]
    
    for q in registrazioni.objects.filter(esportata=False):
        try:
            obj = ordini.objects.get(confirmation_ref = q.confirmation_ref)
        except ordini.DoesNotExist:
            dataE.append(q.getSAP())
            continue

        if not q.workorder_ref and obj:
            q.workorder_ref = obj
            q.save()

        data.append(q.getSAP())
        

    table = SAPTable(data=data)

    inError = SAPErrorTable(data=dataE)

    annotate = registrazioni.objects.filter(esportata=False).values("operatore__ditta__nome","data_registrazione__date", "operatore__ditta__codiceSAP").annotate(ore=Sum('ore_ordinarie')+Sum('ore_straordinarie')).annotate(persone=Count('ore_ordinarie')).order_by()
    group = SAPTableGroup(data=annotate)
    link = request.get_full_path()
    if "?" in link:
        link += "&_export=xls"
    else:
        link += "?_export=xls"
    
    context = {
        "site": "Lanxess",
        "app": "Ore",
        "table": table,
        "exportlink": link,
        "exportlinkAgg": link+"&agg=1",
        "qry": data,
        "grouped": group,
        "inError": inError
    }

    export_format = request.GET.get("_export", None)
    if export_format:
        if TableExport.is_valid_format(export_format):

            if request.GET.get("agg",False):
                exporter = TableExport(export_format, group)
            else:
                exporter = TableExport(export_format, table)

                objsA = registrazioni.objects.filter(esportata=False).filter(workorder_ref__isnull = False)
                
                for o in objsA:
                    o.esportata= True
                    o.data_esportazione = datetime.now()
                    o.save()

            return exporter.response(f"table.{export_format}")
    else:
        return render(request, "registro/SAP.html", context)
    
@login_required
@user_passes_test(isLanxessAdmin)
def SAPImport(request):
    if request.method == 'POST' and request.FILES['myfile']:      
        myfile = request.FILES['myfile']
        fs = FileSystemStorage()
        filename = fs.save(myfile.name, myfile)
        uploaded_file_url = fs.url(filename)              
        empexceldata = pd.read_excel("/root/LanxessOre/LanxessOre/media/"+filename)        
        dbframe = empexceldata
        for dbframe in dbframe.itertuples():
            try:
                obj = ordini.objects.get(confirmation_ref=dbframe.Confirmation)
                obj.numero=dbframe.Order
                obj.activity=dbframe.Activity
                obj.text=dbframe._7
                obj.location=dbframe._8
                obj.description=dbframe._18
                obj.workcenter=dbframe._3
                obj.system=dbframe._10
                obj.notification=dbframe.Notification
                obj.priority=dbframe.Priority
                obj.referencedate=dbframe._6
                obj.vendor=''
              #  obj.work=dbframe.Counter
                obj.actWork=dbframe._9
                obj.save()
            except ordini.DoesNotExist:
                obj  = ordini.objects.create(numero=dbframe.Order,
                                        activity=dbframe.Activity, 
                                        text=dbframe._7,
                                        location=dbframe._8,
                                        description=dbframe._18, 
                                        workcenter=dbframe._3, 
                                        system=dbframe._10,
                                        notification=dbframe.Notification, 
                                        priority=dbframe.Priority,
                                        referencedate=dbframe._6,
                                        vendor='',
                                      #  work=dbframe.Counter,
                                        actWork=dbframe._9,
                                        confirmation_ref=dbframe.Confirmation)      
                obj.save()
        return render(request, 'registro/importaSAP.html', {'uploaded_file_url': uploaded_file_url })   
    
    context = {
                "site": "Lanxess",
                "app": "Ore",
            }
    return render(request, 'registro/importaSAP.html',context)

@login_required
@user_passes_test(isLanxessAdmin)
def delete_everything(self):
    ordini.objects.all().delete()

@login_required
@user_passes_test(isLanxessAdmin)
def controlloOre(request):

    if request.GET.get('dateIn'):
        dateIn = request.GET.get('dateIn')
        dateOut = request.GET.get('dateOut')

        qs = ( registrazioni.objects.filter(data_inizio__range = (dateIn,dateOut)).
            values("operatore__ditta__nome", "operatore__codice", "operatore__nome", "operatore__Cognome", "data_inizio").
            annotate(ore=Sum('ore_ordinarie'),ore_straordinarie=Sum('ore_straordinarie'), ore_festive=Sum("ore_festive"))
            )
        group = SAPControlloGroup(data=qs)
        link = request.get_full_path()
        if "?" in link:
            link += "&_export=xls"
        else:
            link += "?_export=xls"
        
        context = {
            "site": "Lanxess",
            "app": "Ore",
            "exportlink": link,
            "exportlinkAgg": link+"&agg=1",
            "grouped": group
        }

        export_format = request.GET.get("_export", None)
        if export_format:
            if TableExport.is_valid_format(export_format):
                exporter = TableExport(export_format, group)
                return exporter.response(f"table.{export_format}")
        else:
            return render(request, "registro/controllo.html", context)
    else:
        context = {
            "site": "Lanxess",
            "app": "Ore",
        }
        return render(request, "registro/controllo.html", context)


@user_passes_test(isInserimento)
@login_required
def test(request):

    now = datetime.now()
    dataInizio = now.replace(hour=8, minute=00, second=00)
    dataFine_str = timezone.localtime(timezone.now()).strftime("%d/%m/%Y %H:%M")
    dataFine = datetime.strptime(dataFine_str,"%d/%m/%Y %H:%M")
    init={'data_registrazione': timezone.localtime(timezone.now()), 'data_inizio':dataInizio, 'data_fine':dataFine}
    strError = False

    if request.method == "POST":
        

        payload = request.POST.copy() # to make it mutable
        ordernumber = payload['workorder_ref']
        odr = ordernumber[0:ordernumber.find("/")]
        
        payload['workorder_ref'] = odr

        error_oper = False
        no_wo = False

        try:
                operatori.objects.get(codice = payload['operatore'])
        except:
            print("Errore Operatore")
            error_oper = True


        try:
            ordini.objects.get(numero = payload['workorder_ref'], confirmation_ref = payload['confirmation_ref'])
        except:
            no_wo = True
    
        try: 
            concluso = payload['lavoro_concluso']
            concluso = True
        except:
            concluso = False   

        #test delle date
        data_inizio =datetime.strptime(payload['data_inizio'] ,"%Y-%m-%dT%H:%M")
        data_fine =datetime.strptime(payload['data_fine'] ,"%Y-%m-%dT%H:%M")
        data_registrazione =datetime.strptime(payload['data_registrazione'] ,"%Y-%m-%dT%H:%M:%S")
        if data_inizio <= data_fine <= data_registrazione:
            coeranza_date = True
        else:
            coeranza_date = False

        #test ore
        coerenza_ore = True
        ore_ordinarie = payload['ore_ordinarie']
        ore_straordinarie = payload['ore_straordinarie']
        ore_festive = payload['ore_festive']
        #ore_reperibili = payload['ore_reperibili']
        ore_totali = float(ore_straordinarie) + float(ore_festive) + float(ore_ordinarie)

        dateDiff = data_fine - data_inizio
        ore_lavoro = dateDiff.total_seconds() / 3600
        print(ore_totali, ore_lavoro)

        if float(ore_totali) > ore_lavoro+8:
            coerenza_ore = False
        else:
            coerenza_ore = True

        
        if not no_wo and not error_oper and coeranza_date and coerenza_ore:
            wo = ordini.objects.get(numero = payload['workorder_ref'], confirmation_ref = payload['confirmation_ref'])
            op = operatori.objects.get(codice = payload['operatore'])

            item = registrazioniTemp(
                workorder_ref = wo,
                confirmation_ref = payload['confirmation_ref'],
                operatore = op,
                ore_ordinarie = payload['ore_ordinarie'],
                ore_straordinarie = payload['ore_straordinarie'],
                ore_festive = payload['ore_festive'],
                ore_reperibili = payload['ore_reperibili'],
                data_inizio = payload['data_inizio'],
                data_fine =payload['data_fine'],
                data_registrazione =payload['data_registrazione'],
                lavoro_concluso = concluso,   
                tipo_prestazione = payload['tipo_prestazione'],
            )
            item.save()
        
        elif no_wo and not error_oper and coeranza_date:
            op = operatori.objects.get(codice = payload['operatore'])

            item = registrazioniTemp(
                confirmation_ref = payload['confirmation_ref'],
                operatore = op,
                ore_ordinarie = payload['ore_ordinarie'],
                ore_straordinarie = payload['ore_straordinarie'],
                ore_festive = payload['ore_festive'],
                ore_reperibili = payload['ore_reperibili'],
                data_inizio = payload['data_inizio'],
                data_fine =payload['data_fine'],
                data_registrazione =payload['data_registrazione'],
                lavoro_concluso = concluso,   
                tipo_prestazione = payload['tipo_prestazione'],
            )
            item.save()
        elif not coeranza_date:
            strError = "Errore nelle Date"
            print("Errore Date")
        elif not coerenza_ore:
            strError = "Errore: Ore segnate superiori a quelle del lavoro."
            print("Errore Ore")
        elif error_oper:
            strError = "Errore: Operatore Sconosciuto"
            print("Errore Operatore")
        else:
            strError = "Errore: Generico"
            print("Errore")
            

        wo_ref = request.POST['workorder_ref']
        conf_ref = request.POST['confirmation_ref']
        init['workorder_ref'] = wo_ref

        init['confirmation_ref'] = conf_ref
        init['data_inizio'] = request.POST.get('data_inizio', None)
        init['data_fine'] = request.POST.get('data_fine', None)
        init['lavoro_concluso'] = request.POST.get('lavoro_concluso',None)

    form = registrazioniTempForm(initial=init)

    table = registrazioniTempTable(registrazioniTemp.objects.all())

    context = {
        "site": "Lanxess",
        "app": "Ore",
        "form": form,
        "table": table,
        "error": strError
    }
    return render(request, "registro/test.html", context)
