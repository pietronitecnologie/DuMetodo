from django.shortcuts import render, redirect
from .gekosas import consegneAltro, consegneContoLavoro, consegneMontaggio, consegneSciolti, consegneSchindler, suddivisioneTotale, statisticheTotale, syncOrdini, statisticheDiProduzione, getCustomQuery
import xlsxwriter
from django.http import HttpResponse
from datetime import datetime
from Plan.models import Resource, WorkOrder
from Timbratura.models import Timbratura
from Prod.models import Ordine, Anagrafica, ControlloQlta, Tracciabilita
from Reports.report import productionReport
from django.db.models import Max
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Min, Max, F, ExpressionWrapper, fields, Avg, Subquery, OuterRef, Sum, DurationField, FloatField, Value, Count
from django.db.models.functions import Extract, ExtractWeek, ExtractYear, Cast, Trim, Replace
import datetime

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(lambda u: isGeko(u) or isCustomer(u))
@login_required
def index(request):
    strDtf = datetime.datetime.today() - datetime.timedelta(days=30)
    dtF = request.GET.get("dtFrom", strDtf.strftime("%Y-%m-%d"))
    dtT = request.GET.get("dtTo", datetime.datetime.today().strftime("%Y-%m-%d"))

    export = request.GET.get('export', False)

    if export:
        output = productionReport(dtF,dtT, export)
        filename = f"GekoSrl_Metodo_Report_{dtF}_{dtT}.xlsx"
        response = HttpResponse(
            output,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
        response['Content-Disposition'] = f"attachment; filename={filename}"
        
        return response

    context = {
        "site": "Metodo",
        "app": "REPORTS",
        "dtF":dtF,
        "dtT":dtT
    }

    return render(request, "Reports/index.html", context)

@user_passes_test(isGeko)
@login_required
def toolsConsegne(request):
    name = "test"
    qry = {}
    if request.GET.get("etichette") == 'montaggio':
        qry = consegneMontaggio()
        name = "montaggio" 
    if request.GET.get("etichette") == 'altro':
        name = "altro"
        qry = consegneAltro()
    if request.GET.get("etichette") == 'schindler':
        name = "aschindler" 
        qry = consegneSchindler()
    if request.GET.get("etichette") == 'sciolti':
        name = "sciolti"
        qry = consegneSciolti()
    if request.GET.get("etichette") == 'contolavoro':
        name  = "contolavoro"
        qry = consegneContoLavoro()

    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename="+name+".xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True})
        ws = wb.add_worksheet()

        for row, datarow in enumerate(qry):
            barcodeDate = ''
            for col, data in enumerate(datarow):
                if type(data) == datetime.date:
                    format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
                    barcodeDate = data.year
                    ws.write(row,col,data,format2)
                else:
                    ws.write(row,col,data)

            barcode = str(datarow[7]) + str(datarow[10][-3:]) +str(datarow[0][-5:])

            ws.write(row,len(datarow),barcode.strip())
        
        wb.close()
        return response
    
    context = {
        "site": "Metodo",
         "app": "PLAN",
         "qry": qry,
         "etichette": request.GET.get("etichette")
    }
    return render(request, "Reports/tools/toolsConsegne.html", context)


@user_passes_test(isGeko)
@login_required
def suddivisione(request):
    qry = suddivisioneTotale()

    dict = {}
    for elem in qry:
        if elem[0] not in dict:
            dict[elem[0]] = []
        dict[elem[0]].append(elem[1:])

    context = {
        "site": "Metodo",
         "app": "REPORTS",
         "qry": qry,
         "dict": dict, 
    }

    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=SuddivisioneTotale.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True})
        ws = wb.add_worksheet()

        header = ["Ordine","Articolo", "Variante", "Quantita", "Status", "Prezzo", "Consegna", "Prezzo Totale"]
        for col, h in enumerate(header):
            ws.write(0,col,h)

        for row, datarow in enumerate(qry):
            for col, data in enumerate(datarow):
                if type(data) == datetime.date or type(data) == datetime.time:
                    format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
                    ws.write(row+1,col,data,format2)
                else:
                    ws.write(row+1,col,data)
        
        wb.close()
        return response

    return render(request, "Reports/statistiche/suddivisione.html", context)


def produzione(request):
    context = {
        "site": "Metodo",
         "app": "REPORTS",
    }

    if request.GET.get("dateIn") and request.GET.get("dateOut"):
        
        qry = statisticheDiProduzione(request.GET.get("dateIn"),request.GET.get("dateOut"))

        dict = {}
        for elem in qry:
            if elem[0] not in dict:
                dict[elem[0]] = []
            dict[elem[0]].append(elem[1:])

        context = {
            "site": "Metodo",
            "app": "REPORTS",
            "qry": qry,
            "dict": dict,
            "dateIn": request.GET.get("dateIn"),
            "dateOut": request.GET.get("dateOut")
        }

        if request.GET.get("export"):

            # create the HttpResponse object ...
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = "attachment; filename=Produzione.xlsx"
            
            wb = xlsxwriter.Workbook(response, {'in_memory': True})
            ws = wb.add_worksheet()

            header = ["Ordine","Articolo", "Variante", "Quantita", "Status", "Prezzo", "Consegna", "Prezzo Totale"]
            for col, h in enumerate(header):
                ws.write(0,col,h)

            for row, datarow in enumerate(qry):
                for col, data in enumerate(datarow):
                    if type(data) == datetime.date or type(data) == datetime.time:
                        format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
                        ws.write(row+1,col,data,format2)
                    else:
                        ws.write(row+1,col,data)
            
            wb.close()
            return response

    return render(request, "Reports/statistiche/produzione.html", context)


@user_passes_test(isGeko)
@login_required
def statistiche(request):
    qry = statisticheTotale()
    #qry =[[2023,1,80004],[2023,2,54040],[2023,3,74312]]
    data = []
    avg = []
    labels = []
    for idx, elem in enumerate(qry):
        labels.append(str(elem[0]) + "/" + str(elem[1]))
        data.append(elem[2])
        if idx == 0:
            avg.append(elem[2])
        else:
            avg.append((avg[idx-1]+elem[2])/2)


    context = {
        "site": "Metodo",
        "app": "REPORTS",
        "qry": qry,
        "data": data, 
        "avg": avg,
        "labels": labels,
        "data12": data[-12:], 
        "avg12": avg[-12:],
        "labels12": labels[-12:]
    }

    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=Statistiche.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True})
        ws = wb.add_worksheet()

        for row, datarow in enumerate(qry):
            for col, data in enumerate(datarow):
                if type(data) == datetime.date or type(data) == datetime.time:
                    format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
                    ws.write(row,col,data,format2)
                else:
                    ws.write(row,col,data)
        
        wb.close()
        return response

    return render(request, "Reports/statistiche/totale.html", context)

@user_passes_test(isGeko)
@login_required
def Actions(request):
    if request.GET.get("SYNC",False) == 'DBGEKO':
        if request.GET.get("TABLE",False) == 'ORDINI':
            date = request.GET.get("YEAR")
            data = syncOrdini(date)
            print(data)

    context = {
        "site": "Metodo",
        "app": "REPORTS",
    }
    return render(request, "Reports/index.html", context)

@user_passes_test(isGeko)
@login_required
def ricerca(request):
    context = {
        "site": "Metodo",
         "app": "REPORTS",
    }

    if request.GET.get("testo"):
        
        qry = getCustomQuery(request.GET.get("testo"), request.GET.get("campo"), request.GET.get("len"))

        dict = {}
        for elem in qry:
            if elem[0] not in dict:
                dict[elem[0]] = []
            dict[elem[0]].append(elem[1:])

        context = {
            "site": "Metodo",
            "app": "REPORTS",
            "qry": qry,
            "dict": dict,
            "testo": request.GET.get("testo"),
        }

    return render(request, "Reports/statistiche/ricerca.html", context)


@user_passes_test(isGekoAdmin)
@login_required
def timbrature(request):
    context = {
        "site": "Metodo",
        "app": "REPORTS",
    }
    ts = []
    if request.GET.get("type")=="tabulati":
        rs = Resource.objects.all()
        context = {
            "site": "Metodo",
            "app": "REPORTS",
            "resources": rs,
        }
 
    if request.GET.get("action")=="stamps":  
        sd = request.GET.get("startDate", None)
        ed = request.GET.get("endDate", None)

        group = request.GET.get("group",None)
        r = []
        tb = []
        if group == "stamps":
            rsc = request.GET.get("resource", None)
            if rsc == "---":
                tb = Timbratura.objects.filter(date__range=[sd,ed])
            else:
                r = Resource.objects.get(id = rsc)
                tb = Timbratura.objects.filter(date__range=[sd,ed], resource=r)
        elif group == "inout":
            
            rsc = request.GET.get("resource", None)
            if rsc == "---":
                subquery = (
                    Timbratura.objects
                    .filter(resource=OuterRef('resource'))
                    .filter(location__area='Mensa')
                    .filter(date__date=OuterRef('date__date'))
                    .values('resource')
                    .annotate(score = Sum('duration'))
                    .values('score')
                )

                tb = (
                    Timbratura.objects
                    .filter(date__range=[sd,ed])
                    .values('resource','date__date', 'resource__name', 'resource__lastname', 'resource__code')
                    .annotate(
                        first_timbratura=ExpressionWrapper(Min('date'), output_field=fields.DateTimeField()),
                        last_timbratura=ExpressionWrapper(Max('date'), output_field=fields.DateTimeField()),
                        time_difference=ExpressionWrapper(F('last_timbratura') - F('first_timbratura'), output_field=fields.DurationField()),
                        time_mensa = Subquery(subquery)
                    )
                    .order_by('date__date')
                )
            else:
                r = Resource.objects.get(id=rsc)
                subquery = (
                    Timbratura.objects
                    .filter(resource=r)
                    .filter(location__area='Mensa')
                    .filter(date__date=OuterRef('date__date'))
                    .values('resource')
                    .annotate(score = Sum('duration'))
                    .values('score')
                )

                tb = (
                    Timbratura.objects
                    .filter(date__range=[sd,ed])
                    .filter(resource=r)
                    .values('date__date', 'resource__name', 'resource__lastname', 'resource__code')
                    .annotate(
                        first_timbratura=ExpressionWrapper(Min('date'), output_field=fields.DateTimeField()),
                        last_timbratura=ExpressionWrapper(Max('date'), output_field=fields.DateTimeField()),
                        time_difference=ExpressionWrapper(F('last_timbratura') - F('first_timbratura'), output_field=fields.DurationField()),
                        time_mensa = Subquery(subquery)
                    )
                    .order_by('date__date')
                )

                
            
        elif group == "areas":
            rsc = request.GET.get("resource", None)
            if rsc == "---":
                tb = (
                    Timbratura.objects
                    .filter(date__range=[sd,ed])
                    .values('location__area', 'date__date','resource')
                    .annotate(time_spent = Sum('duration'))
                    .values('location__area', 'date__date','resource__name','resource__lastname','time_spent')
                    .order_by('resource','location__area')
                )
            else:
                r = Resource.objects.get(id = rsc)
        

                tb = (
                    Timbratura.objects
                    .filter(resource=r)
                    .filter(date__range=[sd,ed])
                    .values('location__area', 'date__date','resource')
                    .annotate(time_spent = Sum('duration'))
                    .values('location__area', 'date__date','resource__name','resource__lastname','time_spent')
                    .order_by('resource','location__area')
                )

            
        context = {
            "resource": r,
            "startDate": sd,
            "endDate": ed,
            "timbrate": tb,
            "group":group,
            "request": request.build_absolute_uri()
        }

        if request.GET.get("export"):

            # create the HttpResponse object ...
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            
            # Nome file dinamico basato sul tipo di report
            filename = f"Timbratura_{group}_{sd}_{ed}.xlsx"
            response['Content-Disposition'] = f"attachment; filename={filename}"
        
            wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone':True, 'default_date_format':'dd/mm/yyyy hh:mm'})
            ws = wb.add_worksheet()

            # Header diversi per ogni tipo di report
            if group == "inout":
                ws.write(0,0,"Nome")
                ws.write(0,1,"Cognome")
                ws.write(0,2,"Codice")
                ws.write(0,3,"Data")
                ws.write(0,4,"Prima Timbratura")
                ws.write(0,5,"Ultima Timbratura")
                ws.write(0,6,"Ore Totali")
                ws.write(0,7,"Ore in Mensa")
                
                for row, datarow in enumerate(tb):
                    ws.write(row+1, 0, datarow.get('resource__name', ''))
                    ws.write(row+1, 1, datarow.get('resource__lastname', ''))
                    ws.write(row+1, 2, datarow.get('resource__code', ''))
                    
                    date_val = datarow.get('date__date')
                    if date_val:
                        format_date = wb.add_format({'num_format': 'dd/mm/yyyy'})
                        ws.write(row+1, 3, date_val, format_date)
                    
                    first_t = datarow.get('first_timbratura')
                    if first_t:
                        format_dt = wb.add_format({'num_format': 'dd/mm/yyyy hh:mm:ss'})
                        ws.write(row+1, 4, first_t, format_dt)
                    
                    last_t = datarow.get('last_timbratura')
                    if last_t:
                        format_dt = wb.add_format({'num_format': 'dd/mm/yyyy hh:mm:ss'})
                        ws.write(row+1, 5, last_t, format_dt)
                    
                    time_diff = datarow.get('time_difference')
                    if time_diff:
                        format_time = wb.add_format({'num_format': 'hh:mm:ss'})
                        ws.write(row+1, 6, time_diff, format_time)
                    
                    time_mensa = datarow.get('time_mensa')
                    if time_mensa:
                        format_time = wb.add_format({'num_format': 'hh:mm:ss'})
                        ws.write(row+1, 7, time_mensa, format_time)
            
            elif group == "stamps":
                ws.write(0,0,"Nome")
                ws.write(0,1,"Cognome")
                ws.write(0,2,"Codice")
                ws.write(0,3,"Sede")
                ws.write(0,4,"Area")
                ws.write(0,5,"Data e Ora")
                
                for row, t in enumerate(tb):
                    ws.write(row+1, 0, t.resource.name)
                    ws.write(row+1, 1, t.resource.lastname)
                    ws.write(row+1, 2, t.resource.code)
                    ws.write(row+1, 3, t.location.site)
                    ws.write(row+1, 4, t.location.area)
                    
                    format_dt = wb.add_format({'num_format': 'dd/mm/yyyy hh:mm:ss'})
                    ws.write(row+1, 5, t.date, format_dt)
            
            elif group == "areas":
                ws.write(0,0,"Nome")
                ws.write(0,1,"Cognome")
                ws.write(0,2,"Area/Reparto")
                ws.write(0,3,"Data")
                ws.write(0,4,"Tempo Trascorso")
                
                for row, datarow in enumerate(tb):
                    ws.write(row+1, 0, datarow.get('resource__name', ''))
                    ws.write(row+1, 1, datarow.get('resource__lastname', ''))
                    ws.write(row+1, 2, datarow.get('location__area', ''))
                    
                    date_val = datarow.get('date__date')
                    if date_val:
                        format_date = wb.add_format({'num_format': 'dd/mm/yyyy'})
                        ws.write(row+1, 3, date_val, format_date)
                    
                    time_spent = datarow.get('time_spent')
                    if time_spent:
                        format_time = wb.add_format({'num_format': 'hh:mm:ss'})
                        ws.write(row+1, 4, time_spent, format_time)
            
            wb.close()
            return response

        
        
        return render(request, "Reports/timbratura/uixTimbratura.html", context)  


    return render(request, "Reports/timbratura/uiTimbratura.html", context)