from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *
from .orders import *
from .migrateDb import *
from django.db.models import Q,F
import os
import logging

loggerMetodo = logging.getLogger('metodo')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGekoAdmin)
@login_required
def vwConsole(request):
    console = ''
    uxReply = False

#    #Cerca nuovi ordini da geko e li mette nel modello gekosas
#    if request.GET.get('fetchFromGeko', None):
#        loggerMetodo.info('AVVIO MANUALE: scLoadOrderFromGeko')       
#        till =  int(request.GET.get('loop', 10))
#        data = ''
#        for i in range(till):
#            data = scLoadOrderFromGeko()
#        console = f"Looping:{ till }. ID Migrazione:{data}" 
#        uxReply = True

#    #Carica ordini da Geko
#    if request.GET.get('loadFromGeko', None):
#        loggerMetodo.info('AVVIO MANUALE: createOrderFromGeko') 
#        data = createOrderFromGeko()
#        console = f"Righe Create: {data}" 
#        uxReply = True

    #Legge email in cerca di ordini e scarica i file
    if request.GET.get("readMail", False):
        loggerMetodo.info('AVVIO MANUALE: scFetchOrderByMail') 
        mailsBefore = ProcessedEmail.objects.all().count()
        scFetchOrderByMail()
        mailsAfter = ProcessedEmail.objects.all().count()
        console = f"Lettura Mail Ordini effettuata. Ci sono {mailsAfter - mailsBefore} nuovi ordini." 
        uxReply = True

    #Carica Ordini da file
    if request.GET.get("loadOrders", False):
        loggerMetodo.info('AVVIO MANUALE: scImportOrderByMail') 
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

    #Sync Orders with Gekosas
#    if request.GET.get("syncOrders", False):
#        loggerMetodo.info('AVVIO MANUALE: scSyncOrders') 
#        itemsPorcessed = scSyncOrders()
#        console = f"Synched {itemsPorcessed} items." 
#        uxReply = True

    #Aggiorna il databse anagrafica
    if request.GET.get("updateAnagrafica", False):
        loggerMetodo.info('AVVIO MANUALE: AGGIORNAMENTO ANAGRAFICA') 
        anaAll = Anagrafica.objects.all()
        for a in anaAll:
            a.articolo = a.articolo.strip()
            a.save()

        ana = Anagrafica.objects.values_list('articolo',flat=True)
        ll = Linea.objects.filter(~Q(articolo__in=ana)).values('articolo','prezzo_ea').distinct()
        for l in ll:
            a = Anagrafica(articolo=l['articolo'], prezzo = float(l['prezzo_ea'].replace(",",".")))
            a.save()
        
        #remove duplicates
        
        for a in anaAll.reverse():
            if Anagrafica.objects.filter(articolo = a.articolo).count() > 1:
                a.delete()

        console = f"Anagrafica aggioranata con {len(ll)} nuovi oggetti." 
        uxReply = True

 
#    if request.GET.get("distinctOrdine", False):
#        loggerMetodo.info('AVVIO MANUALE: MANUTENZIONE ORDINI')
#        ords = Ordine.objects.all()
#        for o in ords:
#            if Ordine.objects.filter(rif_ordine = o.rif_ordine, anno=o.anno, serie=o.serie, appendice = o.appendice).count() > 1:
#                o.delete()
#
#        console = f"Ordini Manutenuti" 
#        uxReply = True

   
    if request.GET.get("distinctTraccia", False):
        loggerMetodo.info('AVVIO MANUALE: MANUTENZIONE TRACCIATURE')
        trcc = Tracciabilita.objects.all()
        for t in trcc:
            within_5_minutes = t.data + datetime.timedelta(seconds=180)
            if Tracciabilita.objects.filter(rif_ordine = t.rif_ordine, chiave=t.chiave, valore=t.valore, data__range=[t.data, within_5_minutes]).count() > 1:
                t.delete()

        console = f"Tracciature Manutenuti" 
        uxReply = True

#    if request.GET.get("deleteLinee", False):
#        loggerMetodo.info('AVVIO MANUALE: CANCELLAZIONE LINEE')
#        ll = Linea.objects.all()
#        #ss = Stored_Item.objects.values_list('linea', flat=True)
#
#        for l in ll:
#            try:
#                l.delete()
#            except:
#                pass
#
#        console = f"Linee Eliminte" 
#        uxReply = True

    if request.GET.get("deleteAttachment", False):
        attachment = request.GET.get("deleteAttachment", False)
        loggerMetodo.info(f'AVVIO MANUALE: CANCELLAZIONE ALLEGATO: {attachment}')
        deleteAttachment(attachment)
        console = f"Allegato {attachment} eliminato." 
        uxReply = True

#    if request.GET.get("deleteEmail", False):
#        loggerMetodo.info('AVVIO MANUALE: CANCELLAZIONE EMAIL')
#        ll = ProcessedEmail.objects.all()
#        #ss = Stored_Item.objects.values_list('linea', flat=True)
#
#        for l in ll:
#            try:
#                l.delete()
#            except:
#                pass
#
#        console = f"Email Eliminte" 
#        uxReply = True

    if request.GET.get('AckError', False):
        errorid = request.GET.get('AckError', False)
        try:
            e = Errori.objects.get(id = errorid)
            e.accettato = True
            e.save()
        except:
            pass

    ordersStuck = checkOrderStucks()
    errori = Errori.objects.filter(data_errore__gte = (datetime.datetime.today() - datetime.timedelta(days=30)) ).filter(accettato = False)

    context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Console',
            'console': console,
            'ordersStuck':ordersStuck,
            'errori': errori,
        }

    if uxReply:
        return render(request, template_name='Console/uxReply.html', context=context)
    else:
        return render(request, template_name='Console/tplConsole.html', context=context)

@user_passes_test(isGeko)
@login_required
def vwLog(request):
    logname =request.GET.get("log", False)
    path = f'Metodo/media/logs/metodo.log'
    
    if logname == 'ordini':
        path = f'Metodo/media/logs/ordini.log'

    if logname == 'scheduler':
        path = f'Metodo/media/logs/schedulazioni.log'

    if logname == 'metodo':
        path = f'Metodo/media/logs/metodo.log'

    f = open(path, 'r')
    logData = f.readlines()
    f.close()

    context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Log',
            'logData': logData,
        }

    return render(request, template_name='Console/uxLog.html', context=context)

def checkOrderStucks():
    ordersStuck = []
    extract_dir = 'Metodo/media/attachmentExtract/'
    
    for file_name in os.listdir(extract_dir):
        ordersStuck.append(file_name)
    
    return ordersStuck

def deleteAttachment(filename):
    attachmentPath = f'Metodo/media/attachmentExtract/{filename}'
    
    os.remove(attachmentPath)
    return True
