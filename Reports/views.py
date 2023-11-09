from django.shortcuts import render, redirect
from .gekosas import consegneAltro, consegneContoLavoro, consegneMontaggio, consegneSciolti, consegneSchindler, suddivisioneTotale, statisticheTotale, syncOrdini, statisticheDiProduzione
import xlsxwriter
from django.http import HttpResponse
from datetime import datetime

from django.contrib.auth.decorators import login_required, user_passes_test

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

@user_passes_test(isGeko)
@login_required
def index(request):
    context = {
        "site": "Metodo",
        "app": "REPORTS",
    }

    return render(request, "Reports/index.html", context)

@user_passes_test(isGeko)
@login_required
def toolsConsegne(request):
    name = "test"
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


def commessa(request):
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