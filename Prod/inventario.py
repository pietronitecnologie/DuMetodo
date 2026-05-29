from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery, Max
from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse
import os
import datetime
import logging
import re
import csv
from io import StringIO
import xml.etree.ElementTree as ET

from .models import *
from .mailing import sendEmail
from django.http import HttpResponse
import xlsxwriter

loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')
loggerOrdini = logging.getLogger('ordini')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwInventario(request):
    
    if request.POST:
        articolo = request.POST.get('articolo', False)
        variante = request.POST.get('variante', False)
        qta = request.POST.get('qta', False)
        data = datetime.datetime.now()

        dati = Inventario.objects.all().order_by('-data')
        codici_componente = CodiceComponente.objects.filter(attivo=True).order_by('codice', 'variante')

        context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Inventario',
        'dati': dati,
        'codici_componente': codici_componente,
        }

        return render(request, template_name='Inventario/uixListaInventario.html', context=context)

     #DOWNLOAD REPORT
    if request.GET.get("export"):
        export = request.GET.get("export")
        year = request.GET.get("year", None)
        
        # create the HttpResponse object ...
        filename = f"Inventario_{year}.xlsx" if year else "Inventario.xlsx"
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f"attachment; filename={filename}"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        if export == '1':
            articoli = Inventario.objects.values('articolo', 'variante').annotate(tot=Sum('qta'))
        elif export == '3' and year:
            # Export per anno specifico
            articoli = Inventario.objects.filter(data__year=year).values('articolo','variante', 'qta', 'data').order_by('-data')
        else:
            articoli = Inventario.objects.values('articolo','variante', 'qta', 'data')

        # Formattazione celle
        header_format = wb.add_format({'bold': True, 'bg_color': '#4472C4', 'font_color': 'white'})
        date_format = wb.add_format({'num_format': 'dd/mm/yyyy hh:mm'})
        number_format = wb.add_format({'num_format': '#,##0'})

        row = 1
        ws.write(0,0,"Articolo", header_format)
        ws.write(0,1,"Variante", header_format)
        ws.write(0,2,"Quantita", header_format)
        if export in ["2", "3"]:
            ws.write(0,3,"Data", header_format)

        for instance in articoli:
            try:
                ws.write(row,0,instance['articolo'])
            except:
                pass
            try:
                ws.write(row,1,instance['variante'] if instance['variante'] else '')
            except:
                pass
            try:
                if export == '1':
                    ws.write(row,2,instance['tot'], number_format)
                else:
                    ws.write(row,2,instance['qta'], number_format)
            except:
                pass
            if export in ["2", "3"]:
                try:
                    ws.write(row,3,instance['data'], date_format)
                except:
                    pass
                
            row = row +1

        # Auto-fit colonne
        ws.set_column(0, 0, 20)
        ws.set_column(1, 1, 20)
        ws.set_column(2, 2, 12)
        if export in ["2", "3"]:
            ws.set_column(3, 3, 18)
        
        wb.close()
        return response

    dati = Inventario.objects.all().order_by('-data')
    codici_componente = CodiceComponente.objects.filter(attivo=True).order_by('codice', 'variante')

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Inventario',
        'dati': dati,
        'codici_componente': codici_componente,
    }

    if request.GET.get('uixList', False):
        return render(request, template_name='Inventario/uixListaInventario.html', context=context)
    else:
        return render(request, template_name='Inventario/tplInventario.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwAddInventario(request):
    
    articolo = request.POST.get('articolo', False)
    variante = request.POST.get('variante', False)
    qta = request.POST.get('qta', False)
    data = datetime.datetime.now()

    # Cerca o crea il CodiceComponente
    codice_comp, created = CodiceComponente.objects.get_or_create(
        codice=articolo,
        variante=variante if variante else None,
        defaults={
            'descrizione': f'Aggiunto da inventario il {data.strftime("%d/%m/%Y")}',
            'attivo': True,
        }
    )
    
    # Crea l'item inventario collegato al CodiceComponente
    item = Inventario(
        componente=codice_comp,
        articolo=articolo,  # Manteniamo anche il legacy per retrocompatibilità
        variante=variante if variante else None,
        qta=qta,
        data=data
    )
    item.save()

    dati = Inventario.objects.all().order_by('-data')
    codici_componente = CodiceComponente.objects.filter(attivo=True).order_by('codice', 'variante')

    context = {
    'site': 'METODO',
    'app': 'Production',
    'pageTitle':'Inventario',
    'dati': dati,
    'codici_componente': codici_componente,
    }

    return render(request, template_name='Inventario/uixListaInventario.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwRichiestaMateriale(request):
    
    if request.POST:
        codice = request.POST.get('codice', False)
        if codice:
            codice = codice.upper()
        variante = request.POST.get('variante', False)
        if variante:
            variante = variante.upper()
        reparto_code = request.POST.get('reparto',False)
        data = datetime.datetime.now()
        try:
            reparto =Location.objects.get(path__code = reparto_code)
            urgente = request.POST.get('urgente', 'off')
            itm = RichiesteMateriali.objects.get(codice=codice, variante=variante, materiale_ricevuto=False, reparto=reparto)
            
            if urgente == 'on':
                itm.materiale_urgente = True

            if itm.numero_richieste:
                itm.numero_richieste = itm.numero_richieste + 1
            else:
                itm.numero_richieste

            itm.data_richiesta = data
            itm.save()
        except:
            urgente = request.POST.get('urgente', 'off')
            if urgente == 'on':
                bUrgente =  True
            else:
                bUrgente = False
            reparto =Location.objects.get(path__code = reparto_code)
            itm = RichiesteMateriali(codice = codice, variante= variante, data_richiesta = data, mail_inviata_1=False, mail_inviata_2=False, mail_inviata_3=False, materiale_ricevuto = False, numero_richieste=1, reparto=reparto, materiale_urgente=bUrgente)
            itm.save()


        dati = RichiesteMateriali.objects.filter(materiale_ricevuto=False, reparto=reparto).order_by("-data_richiesta")
        
        # Aggiungi informazione su esistenza nell'anagrafica componenti
        for item in dati:
            # Verifica se esiste nell'anagrafica CodiceComponente
            item.esiste_in_anagrafica = CodiceComponente.objects.filter(
                codice=item.codice,
                variante=item.variante if item.variante else None
            ).exists()
        
        context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Richiesta Materiale',
        'dati': dati,
        }

        return render(request, template_name='Inventario/uixListaMateriale.html', context=context)


    ricezione  = request.GET.get('ricezione', False)
    mail = request.GET.get('mail', False)
    delete  = request.GET.get('delete', False)

    if delete:
        id = request.GET.get('id', False)
        if id:
            itm = RichiesteMateriali.objects.get(id=id)
            itm.delete()
            response = HttpResponse(headers={"HX-Refresh": "true"})
            response.write("Richiesta eliminata")  
            return response
        else:
            print('No ID') 
            response = HttpResponse(headers={"HX-Refresh": "false"})
            response.write("No ID provided for deletion")
            

    if ricezione:
        id = request.GET.get('id', False)
        if id:
            itm = RichiesteMateriali.objects.get(id=id)
            itm.materiale_ricevuto = True
            itm.save()
            response = HttpResponse(headers={"HX-Refresh": "false"}) #refresh page on response
            response.write("Ricevuto")
            return response
        else:
            print('No ID') 

    if mail:
        metodoMail = Configuration.objects.get(chiave="EMAIL_METODO_ADDRESS").valore
        gekoMail = Configuration.objects.get(chiave="EMAIL_MAGAZZINO_GEKO").valore
        dmgMail = Configuration.objects.get(chiave="EMAIL_MAGAZZINO_DMG_1").valore
        dmgMail += ","+Configuration.objects.get(chiave="EMAIL_MAGAZZINO_DMG_2").valore
        id = request.GET.get('id', False)
        ids = request.GET.get('ids', False)  # Nuova gestione per ID multipli
        all = request.GET.get('all', False)
        type = request.GET.get('type', False)
        preview = request.GET.get('preview', False)  # Nuova modalità preview
        confirm = request.GET.get('confirm', False)  # Conferma invio

        # Invia mail per articoli selezionati tramite checkbox
        if ids and type:
            # Dividi gli ID separati da virgola
            id_list = [int(x.strip()) for x in ids.split(',') if x.strip()]
            itms = RichiesteMateriali.objects.filter(id__in=id_list)
            
            if not itms.exists():
                response = HttpResponse(headers={"HX-Refresh": "false"})
                response.write("Nessun articolo selezionato")
                return response
            
            subject = f"Richiesta Materiale - {type}"
            testo = f"Salve, <br>Con la presente si richiedono i codici: <br><br>"
            
            articoli_list = []
            for itm in itms:
                if itm.variante:
                    code = f"{itm.codice}.{itm.variante}"
                else:
                    code = f"{itm.codice}"
                articoli_list.append(code)

                if type == "Mancante":
                    testo += f"{code} - Materiale in esaurimento. <br>"

                if type == "Urgente":
                    testo += f"{code} - Materiale Urgente per commessa. <br>"

                if type == "Sollecito":
                    testo += f"{code} - Sollecito Materiale. <br>"

            testo += f"<br>Saluti<br>"
            
            # Se è in modalità preview, restituisce solo il template del modal
            if preview:
                context = {
                    'subject': subject,
                    'testo': testo,
                    'ids': ids,
                    'type': type,
                    'destinatari': f"{dmgMail}, {gekoMail}",
                    'num_articoli': len(articoli_list)
                }
                return render(request, template_name='Inventario/uxModalPreviewMail.html', context=context)
            
            # Se è confermato, invia la mail e aggiorna i record
            if confirm:
                for itm in itms:
                    if type == "Mancante":
                        itm.mail_inviata_1 = True
                        itm.save()
                    if type == "Urgente":
                        itm.mail_inviata_2 = True
                        itm.save()
                    if type == "Sollecito":
                        itm.mail_inviata_3 = True
                        itm.save()
                
                sendEmail(subject, testo, metodoMail, dmgMail, gekoMail)
                
                response = HttpResponse(headers={"HX-Refresh": "true"})
                response.write("Mail inviata")
                return response

        #invia singla richiesta
        if id and type:
            itm = RichiesteMateriali.objects.get(id=id)
            if itm.variante:
                code= f"{itm.codice}.{itm.variante}"
            else:
                code= f"{itm.codice}"

            if type == "Mancante":
                subject = f"Richiesta Materiale - {code} - Materiale in esaurimento"
                testo =  f"Con la presente si richiede {code} - Materiale in esaurimento. <br>"
                sendEmail(subject,testo,metodoMail,dmgMail,gekoMail)
                itm.mail_inviata_1 = True
                itm.save()

            if type == "Urgente":
                subject = f"Richiesta Materiale Urgente - {code} - Per Commessa"
                testo =  f"Con la presente si richiede {code} - Materiale Urgente per commessa. <br>"
                sendEmail(subject,testo,metodoMail,dmgMail,gekoMail)
                itm.mail_inviata_2 = True
                itm.save()

            if type == "Sollecito":
                subject = f"Sollecito di richiesta Materiale - {code} - Materiale Esaurito"
                testo =  f"Con la presente si richiede {code} - Materiale Esaurito. <br>"
                sendEmail(subject,testo,metodoMail,dmgMail,gekoMail)
                itm.mail_inviata_3 = True
                itm.save()

        #invia tutte le richieste
        if all and type:
            reparto = request.GET.get('reparto', False)
            itms = RichiesteMateriali.objects.filter(materiale_ricevuto=False, mail_inviata_1=False, mail_inviata_2=False, mail_inviata_3=False, reparto__path__code=reparto)
            subject = f"Richiesta Materiale"
            testo =  f"Salve, <br> Con la presente si richiedono i codici: <br><br>"
            for itm in itms:
                if itm.variante:
                    code= f"{itm.codice}.{itm.variante}"
                else:
                    code= f"{itm.codice}"

                if type == "Mancante":
                    testo +=  f"{code} - Materiale in esaurimento. <br>"
                    itm.mail_inviata_1 = True
                    itm.save()

                if type == "Urgente":
                    testo +=  f"{code} - Materiale Urgente per commessa. <br>"
                    itm.mail_inviata_2 = True
                    itm.save()

                if type == "Sollecito":
                    testo +=  f"{code} - Sollecito Materiale. <br>"
                    itm.mail_inviata_3 = True
                    itm.save()

            testo +=  f"<br>Saluti<br>"
            sendEmail(subject,testo,metodoMail,dmgMail,gekoMail)

        response = HttpResponse(headers={"HX-Refresh": "true"}) #refresh page on response
        response.write("Mail inviata")
        return response
    else:
        print('No ID') 

    page = request.GET.get('page',"GK01-PLS")
    reparto =Location.objects.get(path__code = page)
    dati = RichiesteMateriali.objects.filter(materiale_ricevuto=False, reparto = reparto).order_by("-data_richiesta")
    
    # Aggiungi informazione su esistenza nell'anagrafica componenti
    for item in dati:
        # Verifica se esiste nell'anagrafica CodiceComponente
        item.esiste_in_anagrafica = CodiceComponente.objects.filter(
            codice=item.codice,
            variante=item.variante if item.variante else None
        ).exists()

    # DOWNLOAD REPORT MATERIALI
    if request.GET.get("export"):
        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f"attachment; filename=RichiesteMateriali_{reparto.path.code}.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        row = 1
        ws.write(0,0,"Codice")
        ws.write(0,1,"Variante")
        ws.write(0,2,"In Anagrafica")
        ws.write(0,3,"Data Richiesta")
        ws.write(0,4,"Numero Richieste")
        ws.write(0,5,"Materiale Urgente")
        ws.write(0,6,"Mail Mancante")
        ws.write(0,7,"Mail Urgente")
        ws.write(0,8,"Mail Sollecito")

        for instance in dati:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            # Verifica esistenza nell'anagrafica
            esiste_in_anagrafica = CodiceComponente.objects.filter(
                codice=instance.codice,
                variante=instance.variante if instance.variante else None
            ).exists()
            
            ws.write(row,0,instance.codice or '')
            ws.write(row,1,instance.variante or '')
            ws.write(row,2,"Sì" if esiste_in_anagrafica else "No")
            ws.write(row,3,instance.data_richiesta, format2)
            ws.write(row,4,instance.numero_richieste or 0)
            ws.write(row,5,"Sì" if instance.materiale_urgente else "No")
            ws.write(row,6,"Sì" if instance.mail_inviata_1 else "No")
            ws.write(row,7,"Sì" if instance.mail_inviata_2 else "No")
            ws.write(row,8,"Sì" if instance.mail_inviata_3 else "No")
            row = row + 1

        wb.close()
        return response

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Richiesta Materiale',
        'dati': dati,
        'reparto': reparto.path.code,
    }
    if request.GET.get('uixList', False):
        return render(request, template_name='Inventario/uixListaMateriale.html', context=context)
    else:
        if page == "GK01-PLS": 
            return render(request, template_name='Inventario/tplRichiestaMaterialiPls.html', context=context)
        else:
            return render(request, template_name='Inventario/tplRichiestaMaterialiElett.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwInserimentoManualeDDT(request):
    """
    View per inserire manualmente DDT in ingresso con i loro materiali
    Usa i modelli DDTIngresso e MaterialeIngresso
    """
    if request.method == 'POST':
        try:
            # Recupera i dati del DDT
            numero_ddt = request.POST.get('numero_ddt', '').strip()
            data_ddt_str = request.POST.get('data_ddt', '').strip()
            fornitore = request.POST.get('fornitore', '').strip()
            ddt_id = request.POST.get('ddt_id', '').strip()
            
            # Recupera i dati del materiale
            codice = request.POST.get('codice', '').strip()
            variante = request.POST.get('variante', '').strip()
            descrizione = request.POST.get('descrizione', '').strip()
            quantita = request.POST.get('quantita', '').strip()
            unita_misura = request.POST.get('unita_misura', 'EA')
            prezzo_unitario = request.POST.get('prezzo_unitario', '').strip()
            data_ingresso_str = request.POST.get('data_ingresso', '').strip()
            note = request.POST.get('note', '').strip()
            
            # Validazione campi obbligatori
            if not codice or not quantita:
                messages.error(request, 'Codice e Quantità sono campi obbligatori')
                return redirect('inserimento_manuale_ddt')
            
            # Converti le date
            data_ddt = None
            if data_ddt_str:
                data_ddt = datetime.datetime.strptime(data_ddt_str, '%Y-%m-%d').date()
            
            data_ingresso = None
            if data_ingresso_str:
                data_ingresso = datetime.datetime.strptime(data_ingresso_str, '%Y-%m-%d').date()
            else:
                data_ingresso = datetime.date.today()
            
            # Recupera o crea il DDT
            if ddt_id:
                # Usa un DDT esistente
                ddt = DDTIngresso.objects.get(pk=ddt_id)
            else:
                # Crea un nuovo DDT
                ddt = DDTIngresso(
                    numero_ddt=numero_ddt if numero_ddt else None,
                    data_ddt=data_ddt,
                    fornitore=fornitore if fornitore else None,
                    elaborato=True,  # DDT inserito manualmente è già elaborato
                    utente=request.user
                )
                ddt.save()
            
            # Crea il materiale
            materiale = MaterialeIngresso(
                ddt=ddt,
                codice=codice,
                variante=variante if variante else None,
                descrizione=descrizione if descrizione else None,
                quantita=float(quantita),
                unita_misura=unita_misura,
                prezzo_unitario=float(prezzo_unitario) if prezzo_unitario else None,
                data_ingresso=data_ingresso,
                verificato=True,  # Materiale inserito manualmente è verificato
                note=note if note else None
            )
            materiale.save()
            
            # Crea/Aggiorna anche il CodiceComponente se non esiste
            componente, created = CodiceComponente.objects.get_or_create(
                codice=codice,
                variante=variante if variante else None,
                defaults={
                    'descrizione': descrizione if descrizione else None,
                    'um': unita_misura,
                    'prezzo_medio': float(prezzo_unitario) if prezzo_unitario else None,
                    'fornitore': fornitore if fornitore else None,
                }
            )
            
            messages.success(request, f'Materiale inserito: {codice} - Qta: {quantita} nel DDT {ddt.numero_ddt or ddt.id}')
            
            # Se l'utente vuole continuare ad inserire righe dello stesso DDT
            if request.POST.get('continua_inserimento'):
                # Mantieni i dati del DDT nel contesto
                return redirect(f"{reverse('inserimento_manuale_ddt')}?ddt_id={ddt.id}&numero_ddt={ddt.numero_ddt or ''}&data_ddt={ddt.data_ddt or ''}&fornitore={ddt.fornitore or ''}")
            else:
                return redirect('ricerca_materiali')
            
        except ValueError as e:
            messages.error(request, f'Errore nei dati inseriti: {str(e)}')
            return redirect('inserimento_manuale_ddt')
        except Exception as e:
            messages.error(request, f'Errore durante il salvataggio: {str(e)}')
            return redirect('inserimento_manuale_ddt')
    
    # GET - mostra il form
    # Pre-compila i campi se ci sono parametri nell'URL
    ddt_id = request.GET.get('ddt_id', '')
    numero_ddt = request.GET.get('numero_ddt', '')
    data_ddt = request.GET.get('data_ddt', '')
    fornitore = request.GET.get('fornitore', '')
    
    # Recupera tutti i DDT disponibili per il dropdown
    ddt_disponibili = DDTIngresso.objects.all().order_by('-data_elaborazione')
    
    # Recupera i materiali del DDT selezionato
    ddt_materiali = None
    if ddt_id:
        try:
            ddt = DDTIngresso.objects.get(pk=ddt_id)
            ddt_materiali = ddt.materiali.all().order_by('-data_ingresso')
        except DDTIngresso.DoesNotExist:
            pass
    
    # Recupera i codici componente per l'autocomplete
    codici_componente = CodiceComponente.objects.filter(attivo=True).order_by('codice', 'variante')
    
    # Lista unità di misura
    list_um = [{'value': um[0], 'label': um[1]} for um in LIST_UM]
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Inserimento Manuale DDT',
        'ddt_disponibili': ddt_disponibili,
        'codici_componente': codici_componente,
        'list_um': list_um,
        'ddt_id': ddt_id,
        'numero_ddt': numero_ddt,
        'data_ddt': data_ddt,
        'fornitore': fornitore,
        'ddt_materiali': ddt_materiali,
    }
    
    return render(request, template_name='Inventario/tplInserimentoManualeDDT.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwMaterialiDDT(request):
    """
    View per caricare dinamicamente i materiali di un DDT via HTMX
    """
    ddt_id = request.GET.get('ddt_select', '')
    
    materiali = None
    if ddt_id:
        try:
            ddt = DDTIngresso.objects.get(pk=ddt_id)
            materiali = ddt.materiali.all().order_by('-data_ingresso')
        except DDTIngresso.DoesNotExist:
            pass
    
    context = {
        'materiali': materiali,
    }
    
    return render(request, template_name='Inventario/uixMaterialiDDT.html', context=context)


def parse_ddt_import_file(file_content):
    """
    Funzione per parsare il file TXT/CSV di importazione DDT
    Il file ha separatore ';' e contiene informazioni sui documenti di trasporto
    Ritorna una tupla (lista di dizionari con i dati parsati, lista di righe scartate con motivi)
    """
    righe_ddt = []
    righe_scartate = []
    
    # Leggi il contenuto del file
    file_io = StringIO(file_content)
    csv_reader = csv.DictReader(file_io, delimiter=';', quotechar='"')
    
    # Debug: stampa le colonne lette
    colonne = csv_reader.fieldnames if csv_reader.fieldnames else []
    loggerMetodo.info(f"Colonne trovate nel file: {colonne}")
    
    riga_num = 1  # Riga 1 è l'intestazione
    for row in csv_reader:
        riga_num += 1
        
        # Salta le righe vuote o che non hanno codice articolo
        codice_articolo = row.get('Codice articolo', '').strip()
        
        # Debug per la prima riga
        if riga_num == 2:
            loggerMetodo.info(f"Riga 2 - Codice articolo: '{codice_articolo}'")
            loggerMetodo.info(f"Riga 2 - Dati completi: {dict(row)}")
        
        if not codice_articolo:
            righe_scartate.append({
                'riga': riga_num,
                'motivo': 'Codice articolo mancante',
                'dati': f"Num.Doc: {row.get('Numero documento e appendice', '')}, Desc: {row.get('Descrizione articolo/conto', '')[:50]}"
            })
            continue
            
        # Estrai i dati dalla riga
        numero_documento = row.get('Numero documento e appendice', '').strip()
        data_str = row.get('Data', '').strip()
        ragione_sociale = row.get('Ragione sociale', '').strip()
        descrizione = row.get('Descrizione articolo/conto', '').strip()
        um = row.get("Unita' di misura", '').strip() or 'EA'
        quantita_str = row.get("Quantita'", '').strip()
        
        # Converti la quantità (formato italiano con virgola)
        quantita = 0.0
        if quantita_str:
            try:
                quantita = float(quantita_str.replace(',', '.'))
            except ValueError:
                righe_scartate.append({
                    'riga': riga_num,
                    'motivo': f'Quantità non valida: {quantita_str}',
                    'dati': f'Codice: {codice_articolo}, Desc: {descrizione[:50]}'
                })
                continue
        
        # Salta se quantità è 0
        if quantita == 0:
            righe_scartate.append({
                'riga': riga_num,
                'motivo': 'Quantità uguale a zero',
                'dati': f'Codice: {codice_articolo}, Desc: {descrizione[:50]}'
            })
            continue
        
        # Converti la data (formato DD/MM/YYYY)
        data_ddt = None
        if data_str:
            try:
                data_ddt = datetime.datetime.strptime(data_str, '%d/%m/%Y').date()
            except ValueError:
                data_ddt = datetime.date.today()
        else:
            data_ddt = datetime.date.today()
        
        # Aggiungi alla lista
        righe_ddt.append({
            'numero_ddt': numero_documento,
            'data_ddt': data_ddt,
            'fornitore': ragione_sociale,
            'codice': codice_articolo,
            'descrizione': descrizione,
            'quantita': quantita,
            'unita_misura': um,
        })
    
    return righe_ddt, righe_scartate


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwImportaDDTDaFile(request):
    """
    View per importare DDT da file TXT/CSV
    """
    if request.method == 'POST':
        try:
            # Verifica che ci sia un file
            if 'file_ddt' not in request.FILES:
                messages.error(request, 'Nessun file selezionato')
                return redirect('importa_ddt_file')
            
            file_ddt = request.FILES['file_ddt']
            
            # Verifica estensione file (case-insensitive)
            file_name_lower = file_ddt.name.lower()
            if not (file_name_lower.endswith('.txt') or file_name_lower.endswith('.csv')):
                messages.error(request, f'Il file deve essere in formato TXT o CSV. File ricevuto: {file_ddt.name}')
                return redirect('importa_ddt_file')
            
            # Leggi il contenuto del file
            file_content = file_ddt.read().decode('utf-8')
            
            # Parsa il file
            righe_ddt, righe_scartate = parse_ddt_import_file(file_content)
            
            # Mostra le righe scartate
            if righe_scartate:
                for scartata in righe_scartate:
                    messages.warning(request, 
                        f"Riga {scartata['riga']} scartata: {scartata['motivo']} - {scartata['dati']}")
            
            if not righe_ddt:
                messages.error(request, 'Nessuna riga valida trovata nel file')
                return redirect('importa_ddt_file')
            
            # Raggruppa le righe per DDT (stesso numero DDT e fornitore)
            ddt_groups = {}
            for riga in righe_ddt:
                key = (riga['numero_ddt'], riga['fornitore'], riga['data_ddt'])
                if key not in ddt_groups:
                    ddt_groups[key] = []
                ddt_groups[key].append(riga)
            
            # Crea i DDT e i materiali
            ddt_creati = 0
            materiali_creati = 0
            
            for (numero_ddt, fornitore, data_ddt), materiali in ddt_groups.items():
                # Crea o recupera il DDT
                ddt, created = DDTIngresso.objects.get_or_create(
                    numero_ddt=numero_ddt,
                    fornitore=fornitore,
                    data_ddt=data_ddt,
                    defaults={
                        'elaborato': True,
                        'utente': request.user,
                    }
                )
                
                if created:
                    ddt_creati += 1
                
                # Crea i materiali
                for materiale_data in materiali:
                    # Verifica se il materiale esiste già
                    materiale_esistente = MaterialeIngresso.objects.filter(
                        ddt=ddt,
                        codice=materiale_data['codice'],
                        data_ingresso=data_ddt
                    ).first()
                    
                    if not materiale_esistente:
                        materiale = MaterialeIngresso(
                            ddt=ddt,
                            codice=materiale_data['codice'],
                            descrizione=materiale_data['descrizione'],
                            quantita=materiale_data['quantita'],
                            unita_misura=materiale_data['unita_misura'],
                            data_ingresso=data_ddt,
                            verificato=False,  # Da verificare manualmente
                        )
                        materiale.save()
                        materiali_creati += 1
                        
                        # Crea/Aggiorna anche il CodiceComponente se non esiste
                        componente, comp_created = CodiceComponente.objects.get_or_create(
                            codice=materiale_data['codice'],
                            defaults={
                                'descrizione': materiale_data['descrizione'],
                                'um': materiale_data['unita_misura'],
                                'fornitore': fornitore,
                            }
                        )
            
            messages.success(request, 
                f'Importazione completata: {ddt_creati} DDT creati, {materiali_creati} materiali importati')
            return redirect('inserimento_manuale_ddt')
            
        except Exception as e:
            loggerMetodo.error(f"Errore durante l'importazione DDT: {str(e)}")
            messages.error(request, f'Errore durante l\'importazione: {str(e)}')
            return redirect('importa_ddt_file')
    
    # GET - mostra il form di upload
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Importa DDT da File',
    }
    
    return render(request, template_name='Inventario/tplImportaDDTFile.html', context=context)


def parse_ddt_xml_file(file_content):
    """
    Funzione per parsare il file XML esportato dal gestionale aziendale
    Il file contiene documenti di trasporto in formato XML con la struttura:
    <Docs>
        <Doc>
            <DocType>5</DocType>
            <DocNumber>5</DocNumber>
            <DocDate>2026-01-07</DocDate>
            <Anag><Name>...</Name>...</Anag>
            <DocRows>
                <DocRow>
                    <Product><Code>...</Code></Product>
                    <Description>...</Description>
                    <Quantity>...</Quantity>
                    ...
                </DocRow>
            </DocRows>
        </Doc>
    </Docs>
    
    Ritorna una tupla (lista di dizionari con i dati parsati, lista di righe scartate con motivi)
    """
    righe_ddt = []
    righe_scartate = []
    
    try:
        # Parsa il file XML
        root = ET.fromstring(file_content)
        
        # Verifica che il root sia <Docs>
        if root.tag != 'Docs':
            righe_scartate.append({
                'riga': 0,
                'motivo': f'Root element non valido: {root.tag}, atteso "Docs"',
                'dati': ''
            })
            return righe_ddt, righe_scartate
        
        doc_num = 0
        # Itera attraverso tutti i documenti
        for doc in root.findall('Doc'):
            doc_num += 1
            
            try:
                # Estrai informazioni del documento
                doc_type = doc.find('DocType')
                doc_number = doc.find('DocNumber')
                doc_date = doc.find('DocDate')
                
                # Estrai informazioni anagrafica fornitore
                anag = doc.find('Anag')
                fornitore = None
                if anag is not None:
                    name_elem = anag.find('Name')
                    if name_elem is not None and name_elem.text:
                        fornitore = name_elem.text.strip()
                
                # Converti la data (formato YYYY-MM-DD)
                data_ddt = None
                if doc_date is not None and doc_date.text:
                    try:
                        data_ddt = datetime.datetime.strptime(doc_date.text.strip(), '%Y-%m-%d').date()
                    except ValueError:
                        data_ddt = datetime.date.today()
                else:
                    data_ddt = datetime.date.today()
                
                numero_ddt = doc_number.text.strip() if doc_number is not None and doc_number.text else f"XML_{doc_num}"
                
                # Estrai le righe del documento
                doc_rows = doc.find('DocRows')
                if doc_rows is None:
                    righe_scartate.append({
                        'riga': f'Doc {doc_num}',
                        'motivo': 'Nessuna riga trovata nel documento',
                        'dati': f'DDT: {numero_ddt}, Fornitore: {fornitore or "N/A"}'
                    })
                    continue
                
                row_num = 0
                for doc_row in doc_rows.findall('DocRow'):
                    row_num += 1
                    
                    try:
                        # Estrai il codice prodotto
                        product = doc_row.find('Product')
                        if product is None:
                            righe_scartate.append({
                                'riga': f'Doc {doc_num}, Riga {row_num}',
                                'motivo': 'Elemento Product mancante',
                                'dati': f'DDT: {numero_ddt}'
                            })
                            continue
                        
                        code_elem = product.find('Code')
                        if code_elem is None or not code_elem.text:
                            righe_scartate.append({
                                'riga': f'Doc {doc_num}, Riga {row_num}',
                                'motivo': 'Codice prodotto mancante',
                                'dati': f'DDT: {numero_ddt}'
                            })
                            continue
                        
                        codice = code_elem.text.strip()
                        
                        # Estrai descrizione
                        description_elem = doc_row.find('Description')
                        descrizione = description_elem.text.strip() if description_elem is not None and description_elem.text else None
                        
                        # Estrai quantità
                        quantity_elem = doc_row.find('Quantity')
                        if quantity_elem is None or not quantity_elem.text:
                            righe_scartate.append({
                                'riga': f'Doc {doc_num}, Riga {row_num}',
                                'motivo': 'Quantità mancante',
                                'dati': f'Codice: {codice}, DDT: {numero_ddt}'
                            })
                            continue
                        
                        try:
                            quantita = float(quantity_elem.text.strip())
                        except ValueError:
                            righe_scartate.append({
                                'riga': f'Doc {doc_num}, Riga {row_num}',
                                'motivo': f'Quantità non valida: {quantity_elem.text}',
                                'dati': f'Codice: {codice}, DDT: {numero_ddt}'
                            })
                            continue
                        
                        # Salta se quantità è 0 o negativa
                        if quantita <= 0:
                            righe_scartate.append({
                                'riga': f'Doc {doc_num}, Riga {row_num}',
                                'motivo': f'Quantità uguale a zero o negativa: {quantita}',
                                'dati': f'Codice: {codice}, DDT: {numero_ddt}'
                            })
                            continue
                        
                        # Estrai prezzo (opzionale)
                        price_elem = doc_row.find('Price')
                        prezzo = None
                        if price_elem is not None and price_elem.text:
                            try:
                                prezzo = float(price_elem.text.strip())
                            except ValueError:
                                prezzo = None
                        
                        # Estrai unità di misura (opzionale)
                        um = 'EA'  # Default
                        
                        # Aggiungi alla lista
                        righe_ddt.append({
                            'numero_ddt': numero_ddt,
                            'data_ddt': data_ddt,
                            'fornitore': fornitore,
                            'codice': codice,
                            'descrizione': descrizione,
                            'quantita': quantita,
                            'unita_misura': um,
                            'prezzo_unitario': prezzo,
                        })
                        
                    except Exception as e:
                        righe_scartate.append({
                            'riga': f'Doc {doc_num}, Riga {row_num}',
                            'motivo': f'Errore durante il parsing: {str(e)}',
                            'dati': ''
                        })
                        loggerMetodo.error(f"Errore parsing riga {row_num} del documento {doc_num}: {str(e)}")
                        
            except Exception as e:
                righe_scartate.append({
                    'riga': f'Doc {doc_num}',
                    'motivo': f'Errore durante il parsing del documento: {str(e)}',
                    'dati': ''
                })
                loggerMetodo.error(f"Errore parsing documento {doc_num}: {str(e)}")
    
    except ET.ParseError as e:
        righe_scartate.append({
            'riga': 0,
            'motivo': f'Errore di parsing XML: {str(e)}',
            'dati': ''
        })
        loggerMetodo.error(f"Errore parsing XML: {str(e)}")
    except Exception as e:
        righe_scartate.append({
            'riga': 0,
            'motivo': f'Errore generico: {str(e)}',
            'dati': ''
        })
        loggerMetodo.error(f"Errore generico durante il parsing: {str(e)}")
    
    return righe_ddt, righe_scartate


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwImportaDDTDaXML(request):
    """
    View per importare DDT da file XML esportato dal gestionale aziendale
    """
    if request.method == 'POST':
        try:
            # Verifica che ci sia un file
            if 'file_ddt_xml' not in request.FILES:
                messages.error(request, 'Nessun file selezionato')
                return redirect('importa_ddt_xml')
            
            file_ddt = request.FILES['file_ddt_xml']
            
            # Verifica estensione file (case-insensitive)
            file_name_lower = file_ddt.name.lower()
            if not file_name_lower.endswith('.xml'):
                messages.error(request, f'Il file deve essere in formato XML. File ricevuto: {file_ddt.name}')
                return redirect('importa_ddt_xml')
            
            # Leggi il contenuto del file
            try:
                file_content = file_ddt.read().decode('utf-8')
            except UnicodeDecodeError:
                # Prova con encoding windows-1252 se UTF-8 fallisce
                file_ddt.seek(0)
                file_content = file_ddt.read().decode('windows-1252')
            
            # Parsa il file XML
            righe_ddt, righe_scartate = parse_ddt_xml_file(file_content)
            
            # Mostra le righe scartate
            if righe_scartate:
                for scartata in righe_scartate[:10]:  # Limita a 10 messaggi per non saturare
                    messages.warning(request, 
                        f"Riga {scartata['riga']} scartata: {scartata['motivo']} - {scartata['dati']}")
                
                if len(righe_scartate) > 10:
                    messages.warning(request, 
                        f"... e altre {len(righe_scartate) - 10} righe scartate")
            
            if not righe_ddt:
                messages.error(request, 'Nessuna riga valida trovata nel file XML')
                return redirect('importa_ddt_xml')
            
            # Raggruppa le righe per DDT (stesso numero DDT e fornitore)
            ddt_groups = {}
            for riga in righe_ddt:
                key = (riga['numero_ddt'], riga['fornitore'], riga['data_ddt'])
                if key not in ddt_groups:
                    ddt_groups[key] = []
                ddt_groups[key].append(riga)
            
            # Crea i DDT e i materiali
            ddt_creati = 0
            ddt_aggiornati = 0
            materiali_creati = 0
            materiali_esistenti = 0
            
            for (numero_ddt, fornitore, data_ddt), materiali in ddt_groups.items():
                # Crea o recupera il DDT
                ddt, created = DDTIngresso.objects.get_or_create(
                    numero_ddt=numero_ddt,
                    fornitore=fornitore,
                    data_ddt=data_ddt,
                    defaults={
                        'elaborato': True,
                        'utente': request.user,
                    }
                )
                
                if created:
                    ddt_creati += 1
                else:
                    ddt_aggiornati += 1
                
                # Crea i materiali
                for materiale_data in materiali:
                    # Verifica se il materiale esiste già
                    materiale_esistente = MaterialeIngresso.objects.filter(
                        ddt=ddt,
                        codice=materiale_data['codice'],
                        data_ingresso=data_ddt
                    ).first()
                    
                    if not materiale_esistente:
                        materiale = MaterialeIngresso(
                            ddt=ddt,
                            codice=materiale_data['codice'],
                            descrizione=materiale_data['descrizione'],
                            quantita=materiale_data['quantita'],
                            unita_misura=materiale_data['unita_misura'],
                            prezzo_unitario=materiale_data['prezzo_unitario'],
                            data_ingresso=data_ddt,
                            verificato=True,  # Materiali da gestionale sono già verificati
                        )
                        materiale.save()
                        materiali_creati += 1
                        
                        # Crea/Aggiorna anche il CodiceComponente se non esiste
                        componente, comp_created = CodiceComponente.objects.get_or_create(
                            codice=materiale_data['codice'],
                            defaults={
                                'descrizione': materiale_data['descrizione'],
                                'um': materiale_data['unita_misura'],
                                'fornitore': fornitore,
                                'prezzo_medio': materiale_data['prezzo_unitario'],
                            }
                        )
                        
                        # Se il componente esiste già, aggiorna la descrizione se mancante
                        if not comp_created and not componente.descrizione and materiale_data['descrizione']:
                            componente.descrizione = materiale_data['descrizione']
                            componente.save()
                    else:
                        materiali_esistenti += 1
            
            # Messaggio di successo
            msg_parts = []
            if ddt_creati > 0:
                msg_parts.append(f'{ddt_creati} DDT creati')
            if ddt_aggiornati > 0:
                msg_parts.append(f'{ddt_aggiornati} DDT aggiornati')
            if materiali_creati > 0:
                msg_parts.append(f'{materiali_creati} materiali importati')
            if materiali_esistenti > 0:
                msg_parts.append(f'{materiali_esistenti} materiali già esistenti')
            
            messages.success(request, f'Importazione completata: {", ".join(msg_parts)}')
            return redirect('inserimento_manuale_ddt')
            
        except Exception as e:
            loggerMetodo.error(f"Errore durante l'importazione DDT da XML: {str(e)}")
            import traceback
            loggerMetodo.error(traceback.format_exc())
            messages.error(request, f'Errore durante l\'importazione: {str(e)}')
            return redirect('importa_ddt_xml')
    
    # GET - mostra il form di upload
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Importa DDT da XML (Gestionale)',
    }
    
    return render(request, template_name='Inventario/tplImportaDDTXML.html', context=context)


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwDistinteBase(request):
    """
    View per gestire le distinte base dei prodotti finiti
    Permette di visualizzare, inserire, modificare e cancellare distinte base e i loro componenti
    """
    
    # Gestione POST - Creazione/Modifica distinta base
    if request.POST:
        distinta_id = request.POST.get('distinta_id', None)
        codice_padre = request.POST.get('codice_padre', '').strip()
        variante = request.POST.get('variante', '').strip()
        descrizione = request.POST.get('descrizione', '').strip()
        note = request.POST.get('note', '').strip()
        
        if not codice_padre:
            context = {
                'site': 'METODO',
                'app': 'Production',
                'pageTitle': 'Distinte Base',
                'error': 'Il codice prodotto finito è obbligatorio',
            }
            return render(request, template_name='Inventario/uixListaDistinteBase.html', context=context)
        
        # Modifica distinta esistente
        if distinta_id:
            try:
                distinta = DistintaBase.objects.get(id=distinta_id)
                distinta.codice_padre = codice_padre
                distinta.variante = variante if variante else None
                distinta.descrizione = descrizione
                distinta.note = note
                distinta.utente_modifica = request.user
                distinta.save()
            except DistintaBase.DoesNotExist:
                pass
        # Crea nuova distinta
        else:
            distinta = DistintaBase(
                codice_padre=codice_padre,
                variante=variante if variante else None,
                descrizione=descrizione,
                note=note,
                utente_creazione=request.user,
                utente_modifica=request.user
            )
            distinta.save()
        
        # Ricarica la lista
        distinte = DistintaBase.objects.filter(attiva=True).order_by('-data_creazione')
        codici_componente = CodiceComponente.objects.filter(attivo=True).order_by('codice', 'variante')
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle': 'Distinte Base',
            'distinte': distinte,
            'codici_componente': codici_componente,
        }
        return render(request, template_name='Inventario/uixListaDistinteBase.html', context=context)
    
    # Gestione GET - Visualizzazione lista e azioni
    
    # Azione: aggiungi componente
    add_component = request.GET.get('add_component', False)
    if add_component:
        distinta_id = request.GET.get('distinta_id')
        codice_componente = request.GET.get('codice_componente', '').strip()
        variante = request.GET.get('variante', '').strip()
        quantita = request.GET.get('quantita', '0')
        um = request.GET.get('um', 'EA')
        note_comp = request.GET.get('note_comp', '').strip()
        
        if distinta_id and codice_componente:
            try:
                distinta = DistintaBase.objects.get(id=distinta_id)
                
                # Cerca o crea il CodiceComponente
                codice_comp, created = CodiceComponente.objects.get_or_create(
                    codice=codice_componente,
                    variante=variante if variante else None,
                    defaults={
                        'descrizione': f'Aggiunto da distinta base {distinta.codice_padre} il {datetime.datetime.now().strftime("%d/%m/%Y")}',
                        'um': um,
                        'attivo': True,
                    }
                )
                
                # Trova la posizione massima
                max_pos = ComponenteDistinta.objects.filter(distinta=distinta).aggregate(Max('posizione'))['posizione__max']
                next_pos = (max_pos or 0) + 1
                
                # Crea componente collegato a CodiceComponente
                componente = ComponenteDistinta(
                    distinta=distinta,
                    componente=codice_comp,
                    codice_componente=codice_componente,  # Manteniamo anche il legacy
                    variante=variante if variante else None,
                    quantita=float(quantita),
                    um=um,
                    posizione=next_pos,
                    note=note_comp
                )
                componente.save()
                distinta.utente_modifica = request.user
                distinta.save()  # Aggiorna data modifica
            except (DistintaBase.DoesNotExist, ValueError):
                pass
        
        response = HttpResponse(headers={"HX-Refresh": "true"})
        response.write("Componente aggiunto")
        return response
    
    # Azione: cancella componente
    delete_component = request.GET.get('delete_component', False)
    if delete_component:
        component_id = request.GET.get('component_id')
        if component_id:
            try:
                componente = ComponenteDistinta.objects.get(id=component_id)
                distinta = componente.distinta
                componente.delete()
                distinta.utente_modifica = request.user
                distinta.save()  # Aggiorna data modifica
            except ComponenteDistinta.DoesNotExist:
                pass
        
        response = HttpResponse(headers={"HX-Refresh": "true"})
        response.write("Componente eliminato")
        return response
    
    # Azione: modifica componente
    edit_component = request.GET.get('edit_component', False)
    if edit_component:
        component_id = request.GET.get('component_id')
        codice_componente = request.GET.get('codice_componente', '').strip()
        variante = request.GET.get('variante', '').strip()
        quantita = request.GET.get('quantita', '0')
        um = request.GET.get('um', 'EA')
        note_comp = request.GET.get('note_comp', '').strip()
        
        if component_id and codice_componente:
            try:
                componente = ComponenteDistinta.objects.get(id=component_id)
                
                # Cerca o crea il CodiceComponente
                codice_comp, created = CodiceComponente.objects.get_or_create(
                    codice=codice_componente,
                    variante=variante if variante else None,
                    defaults={
                        'descrizione': f'Aggiornato da distinta base il {datetime.datetime.now().strftime("%d/%m/%Y")}',
                        'um': um,
                        'attivo': True,
                    }
                )
                
                # Aggiorna il componente
                componente.componente = codice_comp
                componente.codice_componente = codice_componente  # Manteniamo anche il legacy
                componente.variante = variante if variante else None
                componente.quantita = float(quantita)
                componente.um = um
                componente.note = note_comp
                componente.save()
                componente.distinta.utente_modifica = request.user
                componente.distinta.save()  # Aggiorna data modifica
            except (ComponenteDistinta.DoesNotExist, ValueError):
                pass
        
        response = HttpResponse(headers={"HX-Refresh": "true"})
        response.write("Componente modificato")
        return response
    
    # Azione: cancella distinta
    delete = request.GET.get('delete', False)
    if delete:
        distinta_id = request.GET.get('id')
        if distinta_id:
            try:
                distinta = DistintaBase.objects.get(id=distinta_id)
                distinta.attiva = False  # Soft delete
                distinta.save()
            except DistintaBase.DoesNotExist:
                pass
        
        response = HttpResponse(headers={"HX-Refresh": "true"})
        response.write("Distinta eliminata")
        return response
    
    # Azione: mostra lista (per htmx)
    uix_list = request.GET.get('uixList', False)
    if uix_list:
        distinte = DistintaBase.objects.filter(attiva=True).prefetch_related('componenti').order_by('-data_creazione')
        codici_componente = CodiceComponente.objects.filter(attivo=True).order_by('codice', 'variante')
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle': 'Distinte Base',
            'distinte': distinte,
            'codici_componente': codici_componente,
        }
        return render(request, template_name='Inventario/uixListaDistinteBase.html', context=context)
    
    # Export Excel
    if request.GET.get("export"):
        # Crea workbook Excel
        output = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        output['Content-Disposition'] = f'attachment; filename=distinte_base_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet('Distinte Base')
        
        # Formati
        header_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3', 'border': 1})
        cell_format = workbook.add_format({'border': 1})
        
        # Intestazioni
        headers = ['Codice Padre', 'Variante', 'Descrizione', 'Codice Componente', 'Variante Componente', 'Quantità', 'UM', 'Note Componente']
        for col, header in enumerate(headers):
            worksheet.write(0, col, header, header_format)
        
        # Dati
        row = 1
        distinte = DistintaBase.objects.filter(attiva=True).prefetch_related('componenti').order_by('codice_padre')
        for distinta in distinte:
            componenti = distinta.componenti.all()
            if componenti:
                for componente in componenti:
                    worksheet.write(row, 0, distinta.codice_padre, cell_format)
                    worksheet.write(row, 1, distinta.variante or '', cell_format)
                    worksheet.write(row, 2, distinta.descrizione or '', cell_format)
                    worksheet.write(row, 3, componente.codice_componente, cell_format)
                    worksheet.write(row, 4, componente.variante or '', cell_format)
                    worksheet.write(row, 5, componente.quantita, cell_format)
                    worksheet.write(row, 6, componente.um, cell_format)
                    worksheet.write(row, 7, componente.note or '', cell_format)
                    row += 1
            else:
                # Distinta senza componenti
                worksheet.write(row, 0, distinta.codice_padre, cell_format)
                worksheet.write(row, 1, distinta.variante or '', cell_format)
                worksheet.write(row, 2, distinta.descrizione or '', cell_format)
                worksheet.write(row, 3, '', cell_format)
                worksheet.write(row, 4, '', cell_format)
                worksheet.write(row, 5, '', cell_format)
                worksheet.write(row, 6, '', cell_format)
                worksheet.write(row, 7, '', cell_format)
                row += 1
        
        workbook.close()
        return output
    
    # Vista principale
    codici_componente = CodiceComponente.objects.filter(attivo=True).order_by('codice', 'variante')
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Gestione Distinte Base',
        'codici_componente': codici_componente,
    }
    
    return render(request, template_name='Inventario/tplDistinteBase.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwAnagraficaComponenti(request):
    """Vista per gestire l'anagrafica dei codici componente"""
    
    if request.method == 'POST':
        # Creazione nuovo codice componente
        codice = request.POST.get('codice', '').strip()
        variante = request.POST.get('variante', '').strip()
        descrizione = request.POST.get('descrizione', '').strip()
        um = request.POST.get('um', 'EA')
        prezzo_medio = request.POST.get('prezzo_medio', None)
        fornitore = request.POST.get('fornitore', '').strip()
        note = request.POST.get('note', '').strip()
        
        if codice:
            try:
                componente, created = CodiceComponente.objects.get_or_create(
                    codice=codice,
                    variante=variante if variante else None,
                    defaults={
                        'descrizione': descrizione,
                        'um': um,
                        'prezzo_medio': float(prezzo_medio) if prezzo_medio else None,
                        'fornitore': fornitore,
                        'note': note,
                        'attivo': True,
                    }
                )
                if not created:
                    # Aggiorna se già esiste
                    componente.descrizione = descrizione
                    componente.um = um
                    componente.prezzo_medio = float(prezzo_medio) if prezzo_medio else None
                    componente.fornitore = fornitore
                    componente.note = note
                    componente.save()
            except Exception as e:
                print(f"Errore creazione componente: {e}")
    
    # Recupera tutti i componenti
    search = request.GET.get('search', '')
    if search:
        componenti = CodiceComponente.objects.filter(
            models.Q(codice__icontains=search) | 
            models.Q(variante__icontains=search) | 
            models.Q(descrizione__icontains=search) |
            models.Q(fornitore__icontains=search)
        ).order_by('codice', 'variante')
    else:
        componenti = CodiceComponente.objects.all().order_by('codice', 'variante')
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Anagrafica Componenti',
        'componenti': componenti,
        'search': search,
        'list_um': LIST_UM,
    }
    
    if request.GET.get('uixList', False):
        return render(request, template_name='Inventario/uixListaComponenti.html', context=context)
    else:
        return render(request, template_name='Inventario/tplAnagraficaComponenti.html', context=context)

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwAnagraficaFiniti(request):
    """Vista per visualizzare l'anagrafica dei codici finiti"""

    if request.method == 'POST':
        articolo_id = request.POST.get('articolo_id', '')
        nuova_descrizione = request.POST.get('description', '').strip()
        area_id = request.POST.get('location_id', '').strip()
        azione = request.POST.get('azione', '').strip()

        if articolo_id:
            try:
                articolo = Anagrafica.objects.get(id=articolo_id)
                if azione == 'toggle_nuovo':
                    articolo.nuovo_articolo = not articolo.nuovo_articolo
                    articolo.save(update_fields=['nuovo_articolo'])
                    stato = 'Nuovo' if articolo.nuovo_articolo else 'Non nuovo'
                    messages.success(request, f"Articolo {articolo.articolo} impostato come {stato}")
                else:
                    articolo.description = nuova_descrizione if nuova_descrizione else None

                    if area_id:
                        try:
                            articolo.location = Location.objects.get(id=area_id)
                        except Location.DoesNotExist:
                            articolo.location = None
                    else:
                        articolo.location = None

                    articolo.save(update_fields=['description', 'location'])
                    messages.success(request, f"Articolo {articolo.articolo} aggiornato")
            except Anagrafica.DoesNotExist:
                messages.error(request, 'Articolo non trovato')
    
    # Recupera tutti gli articoli finiti
    search = request.GET.get('search', request.POST.get('search', ''))
    filtro_articolo = request.GET.get('f_articolo', request.POST.get('f_articolo', '')).strip()
    filtro_descrizione = request.GET.get('f_descrizione', request.POST.get('f_descrizione', '')).strip()
    filtro_area = request.GET.get('f_area', request.POST.get('f_area', '')).strip()
    filtro_um = request.GET.get('f_um', request.POST.get('f_um', '')).strip()
    filtro_nuovo = request.GET.get('nuovo', request.POST.get('nuovo', 'all'))

    articoli = Anagrafica.objects.all()

    if search:
        articoli = articoli.filter(
            models.Q(articolo__icontains=search) |
            models.Q(description__icontains=search)
        )

    if filtro_articolo:
        articoli = articoli.filter(articolo__icontains=filtro_articolo)

    if filtro_descrizione:
        articoli = articoli.filter(description__icontains=filtro_descrizione)

    if filtro_area:
        articoli = articoli.filter(location_id=filtro_area)

    if filtro_um:
        articoli = articoli.filter(um=filtro_um)

    if filtro_nuovo == '1':
        articoli = articoli.filter(nuovo_articolo=True)
    elif filtro_nuovo == '0':
        articoli = articoli.filter(nuovo_articolo=False)

    articoli = articoli.select_related('location').order_by('articolo')
    aree = Location.objects.select_related('path').all().order_by('area', 'path__code')
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Anagrafica Codici Finiti',
        'articoli': articoli,
        'search': search,
        'filtro_articolo': filtro_articolo,
        'filtro_descrizione': filtro_descrizione,
        'filtro_area': filtro_area,
        'filtro_um': filtro_um,
        'filtro_nuovo': filtro_nuovo,
        'aree': aree,
        'list_um': LIST_UM,
    }
    
    if request.GET.get('uixList', False):
        return render(request, template_name='Inventario/uixListaAnagraficaFiniti.html', context=context)
    else:
        return render(request, template_name='Inventario/tplAnagraficaFiniti.html', context=context)
