from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *
from .orders import *
from .migrateDb import *
import os
import logging

loggerScheduler = logging.getLogger('schedule')
loggerError = logging.getLogger('metodo')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
@login_required
def vwConsole(request):
    console = ''
    uxReply = False
    if request.GET.get('fetchFromGeko', None):
        till =  int(request.GET.get('loop', 10))
        data = ''
        for i in range(till):
            data = scLoadOrderFromGeko()
        console = f"Looping:{ till }. ID Migrazione:{data}" 
        uxReply = True

    if request.GET.get('loadFromGeko', None):
        data = createOrderFromGeko()
        console = f"Righe Create: {data}" 
        uxReply = True

    if request.GET.get("readMail", False):
        mailsBefore = ProcessedEmail.objects.all().count()
        scFetchOrderByMail()
        mailsAfter = ProcessedEmail.objects.all().count()
        console = f"Lettura Mail Ordini effettuata. Ci sono {mailsAfter - mailsBefore} nuovi ordini." 
        uxReply = True

    if request.GET.get("loadOrders", False):
        ordersBefore = 0
        extract_dir = 'Metodo/media/attachmentExtract/'
        for file_name in os.listdir(extract_dir):
            if file_name.lower().endswith('.txt'):
                ordersBefore = ordersBefore + 1
        scImporthOrderByMail()
        
        ordersAfter = 0
        for file_name in os.listdir(extract_dir):
            if file_name.lower().endswith('.txt'):
                ordersAfter = ordersAfter + 1
        console = f"Ordini Caricati: {ordersAfter-ordersBefore}" 
        uxReply = True

    if request.GET.get("syncOrders", False):
        itemsPorcessed = scSyncOrders()
        console = f"Synched {itemsPorcessed} items." 
        uxReply = True

    context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Console',
            'console': console
        }
    if uxReply:
        return render(request, template_name='Console/uxReply.html', context=context)
    else:
        return render(request, template_name='Console/tplConsole.html', context=context)
