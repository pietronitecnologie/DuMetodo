from django.shortcuts import render, redirect
import xlsxwriter
from django.http import HttpResponse
from datetime import datetime
from django.db.models import Max
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Min, Max, F, ExpressionWrapper, fields, Avg, Subquery, OuterRef, Sum, DurationField, FloatField, Value, Count, Q
from django.db.models.functions import Extract, ExtractWeek, ExtractYear, Cast, Trim, Replace
import datetime
from Prod.models import Anagrafica, Ordine, Linea

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()

@user_passes_test(isGekoAdmin)
@login_required
def vwProduzione(request):

    dtsFrom = request.GET.get('dtSFrom', (datetime.date.today()).strftime("%Y-%m-%d"))
    dtsTo = request.GET.get('dtSTo', (datetime.date.today()+datetime.timedelta(days=14)).strftime("%Y-%m-%d"))

    ordini = Ordine.objects.filter(data_scadenza__range = [dtsFrom, dtsTo]).filter(~Q(stato="ANN")).values_list("rif_ordine", flat=True)

    getStato = Ordine.objects.filter(rif_ordine =OuterRef('rif_ordine'), serie = OuterRef('serie'), appendice = OuterRef('appendice'), anno = OuterRef('anno')).values('stato')

    elegibleOrder = Ordine.objects.filter()
    linee = Linea.objects
        
    linee = linee.filter(data_scadenza__range = [dtsFrom, dtsTo], rif_ordine__in = ordini)
    linee = linee.values("rif_ordine","serie", "anno", "appendice", "articolo","variante","data_scadenza", "prezzo_ea") \
    .annotate(qtaTotale = Cast(Sum("qta"),FloatField())) \
    .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) )  \
    .annotate(prezzoTotale= F('qtaTotale') * F('prezzoFloat') ) \
    .annotate(stato = Subquery(getStato))


    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ListaProduzione.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"Serie")
        ws.write(0,1,"Ordine")
        ws.write(0,2,"Appendice")
        ws.write(0,3,"Anno")
        ws.write(0,4,"Articolo")
        ws.write(0,5,"Variante")
        ws.write(0,6,"Data Scadenza")
        ws.write(0,7,"Quantita")
        ws.write(0,8,"Prezzo Singolo")
        ws.write(0,9,"Prezzo Totale")


        for instance in linee:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,instance['serie'])
            ws.write(row,1,instance['rif_ordine'])
            ws.write(row,2,instance['appendice'])
            ws.write(row,3,instance['anno'])
            ws.write(row,4,instance['articolo'])
            ws.write(row,5,instance['variante'])
            ws.write(row,6,instance['data_scadenza'], format2)
            ws.write(row,7,instance['qtaTotale'])
            ws.write(row,8,instance['prezzoFloat'])
            ws.write(row,9,instance['prezzoTotale'])
            row = row +1

        
        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Lista Ordini',
        'linee': linee,
        'dtF': dtsFrom,
        'dtT': dtsTo,
        }
  


    return render(request, "Reports/produzione/tplLista.html", context)


def vwControlloPrezzi(request):

    dtsFrom = request.GET.get('dtSFrom', (datetime.date.today()).strftime("%Y-%m-%d"))
    dtsTo = request.GET.get('dtSTo', (datetime.date.today()+datetime.timedelta(days=14)).strftime("%Y-%m-%d"))

    ordini = Ordine.objects.filter(data_scadenza__range = [dtsFrom, dtsTo]).values_list("rif_ordine", flat=True)

    anagrafica = Anagrafica.objects.filter(articolo = OuterRef('articolo')).values('prezzo')

    linee = Linea.objects
        
    linee = linee.filter(data_scadenza__range = [dtsFrom, dtsTo], rif_ordine__in = ordini)
    linee = linee.values("rif_ordine","serie", "anno", "appendice", "articolo","variante","data_scadenza", "prezzo_ea") \
        .annotate(prezzoFloat = Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField()) ) \
        .annotate(prezzoAnagrafica = Subquery(anagrafica)) \
        .filter(~Q(prezzoFloat = F('prezzoAnagrafica')))

    

    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=ControlloPrezzi.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"Serie")
        ws.write(0,1,"Ordine")
        ws.write(0,2,"Appendice")
        ws.write(0,3,"Anno")
        ws.write(0,4,"Articolo")
        ws.write(0,5,"Variante")
        ws.write(0,6,"Prezzo Singolo")
        ws.write(0,7,"Prezzo Totale")


        for instance in linee:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,instance['serie'])
            ws.write(row,1,instance['rif_ordine'])
            ws.write(row,2,instance['appendice'])
            ws.write(row,3,instance['anno'])
            ws.write(row,4,instance['articolo'])
            ws.write(row,5,instance['variante'])
            ws.write(row,6,instance['prezzoFloat'])
            ws.write(row,7,instance['prezzoAnagrafica'])
            row = row +1

        
        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'REPORTS',
        'pageTitle':'Controllo Prezzi',
        'linee': linee,
        'dtF': dtsFrom,
        'dtT': dtsTo,
        }
  


    return render(request, "Reports/produzione/tplControlloPrezzi.html", context)