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
from decimal import Decimal
import datetime

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()

@user_passes_test(isGeko)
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


@user_passes_test(isGeko)
@login_required
def vwBustePaga(request):
    from Reports.models import ResourcePayrollSettings, DayJustification
    from datetime import timedelta
    
    context = {
        "site": "Metodo",
        "app": "REPORTS",
        "resources": Resource.objects.filter(active=True).order_by('lastname', 'name'),
    }
    
    # Gestione POST per salvare configurazioni
    if request.method == "POST" and request.POST.get("action") == "save_settings":
        resource_id = request.POST.get("resource_id")
        hourly_cost = request.POST.get("hourly_cost", 0.00)
        contracted_hours = request.POST.get("contracted_hours", 8.00)
        travel_allowance = request.POST.get("travel_allowance", 0.00)
        meal_voucher_value = request.POST.get("meal_voucher_value", 8.00)
        percentuale_oraria = request.POST.get("percentuale_oraria", 100.00)

        if resource_id:
            resource = Resource.objects.get(id=resource_id)
            payroll_settings, created = ResourcePayrollSettings.objects.get_or_create(
                resource=resource,
                defaults={
                    'hourly_cost': hourly_cost,
                    'contracted_hours': contracted_hours,
                    'travel_allowance': travel_allowance,
                    'meal_voucher_value': meal_voucher_value,
                    'percentuale_oraria': percentuale_oraria,
                }
            )
            if not created:
                payroll_settings.hourly_cost = hourly_cost
                payroll_settings.contracted_hours = contracted_hours
                payroll_settings.travel_allowance = travel_allowance
                payroll_settings.meal_voucher_value = meal_voucher_value
                payroll_settings.percentuale_oraria = percentuale_oraria
                payroll_settings.save()

            context['settings_saved'] = True

    if request.method == "POST" and request.POST.get("action") == "save_justifications":
        resource_id = request.POST.get("resource_id")
        if resource_id:
            resource_obj = Resource.objects.get(id=resource_id)
            payroll_settings, _ = ResourcePayrollSettings.objects.get_or_create(
                resource=resource_obj,
                defaults={'hourly_cost': 0.00, 'contracted_hours': 8.00, 'travel_allowance': 0.00, 'meal_voucher_value': 8.00}
            )
            contracted_hours = payroll_settings.contracted_hours
            contracted_time = timedelta(hours=float(contracted_hours))
            balance_delta = Decimal('0')

            def get_day_overtime_hours(date_obj):
                day_timbrature = Timbratura.objects.filter(resource=resource_obj, date__date=date_obj)
                agg = day_timbrature.aggregate(first=Min('date'), last=Max('date'))
                if not agg['first'] or not agg['last']:
                    return Decimal('0')
                total_time = agg['last'] - agg['first']
                mensa_time = day_timbrature.filter(location__area='Mensa').aggregate(total=Sum('duration'))['total'] or timedelta()
                worked_time = total_time - mensa_time
                overtime = worked_time - contracted_time if worked_time > contracted_time else timedelta()
                return Decimal(str(overtime.total_seconds() / 3600))

            for key, value in request.POST.items():
                if key.startswith('just_'):
                    date_str = key[5:]
                    try:
                        date_obj = datetime.date.fromisoformat(date_str)
                    except ValueError:
                        continue

                    existing = DayJustification.objects.filter(resource=resource_obj, date=date_obj).first()
                    old_just = existing.justification if existing else ''
                    new_just = value

                    if old_just == new_just:
                        continue

                    # L'importo accreditato/prelevato da Banca Ore dipende dallo straordinario
                    # effettivo di quel giorno (invariato dal cambio di giustificativo)
                    day_overtime_hours = None
                    if old_just == 'banca_ore' or new_just == 'banca_ore':
                        day_overtime_hours = get_day_overtime_hours(date_obj)

                    # Annulla l'effetto sul saldo Banca Ore del vecchio giustificativo
                    if old_just == 'banca_ore':
                        balance_delta -= day_overtime_hours
                    elif old_just == 'recupero_ore':
                        balance_delta += contracted_hours

                    # Applica l'effetto sul saldo Banca Ore del nuovo giustificativo
                    if new_just == 'banca_ore':
                        balance_delta += day_overtime_hours
                    elif new_just == 'recupero_ore':
                        balance_delta -= contracted_hours

                    if new_just:
                        DayJustification.objects.update_or_create(
                            resource=resource_obj,
                            date=date_obj,
                            defaults={'justification': new_just}
                        )
                    elif existing:
                        existing.delete()

            if balance_delta != 0:
                payroll_settings.hour_bank_balance += balance_delta
                payroll_settings.save()

            context['justifications_saved'] = True
    
    # Se ci sono parametri, elabora i dati
    resource_id = request.GET.get("resource", None)
    month = request.GET.get("month", None)
    year = request.GET.get("year", None)
    
    if resource_id and month and year:
        try:
            resource = Resource.objects.get(id=resource_id)
            
            # Ottiene configurazione busta paga o crea una nuova
            payroll_settings, created = ResourcePayrollSettings.objects.get_or_create(
                resource=resource,
                defaults={'hourly_cost': 0.00, 'contracted_hours': 8.00, 'travel_allowance': 0.00, 'meal_voucher_value': 8.00}
            )
            hourly_cost = payroll_settings.hourly_cost
            contracted_hours = payroll_settings.contracted_hours
            travel_allowance = payroll_settings.travel_allowance
            meal_voucher_value = payroll_settings.meal_voucher_value
            hour_bank_balance = payroll_settings.hour_bank_balance
            percentuale_oraria = payroll_settings.percentuale_oraria

            # Calcola primo e ultimo giorno del mese
            first_day = datetime.date(int(year), int(month), 1)
            if int(month) == 12:
                last_day = datetime.date(int(year) + 1, 1, 1) - timedelta(days=1)
            else:
                last_day = datetime.date(int(year), int(month) + 1, 1) - timedelta(days=1)
            
            # Query per ottenere ingresso/uscita giornaliero per i giorni con timbrature
            subquery_mensa = (
                Timbratura.objects
                .filter(resource=resource)
                .filter(location__area='Mensa')
                .filter(date__date=OuterRef('date__date'))
                .values('resource')
                .annotate(score=Sum('duration'))
                .values('score')
            )
            
            daily_timbrature_data = (
                Timbratura.objects
                .filter(resource=resource)
                .filter(date__date__gte=first_day)
                .filter(date__date__lte=last_day)
                .values('date__date')
                .annotate(
                    first_timbratura=Min('date'),
                    last_timbratura=Max('date'),
                    total_time=ExpressionWrapper(
                        F('last_timbratura') - F('first_timbratura'),
                        output_field=DurationField()
                    ),
                    mensa_time=Subquery(subquery_mensa)
                )
                .order_by('date__date')
            )
            
            # Crea un dizionario con i dati delle timbrature per data
            timbrature_dict = {day['date__date']: day for day in daily_timbrature_data}
            
            # Genera tutti i giorni lavorativi (lunedì-venerdì) del mese
            all_working_days = []
            current_day = first_day
            while current_day <= last_day:
                # 0=Lunedì, 4=Venerdì, 5=Sabato, 6=Domenica
                if current_day.weekday() < 5:  # Solo giorni lavorativi (lun-ven)
                    all_working_days.append(current_day)
                current_day += timedelta(days=1)
            
            # Converti timedelta in ore decimali per la visualizzazione
            def timedelta_to_hours(td):
                if td:
                    return td.total_seconds() / 3600
                return 0
            
            # Query giustificativi per il periodo
            justifications_qs = DayJustification.objects.filter(
                resource=resource,
                date__gte=first_day,
                date__lte=last_day
            )
            just_dict = {j.date: j.justification for j in justifications_qs}
            justification_choices = dict(DayJustification.JUSTIFICATION_CHOICES)

            # Calcola ore lavorate e straordinario per ogni giorno lavorativo
            processed_days = []
            total_worked_hours = timedelta()
            total_mensa_hours = timedelta()
            total_overtime_hours = timedelta()
            total_recovery_hours = timedelta()
            total_banked_hours = timedelta()
            contracted_time = timedelta(hours=float(contracted_hours))

            for work_day in all_working_days:
                just = just_dict.get(work_day, '')

                # Verifica se ci sono timbrature per questo giorno
                if work_day in timbrature_dict:
                    day_data = timbrature_dict[work_day]
                    total_time = day_data['total_time'] or timedelta()
                    mensa_time = day_data['mensa_time'] or timedelta()
                    first_timbratura = day_data['first_timbratura']
                    last_timbratura = day_data['last_timbratura']
                else:
                    # Giorno lavorativo senza timbrature
                    total_time = timedelta()
                    mensa_time = timedelta()
                    first_timbratura = None
                    last_timbratura = None

                # Ore lavorate = tempo totale - tempo mensa
                worked_time = total_time - mensa_time

                # Straordinario = ore lavorate - ore contrattuali (se positivo)
                raw_overtime = worked_time - contracted_time if worked_time > contracted_time else timedelta()

                # Banca Ore: lo straordinario del giorno viene accreditato nel contatore
                # invece di essere pagato, quindi per quel giorno lo straordinario si azzera
                if just == 'banca_ore':
                    banked_hours = raw_overtime
                    overtime = timedelta()
                else:
                    banked_hours = timedelta()
                    overtime = raw_overtime

                # Recupero ore:
                # - Giorno con timbrature: calcolo normale (ore contrattuali - ore lavorate)
                # - Recupero Ore esplicito: recupero = ore contrattuali (usa gli straordinari accumulati)
                # - Qualsiasi altro giustificativo o giorno senza timbrature: recupero = 0
                if work_day in timbrature_dict:
                    recovery = contracted_time - worked_time if worked_time < contracted_time else timedelta()
                elif just == 'recupero_ore':
                    recovery = contracted_time
                else:
                    recovery = timedelta()

                processed_days.append({
                    'date': work_day,
                    'first_timbratura': first_timbratura,
                    'last_timbratura': last_timbratura,
                    'total_time': total_time,
                    'total_hours': timedelta_to_hours(total_time),
                    'mensa_time': mensa_time,
                    'mensa_hours': timedelta_to_hours(mensa_time),
                    'worked_time': worked_time,
                    'worked_hours': timedelta_to_hours(worked_time),
                    'overtime': overtime,
                    'overtime_hours': timedelta_to_hours(overtime),
                    'recovery': recovery,
                    'recovery_hours': timedelta_to_hours(recovery),
                    'banked_hours': timedelta_to_hours(banked_hours),
                    'justification': just,
                    'justification_display': justification_choices.get(just, ''),
                })

                total_worked_hours += worked_time
                total_mensa_hours += mensa_time
                total_overtime_hours += overtime
                total_recovery_hours += recovery
                total_banked_hours += banked_hours

            # Calcola totale ore totali
            total_total_hours = sum(day['total_hours'] for day in processed_days)

            # Calcoli per buoni pasto
            total_overtime_hrs = total_overtime_hours.total_seconds() / 3600
            total_recovery_hrs = total_recovery_hours.total_seconds() / 3600
            # Gli straordinari netti sono gli straordinari meno le ore di recupero
            net_overtime_hrs = total_overtime_hrs - total_recovery_hrs
            net_overtime_hrs = max(0, net_overtime_hrs)  # Non può essere negativo
            overtime_value = float(hourly_cost) * net_overtime_hrs
            overtime_value_net = overtime_value - float(travel_allowance)
            meal_voucher_val = float(meal_voucher_value) if float(meal_voucher_value) > 0 else 8.00
            meal_vouchers = overtime_value_net / meal_voucher_val if overtime_value_net > 0 else 0

            context.update({
                'resource': resource,
                'month': int(month),
                'year': int(year),
                'hourly_cost': hourly_cost,
                'contracted_hours': contracted_hours,
                'travel_allowance': travel_allowance,
                'meal_voucher_value': meal_voucher_value,
                'hour_bank_balance': hour_bank_balance,
                'percentuale_oraria': percentuale_oraria,
                'daily_data': processed_days,
                'total_total_hours': total_total_hours,
                'total_worked_hours': total_worked_hours.total_seconds() / 3600,
                'total_mensa_hours': total_mensa_hours.total_seconds() / 3600,
                'total_overtime_hours': total_overtime_hrs,
                'total_recovery_hours': total_recovery_hrs,
                'total_banked_hours': total_banked_hours.total_seconds() / 3600,
                'net_overtime_hours': net_overtime_hrs,
                'overtime_value': overtime_value,
                'overtime_value_net': overtime_value_net,
                'meal_vouchers': meal_vouchers,
            })
            
            # Export Excel
            if request.GET.get('export'):
                response = HttpResponse(
                    content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                )
                filename = f"BustaPaga_{resource.lastname}_{resource.name}_{month}_{year}.xlsx"
                response['Content-Disposition'] = f"attachment; filename={filename}"
                
                wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
                ws = wb.add_worksheet('Busta Paga')
                
                # === FORMATI PROFESSIONALI ===
                title_format = wb.add_format({
                    'bold': True,
                    'font_size': 16,
                    'bg_color': '#4472C4',
                    'font_color': 'white',
                    'align': 'center',
                    'valign': 'vcenter',
                    'border': 1
                })
                
                section_header_format = wb.add_format({
                    'bold': True,
                    'font_size': 12,
                    'bg_color': '#1F4E78',
                    'font_color': 'white',
                    'align': 'center',
                    'valign': 'vcenter',
                    'border': 1
                })
                
                info_label_format = wb.add_format({
                    'bold': True,
                    'font_size': 10,
                    'bg_color': '#E7E6E6',
                    'align': 'right',
                    'border': 1
                })
                
                info_value_format = wb.add_format({
                    'font_size': 10,
                    'align': 'left',
                    'border': 1
                })
                
                date_format = wb.add_format({'num_format': 'dd/mm/yyyy', 'align': 'center', 'border': 1})
                time_format = wb.add_format({'num_format': 'hh:mm', 'align': 'center', 'border': 1})
                hours_format = wb.add_format({'num_format': '0.00', 'align': 'right', 'border': 1})
                
                total_label_format = wb.add_format({
                    'bold': True,
                    'font_size': 11,
                    'bg_color': '#D9E1F2',
                    'align': 'right',
                    'border': 2
                })
                
                total_value_format = wb.add_format({
                    'bold': True,
                    'font_size': 11,
                    'bg_color': '#D9E1F2',
                    'num_format': '0.00',
                    'align': 'right',
                    'border': 2
                })
                
                currency_format = wb.add_format({'num_format': '€#,##0.00', 'align': 'right', 'border': 1})
                currency_bold_format = wb.add_format({'num_format': '€#,##0.00', 'align': 'right', 'bold': True, 'border': 1})
                
                calc_header_format = wb.add_format({
                    'bold': True,
                    'font_size': 11,
                    'bg_color': '#70AD47',
                    'font_color': 'white',
                    'align': 'center',
                    'border': 1
                })
                
                calc_label_format = wb.add_format({
                    'bold': True,
                    'align': 'left',
                    'border': 1
                })
                
                calc_highlight_format = wb.add_format({
                    'bold': True,
                    'font_size': 11,
                    'bg_color': '#E2EFDA',
                    'num_format': '€#,##0.00',
                    'align': 'right',
                    'border': 1
                })
                
                calc_result_format = wb.add_format({
                    'bold': True,
                    'font_size': 13,
                    'bg_color': '#FFF2CC',
                    'num_format': '0.00',
                    'align': 'right',
                    'border': 2
                })
                
                # Mappa colori giustificativi (coerenti con il template HTML)
                just_colors = {
                    'malattia':       '#FFCCCC',
                    'ferie':          '#C8F7C5',
                    'h104':           '#FFD9B3',
                    'festivo':        '#FFF0AA',
                    'permesso':       '#CCE5FF',
                    'assenza':        '#D8D8D8',
                    'non_organico':   '#C0C0C0',
                    'permesso_lutto': '#E5CCFF',
                    'recupero_ore':   '#C5F5FF',
                    'banca_ore':      '#A9E8CC',
                }

                # === TITOLO PRINCIPALE ===
                ws.merge_range('A1:I1', f'BUSTA PAGA - TABULATO ORE E CALCOLI', title_format)
                ws.set_row(0, 30)
                
                # === INFO RISORSA ===
                month_names = ['', 'Gennaio', 'Febbraio', 'Marzo', 'Aprile', 'Maggio', 'Giugno',
                              'Luglio', 'Agosto', 'Settembre', 'Ottobre', 'Novembre', 'Dicembre']
                
                ws.write('A3', 'Risorsa:', info_label_format)
                ws.merge_range('B3:C3', f'{resource.name} {resource.lastname}', info_value_format)
                ws.write('E3', 'Periodo:', info_label_format)
                ws.write('F3', f'{month_names[int(month)]} {year}', info_value_format)
                
                ws.write('A4', 'Codice:', info_label_format)
                ws.write('B4', resource.code, info_value_format)
                ws.write('C4', 'Costo Orario:', info_label_format)
                ws.write('D4', float(hourly_cost), wb.add_format({'num_format': '€#,##0.00', 'border': 1}))
                ws.write('E4', 'Ore Contrattuali:', info_label_format)
                ws.write('F4', float(contracted_hours), wb.add_format({'num_format': '0.00\" ore\"', 'border': 1}))

                ws.write('A5', 'Saldo Banca Ore:', info_label_format)
                ws.write('B5', float(hour_bank_balance), wb.add_format({'num_format': '0.00\" ore\"', 'border': 1, 'bold': True, 'bg_color': '#A9E8CC'}))
                
                # === SEZIONE TABULATO ORE ===
                header_row = 6
                ws.merge_range(header_row, 0, header_row, 8, 'TABULATO ORE MENSILE', section_header_format)
                ws.set_row(header_row, 20)

                header_row += 1
                ws.write(header_row, 0, 'Data', section_header_format)
                ws.write(header_row, 1, 'Ingresso', section_header_format)
                ws.write(header_row, 2, 'Uscita', section_header_format)
                ws.write(header_row, 3, 'Ore Totali', section_header_format)
                ws.write(header_row, 4, 'Ore Mensa', section_header_format)
                ws.write(header_row, 5, 'Ore Lavorate', section_header_format)
                ws.write(header_row, 6, 'Straordinario', section_header_format)
                ws.write(header_row, 7, 'Recupero Ore', section_header_format)
                ws.write(header_row, 8, 'Giustificativo', section_header_format)
                ws.set_row(header_row, 18)

                # Larghezza colonne
                ws.set_column('A:A', 12)
                ws.set_column('B:C', 10)
                ws.set_column('D:H', 14)
                ws.set_column('I:I', 20)

                # Dati giornalieri
                data_start_row = header_row + 1
                for idx, day_data in enumerate(processed_days):
                    row = data_start_row + idx
                    just = day_data.get('justification', '')
                    bg = just_colors.get(just)

                    def fmt(base_props):
                        if bg:
                            return wb.add_format({**base_props, 'bg_color': bg})
                        return wb.add_format(base_props)

                    ws.write(row, 0, day_data['date'], fmt({'num_format': 'dd/mm/yyyy', 'align': 'center', 'border': 1}))
                    ws.write(row, 1, day_data['first_timbratura'], fmt({'num_format': 'hh:mm', 'align': 'center', 'border': 1}))
                    ws.write(row, 2, day_data['last_timbratura'], fmt({'num_format': 'hh:mm', 'align': 'center', 'border': 1}))
                    ws.write(row, 3, day_data['total_hours'], fmt({'num_format': '0.00', 'align': 'right', 'border': 1}))
                    ws.write(row, 4, day_data['mensa_hours'], fmt({'num_format': '0.00', 'align': 'right', 'border': 1}))
                    ws.write(row, 5, day_data['worked_hours'], fmt({'num_format': '0.00', 'align': 'right', 'border': 1}))
                    ws.write(row, 6, day_data['overtime_hours'], fmt({'num_format': '0.00', 'align': 'right', 'border': 1}))
                    ws.write(row, 7, day_data['recovery_hours'], fmt({'num_format': '0.00', 'align': 'right', 'border': 1}))
                    ws.write(row, 8, day_data.get('justification_display', ''), fmt({'align': 'center', 'border': 1, 'bold': bool(just)}))

                # Riga Totali con FORMULE
                total_row = data_start_row + len(processed_days)
                ws.merge_range(total_row, 0, total_row, 2, 'TOTALI', total_label_format)
                ws.write_formula(total_row, 3, f'=SUM(D{data_start_row+1}:D{total_row})', total_value_format)
                ws.write_formula(total_row, 4, f'=SUM(E{data_start_row+1}:E{total_row})', total_value_format)
                ws.write_formula(total_row, 5, f'=SUM(F{data_start_row+1}:F{total_row})', total_value_format)
                ws.write_formula(total_row, 6, f'=SUM(G{data_start_row+1}:G{total_row})', total_value_format)
                ws.write_formula(total_row, 7, f'=SUM(H{data_start_row+1}:H{total_row})', total_value_format)
                ws.write(total_row, 8, '', total_label_format)
                
                # === SEZIONE CALCOLI BUONI PASTO ===
                calc_start = total_row + 3
                ws.merge_range(calc_start, 0, calc_start, 3, 'CALCOLO BUONI PASTO', section_header_format)
                ws.set_row(calc_start, 20)
                
                calc_start += 1
                ws.write(calc_start, 0, 'Descrizione', calc_header_format)
                ws.write(calc_start, 1, 'Valore', calc_header_format)
                ws.write(calc_start, 2, 'Unità', calc_header_format)
                ws.write(calc_start, 3, 'Formula', calc_header_format)
                ws.set_row(calc_start, 18)
                
                # Riga 1: Ore Straordinario
                calc_row = calc_start + 1
                ws.write(calc_row, 0, 'Ore Straordinario Totali', calc_label_format)
                ws.write_formula(calc_row, 1, f'=G{total_row+1}', wb.add_format({'num_format': '0.00', 'border': 1, 'bold': True}))
                ws.write(calc_row, 2, 'ore', info_value_format)
                ws.write(calc_row, 3, f'Totale da cella G{total_row+1}', info_value_format)
                
                # Riga 2: Ore Recupero
                calc_row += 1
                ws.write(calc_row, 0, 'Ore Recupero Totali', calc_label_format)
                ws.write_formula(calc_row, 1, f'=H{total_row+1}', wb.add_format({'num_format': '0.00', 'border': 1, 'bold': True, 'font_color': 'red'}))
                ws.write(calc_row, 2, 'ore', info_value_format)
                ws.write(calc_row, 3, f'Totale da cella H{total_row+1}', info_value_format)
                
                # Riga 3: Straordinari Netti (Straordinari - Recupero)
                calc_row += 1
                ws.write(calc_row, 0, 'Ore Straordinario Nette', wb.add_format({
                    'bold': True,
                    'bg_color': '#DDEBF7',
                    'border': 1
                }))
                ws.write_formula(calc_row, 1, f'=MAX(0, B{calc_start+2}-B{calc_start+3})', wb.add_format({
                    'num_format': '0.00',
                    'border': 1,
                    'bold': True,
                    'bg_color': '#DDEBF7'
                }))
                ws.write(calc_row, 2, 'ore', wb.add_format({'bg_color': '#DDEBF7', 'border': 1}))
                ws.write(calc_row, 3, f'=B{calc_start+2} - B{calc_start+3}', wb.add_format({'bg_color': '#DDEBF7', 'border': 1}))
                
                # Riga 4: Paga Oraria
                calc_row += 1
                ws.write(calc_row, 0, 'Paga Oraria', calc_label_format)
                ws.write(calc_row, 1, float(hourly_cost), currency_format)
                ws.write(calc_row, 2, '€/ora', info_value_format)
                ws.write(calc_row, 3, 'Costo orario risorsa', info_value_format)
                
                # Riga 5: Valore Straordinario Lordo (basato su straordinari netti)
                calc_row += 1
                ws.write(calc_row, 0, 'Valore Straordinario Lordo', calc_label_format)
                ws.write_formula(calc_row, 1, f'=B{calc_start+4}*B{calc_start+5}', calc_highlight_format)
                ws.write(calc_row, 2, '€', info_value_format)
                ws.write(calc_row, 3, f'=B{calc_start+4} × B{calc_start+5}', info_value_format)
                
                # Riga 6: Contributo Trasferta
                calc_row += 1
                ws.write(calc_row, 0, 'Contributo Trasferta da Scalare', calc_label_format)
                ws.write(calc_row, 1, float(travel_allowance), currency_format)
                ws.write(calc_row, 2, '€', info_value_format)
                ws.write(calc_row, 3, 'Contributo mensile trasferta', info_value_format)
                
                # Riga 7: Valore Straordinario Netto
                calc_row += 1
                ws.write(calc_row, 0, 'Valore Straordinario Netto', wb.add_format({
                    'bold': True,
                    'bg_color': '#C6E0B4',
                    'border': 1
                }))
                ws.write_formula(calc_row, 1, f'=B{calc_start+6}-B{calc_start+7}', wb.add_format({
                    'num_format': '€#,##0.00',
                    'bold': True,
                    'font_size': 12,
                    'bg_color': '#C6E0B4',
                    'border': 2
                }))
                ws.write(calc_row, 2, '€', wb.add_format({'bold': True, 'bg_color': '#C6E0B4', 'border': 1}))
                ws.write(calc_row, 3, f'=B{calc_start+6} - B{calc_start+7}', info_value_format)
                
                # Riga 8: Valore Buono Pasto
                calc_row += 1
                ws.write(calc_row, 0, 'Valore Buono Pasto', calc_label_format)
                ws.write(calc_row, 1, float(meal_voucher_value), currency_format)
                ws.write(calc_row, 2, '€/buono', info_value_format)
                ws.write(calc_row, 3, 'Valore fisso buono pasto', info_value_format)
                
                # Riga 9: RISULTATO FINALE - Buoni Pasto
                calc_row += 2
                ws.write(calc_row, 0, 'NUMERO BUONI PASTO EQUIVALENTI', wb.add_format({
                    'bold': True,
                    'font_size': 13,
                    'bg_color': '#70AD47',
                    'font_color': 'white',
                    'border': 2,
                    'align': 'center'
                }))
                ws.write_formula(calc_row, 1, f'=B{calc_start+8}/B{calc_start+9}', calc_result_format)
                ws.write(calc_row, 2, 'buoni', wb.add_format({'bold': True, 'font_size': 12, 'bg_color': '#FFF2CC', 'border': 2}))
                ws.write(calc_row, 3, f'=B{calc_start+8} ÷ B{calc_start+9}', wb.add_format({'italic': True, 'border': 1, 'bg_color': '#FFF2CC'}))
                ws.set_row(calc_row, 25)
                
                # Freeze panes
                ws.freeze_panes(header_row + 1, 0)
                
                wb.close()
                return response
                
        except Resource.DoesNotExist:
            context['error'] = "Risorsa non trovata"

    return render(request, "Reports/timbratura/tplBustePaga.html", context)


def _recompute_timbrature_durations(resource, window_start, window_end):
    """Ricalcola il campo duration delle timbrature di una risorsa in una finestra
    temporale, replicando la logica del signal post_save (Timbratura.signals):
    la duration di una timbratura è il tempo fino alla timbratura successiva della
    stessa risorsa, tranne quando la timbratura è un'uscita (GK01-OUT)."""
    entries = list(
        Timbratura.objects
        .filter(resource=resource, date__gte=window_start, date__lt=window_end)
        .select_related('location__path')
        .order_by('date', 'id')
    )
    for i, entry in enumerate(entries[:-1]):
        next_entry = entries[i + 1]
        new_duration = None
        if entry.location.path.code != 'GK01-OUT':
            new_duration = next_entry.date - entry.date
        if entry.duration != new_duration:
            entry.duration = new_duration
            entry.save(update_fields=['duration'])


@user_passes_test(isGeko)
@login_required
def vwBustePagaTimbratura(request):
    """Modale per aggiungere/modificare/eliminare le timbrature di una risorsa
    in un dato giorno, richiamata dal report Buste Paga."""
    from django.urls import reverse
    from django.utils import timezone as dj_timezone
    from Plan.models import Location

    resource_id = request.GET.get('resource') or request.POST.get('resource_id')
    date_str = request.GET.get('date') or request.POST.get('date')
    month = request.GET.get('month') or request.POST.get('month')
    year = request.GET.get('year') or request.POST.get('year')

    resource = Resource.objects.get(id=resource_id)
    date_obj = datetime.date.fromisoformat(date_str)

    if request.method == "POST":
        # Le timbrature vengono confrontate/visualizzate ovunque nell'app usando il
        # fuso orario corrente di Django (nessuna attivazione per-request => settings.TIME_ZONE).
        # Per coerenza con quanto mostrato in tabella, l'orario digitato va combinato allo
        # stesso modo, così l'orario salvato coincide con quello poi visualizzato.
        def combine(time_str):
            hh, mm = (int(p) for p in time_str.split(':')[:2])
            naive = datetime.datetime.combine(date_obj, datetime.time(hh, mm))
            return dj_timezone.make_aware(naive)

        existing = Timbratura.objects.filter(resource=resource, date__date=date_obj)
        for t in existing:
            if request.POST.get(f'row_delete_{t.id}'):
                t.delete()
                continue

            time_str = request.POST.get(f'row_time_{t.id}')
            loc_id = request.POST.get(f'row_location_{t.id}')
            changed = False

            if time_str:
                new_date = combine(time_str)
                if t.date != new_date:
                    t.date = new_date
                    changed = True

            if loc_id and str(t.location_id) != loc_id:
                t.location_id = loc_id
                changed = True

            if changed:
                t.save(update_fields=['date', 'location'])

        new_indexes = {
            key[len('new_time_'):]
            for key in request.POST
            if key.startswith('new_time_')
        }
        for idx in new_indexes:
            time_str = request.POST.get(f'new_time_{idx}', '').strip()
            loc_id = request.POST.get(f'new_location_{idx}', '').strip()
            if time_str and loc_id:
                Timbratura.objects.create(resource=resource, location_id=loc_id, date=combine(time_str))

        window_start = dj_timezone.make_aware(datetime.datetime.combine(date_obj - datetime.timedelta(days=1), datetime.time.min))
        window_end = dj_timezone.make_aware(datetime.datetime.combine(date_obj + datetime.timedelta(days=4), datetime.time.min))
        _recompute_timbrature_durations(resource, window_start, window_end)

        return redirect(f"{reverse('bustepaga')}?resource={resource.id}&month={month}&year={year}")

    timbrature = (
        Timbratura.objects
        .filter(resource=resource, date__date=date_obj)
        .select_related('location', 'location__path')
        .order_by('date')
    )
    locations = Location.objects.select_related('path').order_by('area')

    context = {
        "resource": resource,
        "date": date_obj,
        "month": month,
        "year": year,
        "timbrature": timbrature,
        "locations": locations,
    }
    return render(request, "Reports/timbratura/tplBustaPagaTimbraturaModal.html", context)
