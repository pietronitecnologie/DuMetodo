from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *
from .orders import *
from .migrateDb import *
import os
import logging
import datetime
from django.db.models import Q,F, Value, FloatField, Max
from django.db.models.functions import Extract, ExtractWeek, ExtractYear, Cast, Trim, Replace

loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')


def scMaintenance():
    #Aggiorna il databse anagrafica

    loggerMetodo.info('AVVIO MANUALE: AGGIORNAMENTO ANAGRAFICA') 

    #strippo le stringe e comparo i prezzi
    anaAll = Anagrafica.objects.all()

    # se articolo non esiste
    ana = Anagrafica.objects.values_list('articolo',flat=True)
    ll = Linea.objects.filter(~Q(articolo__in=ana)).values('articolo','prezzo_ea').distinct()
    
    uloc = Location.objects.get(path__code = "GK01-UDEF")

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

    loggerMetodo.info('AVVIO MANUALE: FINE AGGIORNAMENTO ANAGRAFICA')
    
    # Pulizia file tecnici più vecchi di un mese
    loggerMetodo.info('AVVIO PULIZIA FILE TECNICI')
    
    file_tecnici_path = 'Metodo/media/fileTecnici'
    if os.path.exists(file_tecnici_path):
        try:
            # Data limite: un mese fa
            one_month_ago = datetime.datetime.now() - datetime.timedelta(days=30)
            
            files_deleted = 0
            total_size_deleted = 0
            
            for filename in os.listdir(file_tecnici_path):
                file_path = os.path.join(file_tecnici_path, filename)
                
                # Verifica che sia un file (non una directory)
                if os.path.isfile(file_path):
                    # Ottieni la data di modifica del file
                    file_mtime = datetime.datetime.fromtimestamp(os.path.getmtime(file_path))
                    
                    # Se il file è più vecchio di un mese, eliminalo
                    if file_mtime < one_month_ago:
                        try:
                            file_size = os.path.getsize(file_path)
                            os.remove(file_path)
                            files_deleted += 1
                            total_size_deleted += file_size
                            loggerMetodo.info(f'File eliminato: {filename} (modificato il {file_mtime.strftime("%d/%m/%Y %H:%M")})')
                        except Exception as e:
                            loggerMetodo.error(f'Errore eliminando file {filename}: {str(e)}')
            
            if files_deleted > 0:
                size_mb = total_size_deleted / (1024 * 1024)
                loggerMetodo.info(f'PULIZIA FILE TECNICI COMPLETATA: {files_deleted} file eliminati, {size_mb:.2f} MB liberati')
            else:
                loggerMetodo.info('PULIZIA FILE TECNICI: Nessun file da eliminare')
                
        except Exception as e:
            loggerMetodo.error(f'Errore durante pulizia file tecnici: {str(e)}')
    else:
        loggerMetodo.warning(f'Directory file tecnici non trovata: {file_tecnici_path}')
