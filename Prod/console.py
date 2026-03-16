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
import datetime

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

    # Legge mail per range di date
    if request.method == 'POST' and request.POST.get('readMailDateRange'):
        data_da = request.POST.get('data_da')
        data_a = request.POST.get('data_a')
        
        try:
            # Converti le stringhe in date
            data_da_dt = datetime.datetime.strptime(data_da, '%Y-%m-%d').date()
            data_a_dt = datetime.datetime.strptime(data_a, '%Y-%m-%d').date()
            
            loggerMetodo.info(f'AVVIO MANUALE: scFetchOrderByMailDateRange - Da: {data_da} A: {data_a}')
            
            # Chiama la funzione per leggere le mail nel range di date
            mail_processate, ordini_importati, errori = scFetchOrderByMailDateRange(data_da_dt, data_a_dt)
            
            if errori:
                console = f"Mail processate: {mail_processate}, Ordini importati: {ordini_importati}. Errori: {len(errori)} - {', '.join(errori[:3])}"
            else:
                console = f"Completato! Mail processate: {mail_processate}, Ordini importati: {ordini_importati}"
            
            uxReply = True
            
        except ValueError as e:
            loggerMetodo.error(f'ERRORE FORMATO DATA: {e}')
            console = f"Errore nel formato delle date: {str(e)}"
            uxReply = True
        except Exception as e:
            loggerMetodo.error(f'ERRORE LETTURA MAIL PER RANGE DATE: {e}')
            console = f"Errore nella lettura delle mail: {str(e)}"
            uxReply = True

    #Aggiorna il databse anagrafica
    if request.GET.get("updateAnagrafica", False):
        loggerMetodo.info('AVVIO MANUALE: AGGIORNAMENTO ANAGRAFICA') 

        #strippo le stringe e comparo i prezzi
        anaAll = Anagrafica.objects.all()

        # se articolo non esiste
        ana = Anagrafica.objects.values_list('articolo',flat=True)
        ll = Linea.objects.filter(~Q(articolo__in=ana)).values('articolo','prezzo_ea').distinct()
        
        uloc = Location.objects.get(path__code = "GK01-UDEF")

        #agggiorno articoli e i prezzi non esistenti in anagrafica con quelli negli oridini.
        for l in ll:
            a = Anagrafica(articolo=l['articolo'], prezzo = float(l['prezzo_ea'].replace(",",".")))
            a.save()
        
            if uloc:
                a.location = uloc
                a.save()

            

        #remove duplicates
        for a in anaAll.reverse():
            if Anagrafica.objects.filter(articolo = a.articolo).count() > 1:
                a.delete()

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
    
    if request.GET.get('AckAllErrors', False):
        loggerMetodo.info('AVVIO MANUALE: ACCETTAZIONE TUTTI GLI ERRORI')
        errori_count = Errori.objects.filter(
            data_errore__gte=(datetime.datetime.today() - datetime.timedelta(days=30)),
            accettato=False
        ).count()
        
        Errori.objects.filter(
            data_errore__gte=(datetime.datetime.today() - datetime.timedelta(days=30)),
            accettato=False
        ).update(accettato=True)
        
        console = f"Accettati {errori_count} errori."
        uxReply = True

    # Aggiornamento prezzi massivo
    if request.method == 'POST' and request.POST.get('update_prices'):
        articolo = request.POST.get('articolo')
        nuovo_prezzo = request.POST.get('nuovo_prezzo')
        data_da = request.POST.get('data_da')
        data_a = request.POST.get('data_a')
        
        try:
            # Converti il prezzo in formato corretto
            nuovo_prezzo_str = str(nuovo_prezzo).replace('.', ',')
            
            # Filtra le linee nel periodo specificato per l'articolo
            linee_filtrate = Linea.objects.filter(
                articolo=articolo,
                data_scadenza__range=[data_da, data_a]
            ).exclude(Q(annullata=True) | Q(duplicata=True))
            
            linee_count = linee_filtrate.count()
            
            # Aggiorna il prezzo
            linee_filtrate.update(prezzo_ea=nuovo_prezzo_str)
            
            loggerMetodo.info(f'AGGIORNAMENTO PREZZI MASSIVO: {articolo} - {linee_count} linee aggiornate al prezzo {nuovo_prezzo}')
            console = f"Aggiornate {linee_count} linee per l'articolo {articolo} al prezzo {nuovo_prezzo}€"
            uxReply = True
            
        except Exception as e:
            loggerMetodo.error(f'ERRORE AGGIORNAMENTO PREZZI: {e}')
            console = f"Errore nell'aggiornamento prezzi: {str(e)}"
            uxReply = True

    ordersStuck = checkOrderStucks()
    errori = Errori.objects.filter(data_errore__gte = (datetime.datetime.today() - datetime.timedelta(days=30)) ).filter(accettato = False)

    ordiniDoppi = ordiniConsegnatiDoppi()
    
    # Lista articoli per datalist
    articoli_list = Anagrafica.objects.values_list('articolo', flat=True).distinct().order_by('articolo')
    
    # Data di oggi per i campi data
    today = datetime.date.today()

    context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'Console',
            'console': console,
            'ordersStuck':ordersStuck,
            'errori': errori,
            'ordinidoppi':ordiniDoppi,
            'articoli_list': articoli_list,
            'today': today,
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

    # Trova tutte le chiavi identificative degli ordini consegnati nell'anno corrente
    ordCon = Ordine.objects.filter(
        stato="CON",
        anno=datetime.date.today().year
    ).values_list('anno', 'serie', 'appendice', 'rif_ordine')

    # Costruisci un set di tuple per ricerca veloce
    ordCon_keys = set(ordCon)

    # Trova ordini aperti (non consegnati e non annullati) che hanno stessa chiave anno/serie/appendice/rif_ordine
    ordAperti = Ordine.objects.filter(
        ~Q(stato="CON"),
        ~Q(stato="ANN"),
        anno=datetime.date.today().year
    ).values('anno', 'serie', 'appendice', 'rif_ordine', 'id')

    # Filtra solo quelli che hanno la chiave tra quelle consegnate
    ordAperti_ids = [
        o['id'] for o in ordAperti
        if (o['anno'], o['serie'], o['appendice'], o['rif_ordine']) in ordCon_keys
    ]

    return Ordine.objects.filter(id__in=ordAperti_ids)

def scAddDescriptionFromOrders():
    #inserisco le descrizioni degli articoli dai file ordine
    extract_dir = 'Metodo/media/attachmentExtract/'
    for file_name in os.listdir(extract_dir):
        if file_name.lower().endswith('.txt'):
            file_path = os.path.join(extract_dir, file_name)
            try:
                #Parse txt file
                with open(file_path, 'rb') as file:
                    lines = file.readlines()
                    if lines:
                        #Parse Header
                        headers = lines[0].decode('utf-8').strip().split('@')
                        #Parse order lines
                        for line in lines[1:]:
                            d = {}
                            values = line.decode('latin-1').strip().split('@')
                            for i in range(len(headers)):
                                d[headers[i]] = values[i]
                            
                            if d.get('articolo', False):
                                try:
                                    a = Anagrafica.objects.get(articolo=d['articolo'])
                                    if d.get('descrizione', False):
                                        a.description = d['descrizione']
                                    a.save()
                                    
                                except Exception as e:
                                    loggerMetodo.error(f"Errore durante l'elaborazione del file {file_name}: {e}")
            except Exception as e:
                loggerMetodo.error(f"Errore durante l'apertura del file {file_name}: {e}")