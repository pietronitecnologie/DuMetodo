from http.client import TEMPORARY_REDIRECT
from urllib import response
from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery
import os
import logging
import xlsxwriter

from Metodo import settings
from .models import *
from .mailing import sendEmail
from django.http import HttpResponse, FileResponse

from Prod import mailing



loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')
loggerOrdini = logging.getLogger('ordini')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
def vwEtichette(request):

    ordini = Ordine.objects.filter(Q(stato = "SPE") | Q(stato = "SPP"))

     
    if request.GET.get("export"):

        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=Etichette.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True})
        ws = wb.add_worksheet()

        for row, data in enumerate(ordini):
            ws.write(row,0,data.rif_ordine.lstrip('0'))
            ws.write(row,1,data.serie.lstrip('0'))
            ws.write(row,2,data.anno)
            
            barcode = str(data.serie.lstrip('0')) + str(data.rif_ordine.lstrip('0')) +str(data.anno)

            ws.write(row,3,barcode.strip())
        
        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Genera Etichette',
        'etichette' : ordini 
    }
    return render(request, template_name='Etichette/tplEtichette.html', context=context)
