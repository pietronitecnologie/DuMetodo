from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *
from .orders import *
from .migrateDb import *
from .maintenance import *
from Plan.models import Location
from django.db.models import Q,F, Value, FloatField, Max
from django.db.models.functions import Extract, ExtractWeek, ExtractYear, Cast, Trim, Replace
import os, re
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

    if request.GET.get("maintenance", False):
        scMaintenance()
        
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

    #Aggiorna il databse anagrafica
    if request.GET.get("updateAnagrafica", False):
        loggerMetodo.info('AVVIO MANUALE: AGGIORNAMENTO ANAGRAFICA') 

        #strippo le stringe e comparo i prezzi
        anaAll = Anagrafica.objects.all()
        #for a in anaAll:
        #    a.articolo = a.articolo.strip()
        #    l = Linea.objects.filter(articolo = a.articolo).aggregate( prezzo_max = Max(Cast(Replace(F('prezzo_ea'),Value(","),Value(".")), FloatField())) )
        #    a.prezzo = l['prezzo_max']
        #    a.save()

        # se articolo non esiste
        ana = Anagrafica.objects.values_list('articolo',flat=True)
        ll = Linea.objects.filter(~Q(articolo__in=ana)).values('articolo','prezzo_ea').distinct()
        

        for l in ll:
            a = Anagrafica(articolo=l['articolo'], prezzo = float(l['prezzo_ea'].replace(",",".")))
            a.save()
        
        #remove duplicates
        
        for a in anaAll.reverse():
            if Anagrafica.objects.filter(articolo = a.articolo).count() > 1:
                a.delete()

        #Reparto
  #      for a in anaAll:
  #          try:
  #              articolo = a.articolo.strip()
  #              l = Linea.objects.filter(articolo__contains = articolo).latest('data_inserimento')
  #          except:
  #              continue
#
#            if l.appendice:
#                if 'R' in l.appendice:
#                    reparto = Location.objects.get(path__code = "GK01-ETT")
#                    a.location = reparto
#                if 'T' in l.appendice:
#                    reparto = Location.objects.get(path__code = "GK01-PLS")
#                    a.location = reparto            
#            a.save()

        console = f"Anagrafica aggioranata con {len(ll)} nuovi oggetti." 
        uxReply = True

   
    if request.GET.get("distinctTraccia", False):
        loggerMetodo.info('AVVIO MANUALE: MANUTENZIONE TRACCIATURE')
        trcc = Tracciabilita.objects.all()
        for t in trcc:
            within_5_minutes = t.data + datetime.timedelta(seconds=180)
            if Tracciabilita.objects.filter(rif_ordine = t.rif_ordine, chiave=t.chiave, valore=t.valore, data__range=[t.data, within_5_minutes]).count() > 1:
                t.delete()

        console = f"Tracciature Manutenuti" 
        uxReply = True


    if request.GET.get("deleteAttachment", False):
        attachment = request.GET.get("deleteAttachment", False)
        loggerMetodo.info(f'AVVIO MANUALE: CANCELLAZIONE ALLEGATO: {attachment}')
        deleteAttachment(attachment)
        console = f"Allegato {attachment} eliminato." 
        uxReply = True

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

    ordiniDoppi = ordiniConsegnatiDoppi()

    context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Console',
            'console': console,
            'ordersStuck':ordersStuck,
            'errori': errori,
            'ordinidoppi':ordiniDoppi,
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


def ordiniConsegnatiDoppi():
    ordCon = Ordine.objects.filter(stato="CON").values_list('rif_ordine', flat=True)
    ordAperti = Ordine.objects.filter(~Q(stato="CON"), rif_ordine__in=ordCon).filter(~Q(stato="ANN"))

    return ordAperti
