from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery, Max
from django.contrib import messages
from django.http import JsonResponse
import os
import datetime
import logging
import re

# Import condizionali per OCR - evita crash su server senza GUI
OCR_AVAILABLE = True
try:
    # Configura ambiente headless prima dell'import
    import os
    if 'DISPLAY' not in os.environ or os.environ.get('SSH_CONNECTION'):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    
    from PIL import Image
    import pytesseract
    import cv2  # Usa opencv-python-headless per server
    import numpy as np
    print("[INFO] Librerie OCR caricate con successo (modalità headless supportata)")
except ImportError as e:
    OCR_AVAILABLE = False
    print(f"[WARNING] Librerie OCR non disponibili: {e}")
    print("[INFO] Le funzionalità OCR saranno disabilitate su questo sistema")
    print("[HINT] Per server headless: pip install opencv-python-headless")
    
    # Mock objects per evitare errori
    class MockCV2:
        @staticmethod
        def imread(*args, **kwargs):
            return None
        @staticmethod 
        def cvtColor(*args, **kwargs):
            return None
        # Aggiungi altri metodi se necessario
    
    class MockPIL:
        class Image:
            @staticmethod
            def open(*args, **kwargs):
                return None
            @staticmethod
            def fromarray(*args, **kwargs):
                return None
    
    cv2 = MockCV2()
    Image = MockPIL.Image
    pytesseract = None
    np = None

# Configura il percorso di Tesseract solo se disponibile
if OCR_AVAILABLE and pytesseract and os.name == 'nt':  # Windows
    tesseract_path = r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"
    if os.path.exists(tesseract_path):
        pytesseract.pytesseract.tesseract_cmd = tesseract_path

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
        variante = request.POST.get('variante', False)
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
        all = request.GET.get('all', False)
        type = request.GET.get('type', False)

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


def elabora_immagine_ddt(image_path):
    """
    Elabora l'immagine del DDT utilizzando OCR per estrarre i dati
    Versione ottimizzata per performance
    """
    # Controlla se OCR è disponibile
    if not OCR_AVAILABLE:
        print("[ERROR] OCR non disponibile su questo sistema")
        return {'text': None, 'binary_path': None}
    
    import time
    start_time = time.time()
    
    # Configura il percorso di Tesseract se non è nel PATH
    try:
        # Prova prima se Tesseract è già configurato
        pytesseract.get_tesseract_version()
    except:
        # Se non funziona, imposta il percorso manualmente
        tesseract_paths = [
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Users\{}\AppData\Local\Tesseract-OCR\tesseract.exe".format(os.getenv('USERNAME'))
        ]
        
        for path in tesseract_paths:
            if os.path.exists(path):
                pytesseract.pytesseract.tesseract_cmd = path
                print(f"[INFO] Tesseract configurato: {path}")
                break
        else:
            print(f"[ERROR] Tesseract non trovato nei percorsi standard!")
            return None
    
    try:
        print(f"[TIMING] Inizio elaborazione immagine: {image_path}")
        
        # Verifica che il file esista
        if not os.path.exists(image_path):
            print(f"File non trovato: {image_path}")
            return None
            
        # Verifica che il file non sia vuoto
        if os.path.getsize(image_path) == 0:
            print(f"File vuoto: {image_path}")
            return None
        
        load_start = time.time()
        
        # Verifica dimensione file e comprimi se troppo grande
        file_size_mb = os.path.getsize(image_path) / (1024 * 1024)
        print(f"[INFO] Dimensione file: {file_size_mb:.1f}MB")
        
        if file_size_mb > 5:  # Se > 5MB, comprimi prima di elaborare
            print(f"[INFO] File grande ({file_size_mb:.1f}MB), comprimendo...")
            from PIL import Image as PILImage
            with PILImage.open(image_path) as img:
                # Ridimensiona se troppo grande
                if max(img.size) > 2000:
                    img.thumbnail((2000, 2000), PILImage.Resampling.LANCZOS)
                # Salva compresso temporaneamente
                compressed_path = image_path.replace('.jpg', '_compressed.jpg').replace('.jpeg', '_compressed.jpg').replace('.png', '_compressed.jpg')
                img.save(compressed_path, 'JPEG', quality=85, optimize=True)
                image_path = compressed_path
                print(f"[INFO] Compresso a: {os.path.getsize(image_path) / (1024 * 1024):.1f}MB")
        
        # Carica l'immagine con OpenCV
        image = cv2.imread(image_path)
        print(f"[TIMING] Caricamento immagine: {time.time() - load_start:.2f}s")
        
        # Verifica che l'immagine sia stata caricata correttamente
        if image is None:
            print(f"Impossibile caricare l'immagine: {image_path}")
            # Prova con PIL come fallback
            try:
                pil_image = Image.open(image_path)
                if pil_image.mode != 'RGB':
                    pil_image = pil_image.convert('RGB')
                # Converte PIL in array numpy per OpenCV
                image = np.array(pil_image)
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
            except Exception as pil_error:
                print(f"Errore anche con PIL: {pil_error}")
                return None
        
        # Verifica che l'immagine non sia vuota
        if image.size == 0:
            print("Immagine vuota dopo il caricamento")
            return None
        
        # Preprocessa l'immagine per OCR ottimale
        preprocess_start = time.time()
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Ridimensiona SOLO se necessario (ottimizzazione)
        height, width = gray.shape
        print(f"[INFO] Dimensioni originali: {width}x{height}")
        
        # Ridimensiona con limiti più ragionevoli per velocità
        if width < 800:
            scale = 800 / width
            new_width = int(width * scale)
            new_height = int(height * scale)
            gray = cv2.resize(gray, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
            print(f"[INFO] Ridimensionato a: {new_width}x{new_height}")
        elif width > 2000:
            scale = 2000 / width
            new_width = int(width * scale)
            new_height = int(height * scale)
            gray = cv2.resize(gray, (new_width, new_height), interpolation=cv2.INTER_AREA)
            print(f"[INFO] Ridimensionato a: {new_width}x{new_height}")
        
        # PREPROCESSING SEMPLICE ma efficace
        print(f"[INFO] Luminosità media originale: {np.mean(gray):.1f}")
        
        # Miglioramento contrasto aggressivo per preparare la binarizzazione
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
        gray = clahe.apply(gray)
        
        # PRE-PROCESSING per ridurre rumore prima della binarizzazione
        # Applica un leggero blur per ridurre noise mantenendo i caratteri
        gray_smooth = cv2.bilateralFilter(gray, 5, 50, 50)
        print(f"[INFO] Applicato pre-smoothing per ridurre rumore")
        
        # BINARIZZAZIONE LEGGERA - Solo per debug e confronto (non per OCR)
        print(f"[INFO] Creando immagine binaria per debug...")
        
        # Usa un metodo semplice per la binaria di debug
        _, binary = cv2.threshold(gray_smooth, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        print(f"[DEBUG] Binaria per debug creata con Otsu semplice")
        
        print(f"[TIMING] Preprocessing: {time.time() - preprocess_start:.2f}s")
        
        # Prepara l'immagine originale migliorata per OCR ottimizzato
        print(f"[INFO] Preparata immagine originale migliorata per OCR (dimensioni: {gray_smooth.shape})")
        
        # OCR OTTIMIZZATO - Prova prima la configurazione più veloce
        ocr_start = time.time()
        text = None
        
        try:
            # STRATEGIA ORIGINALE MIGLIORATA - Usa l'immagine originale con leggero miglioramento
            print("[INFO] === OCR SU IMMAGINE ORIGINALE MIGLIORATA ===")
            
            # Configurazioni ottimizzate per immagini reali
            configs = [
                (r'--oem 3 --psm 6', 'Blocco uniforme - ORIGINALE'),
                (r'--oem 3 --psm 4', 'Colonna singola - ORIGINALE'), 
                (r'--oem 3 --psm 3', 'Pagina completa - ORIGINALE'),
                (r'--oem 1 --psm 6', 'Legacy blocco - ORIGINALE'),
                (r'--oem 1 --psm 3', 'Legacy pagina - ORIGINALE'),
                (r'--oem 3 --psm 1', 'Auto orientamento - ORIGINALE'),
            ]
            
            # Prepara l'immagine originale migliorata (senza binarizzazione estrema)
            pil_image_enhanced = Image.fromarray(gray_smooth)  # Usa l'immagine con solo smoothing
            print(f"[ENHANCED] Elaborando immagine originale migliorata (dimensioni: {gray_smooth.shape})")
            
            best_text = ""
            best_config = ""
            best_char_count = 0
            
            for config, desc in configs:
                try:
                    temp_text = pytesseract.image_to_string(pil_image_enhanced, config=config)
                    char_count = len(temp_text.strip())
                    
                    print(f"  {desc}: {char_count} chars")
                    if char_count > 20:
                        print(f"    Sample: '{temp_text[:100].strip()}...'")
                    
                    # Tieni il risultato con più caratteri estratti
                    if char_count > best_char_count:
                        best_text = temp_text
                        best_config = desc
                        best_char_count = char_count
                        print(f"    *** NUOVO MIGLIORE ***")
                        
                except Exception as e:
                    print(f"  [ERROR] {desc} fallito: {e}")
            
            text = best_text
            if text and len(text.strip()) > 0:
                print(f"\n[SUCCESS] Migliore risultato ORIGINALE: {best_config} ({best_char_count} caratteri)")
            else:
                print(f"\n[WARNING] Nessuna configurazione ha estratto testo")
                
        except Exception as ocr_error:
            print(f"[ERROR] Errore OCR generale: {ocr_error}")
            # Ultimo tentativo con configurazione minima sull'immagine originale
            try:
                pil_image_enhanced = Image.fromarray(gray_smooth)
                text = pytesseract.image_to_string(pil_image_enhanced)
                print(f"[DEBUG] OCR base su originale - Testo: ({len(text.strip())} char): '{text[:200]}...'")
            except Exception as tesseract_error:
                print(f"[FATAL] Tesseract completamente non disponibile: {tesseract_error}")
                return None
        
        print(f"[TIMING] OCR totale: {time.time() - ocr_start:.2f}s")
        
        # Mostra testo completo per debug
        if text and len(text.strip()) > 0:
            print(f"\n[TESTO COMPLETO ESTRATTO] ({len(text.strip())} caratteri):")
            print("=" * 50)
            print(text)
            print("=" * 50)
        else:
            print(f"[WARNING] Nessun testo estratto dall'OCR!")
        
        # Salva SEMPRE immagini per debug E per il modello
        debug_path = image_path.replace('.jpg', '_processed.jpg').replace('.jpeg', '_processed.jpg').replace('.png', '_processed.png')
        cv2.imwrite(debug_path, binary)
        print(f"[DEBUG] Immagine processata salvata in: {debug_path}")
        
        # Crea il path per l'immagine binaria nel modello
        from pathlib import Path
        
        original_name = Path(image_path).name
        binary_filename = f"binaria_{original_name}"
        binary_path = image_path.replace(original_name, f"binarie/{binary_filename}")
        
        # Crea la directory se non esiste
        os.makedirs(os.path.dirname(binary_path), exist_ok=True)
        
        # Salva l'immagine binaria ottimizzata per il modello
        cv2.imwrite(binary_path, binary)
        print(f"[MODEL] Immagine binaria salvata per il modello: {binary_path}")
        
        gray_path = image_path.replace('.jpg', '_gray.jpg').replace('.jpeg', '_gray.jpg').replace('.png', '_gray.png')
        cv2.imwrite(gray_path, gray)
        print(f"[DEBUG] Immagine grigia salvata in: {gray_path}")
        
        # Restituisci anche il path dell'immagine binaria
        return {'text': text, 'binary_path': binary_path} if text else {'text': None, 'binary_path': binary_path}
        
        print(f"[TIMING] Elaborazione totale: {time.time() - start_time:.2f}s")
        
        # POST-PROCESSING IA per correggere errori OCR
        if text:
            # Analizza qualità OCR
            analizza_confidence_ocr(text, image_path)
            
            # Applica correzioni intelligenti
            corrected_text = correggi_testo_ocr(text)
            if corrected_text != text:
                print(f"[IA] Testo corretto automaticamente")
                return {'text': corrected_text, 'binary_path': binary_path}
        
        return {'text': text, 'binary_path': binary_path}
        
    except Exception as e:
        print(f"Errore nell'elaborazione dell'immagine: {str(e)}")
        print(f"Percorso immagine: {image_path}")
        return None


def correggi_codice_con_8B(codice):
    """Corregge codice articolo - VERSIONE SEMPLIFICATA per 18140070BR"""
    print(f"  [CORR] Input codice: '{codice}'")
    
    # CORREZIONI AGGRESSIVE per tutti i caratteri confusi OCR
    correzioni = {
        # Numeri confusi con lettere
        'O': '0', 'o': '0',     # O -> 0
        'l': '1', 'I': '1',     # l,I -> 1  
        'S': '5',               # S -> 5
        'G': '6',               # G -> 6
        'D': '0',               # D -> 0 (AGGIUNTO!)
        'B': '8',               # B -> 8 (ma solo nella parte numerica)
    }
    
    # Applica correzioni carattere per carattere
    codice_corretto = ""
    
    for i, char in enumerate(codice):
        if i < 8:  # Primi 8 caratteri = sempre numeri
            if char in correzioni:
                char_corretto = correzioni[char]
                if char != char_corretto:
                    print(f"    Pos {i}: '{char}' -> '{char_corretto}'")
                codice_corretto += char_corretto
            else:
                codice_corretto += char
        else:  # Resto = lettere (BR)
            # Per le lettere finali, non correggere B->8
            if char in ['O', 'o', 'l', 'I', 'S', 'G', 'D']:
                char_corretto = correzioni[char]
                if char != char_corretto:
                    print(f"    Pos {i} (lett): '{char}' -> '{char_corretto}' (ma probabilmente è lettera)")
                # Per le lettere, inverti alcune correzioni
                if char in ['O', 'o'] and i >= 8:
                    codice_corretto += 'R'  # O/o finale potrebbe essere R
                elif char == '8' and i >= 8:
                    codice_corretto += 'B'  # 8 finale è B
                else:
                    codice_corretto += char
            else:
                codice_corretto += char
    
    print(f"  [CORR] Output codice: '{codice_corretto}'")
    return codice_corretto


def correggi_variante(variante):
    """Correggi variante (_-X)"""
    # Sostituisci caratteri confusi nelle varianti
    corretta = variante.replace('O', '0').replace('o', '0').replace('l', '1').replace('I', '1')
    return corretta


def correggi_quantita(qta):
    """Correggi quantità (solo numeri) - VERSIONE AGGRESSIVA"""
    # Le quantità sono sempre numeriche - correzioni aggressive per OCR
    corretta = qta.replace('O', '0').replace('o', '0').replace('l', '1').replace('I', '1').replace('S', '5').replace('B', '8')
    
    # Rimuovi caratteri non numerici comuni da OCR rovinato
    import re
    corretta = re.sub(r'[^\d.,]', '', corretta)  # Mantieni solo numeri, punti e virgole
    
    # Se risulta vuoto, prova a estrarre numeri dalla stringa originale
    if not corretta:
        numeri = re.findall(r'\d+', qta)
        corretta = numeri[0] if numeri else '1'  # Default 1 se non trova nulla
    
    return corretta


def correggi_um(um):
    """Correggi unità di misura (NR o M)"""
    um_upper = um.upper()
    
    # Correzioni comuni OCR per UM
    correzioni_um = {
        'NF': 'NR',  # F confuso con R
        'NK': 'NR',  # K confuso con R  
        'NB': 'NR',  # B confuso con R
        'NH': 'NR',  # H confuso con R
        'N8': 'NR',  # 8 confuso con R
        'HR': 'NR',  # H confuso con N
        'MR': 'M',   # R extra
    }
    
    for errato, corretto in correzioni_um.items():
        if errato in um_upper:
            return corretto
    
    # Se contiene N e qualche altra lettera, probabilmente è NR
    if 'N' in um_upper and len(um_upper) >= 2:
        return 'NR'
    
    # Se è solo M, lascia M
    if um_upper == 'M':
        return 'M'
    
    # Default: NR
    return 'NR'


def correggi_riga_generale(linea):
    """Correzioni generali per righe non-materiali"""
    import re
    corretta = linea
    
    # Correzioni per DDT numero
    corretta = re.sub(r'D\.?d\.?T\.?\s*Numero\s*([0-9OolISB]+(?:\s+[A-Z])?)', 
                     lambda m: f"D.d.T. Numero {m.group(1).replace('O', '0').replace('o', '0').replace('l', '1').replace('I', '1').replace('S', '5').replace('B', '8')}", 
                     corretta, flags=re.IGNORECASE)
    
    # Correzioni per date
    corretta = re.sub(r'del\s*([0-9OolI\/]+)', 
                     lambda m: f"del {m.group(1).replace('O', '0').replace('o', '0').replace('l', '1').replace('I', '1')}", 
                     corretta, flags=re.IGNORECASE)
    
    return corretta


def correggi_testo_ocr(text):
    """
    Applica correzioni intelligenti al testo OCR con strategia per righe materiali
    """
    if not text:
        return text
    
    corrected = text
    
    print(f"[IA] Applicando correzioni specifiche per righe materiali...")
    
    import re
    
    # STRATEGIA 1: CORREZIONE PER RIGHE MATERIALI
    # Ogni riga materiale: CODICE VARIANTE DESCRIZIONE UM QUANTITÀ
    
    def correggi_riga_materiale(line):
        """
        Corregge una riga di materiale sapendo la struttura:
        CODICE(8+ numeri+lettere) VARIANTE(_-X) DESCRIZIONE UM(NR/M) QUANTITÀ(numeri)
        """
        line_orig = line
        line = line.strip()
        
        if len(line) < 10:  # Riga troppo corta
            return line_orig
        
        # Dividi la riga in tokens
        tokens = line.split()
        if len(tokens) < 4:  # Almeno codice, variante, um, quantità
            return line_orig
        
        # IDENTIFICA e CORREGGI ogni parte
        codice_corretto = ""
        variante_corretta = ""
        descrizione_corretta = ""
        um_corretta = ""
        quantita_corretta = ""
        
        # 1. PRIMO TOKEN = CODICE (8+ caratteri alfanumerici)
        primo_token = tokens[0]
        if len(primo_token) >= 6:  # Possibile codice
            codice_corretto = correggi_codice_con_8B(primo_token)
        
        # 2. SECONDO TOKEN = VARIANTE (inizia con _ o -)
        if len(tokens) > 1:
            secondo_token = tokens[1]
            if secondo_token.startswith('_') or secondo_token.startswith('-'):
                variante_corretta = correggi_variante(secondo_token)
        
        # 3. ULTIMI DUE TOKEN = UM e QUANTITÀ
        if len(tokens) >= 2:
            # L'UM dovrebbe essere NR o M
            # La quantità dovrebbe essere numerica
            
            # Cerca UM (NR o M) partendo dal fondo
            um_index = -1
            for i in range(len(tokens) - 2, 0, -1):  # Dal penultimo verso l'inizio
                token_pulito = tokens[i].upper().replace('F', 'R').replace('K', 'R').replace('B', 'R')
                if token_pulito in ['NR', 'M', 'N', 'R']:
                    um_corretta = 'NR' if 'N' in token_pulito or 'R' in token_pulito else 'M'
                    um_index = i
                    break
            
            # L'ultimo token dovrebbe essere la quantità
            ultimo_token = tokens[-1]
            quantita_corretta = correggi_quantita(ultimo_token)
            
            # Tutto quello che sta tra variante e UM = descrizione
            if um_index > 2:
                descrizione_tokens = tokens[2:um_index]
                descrizione_corretta = ' '.join(descrizione_tokens)
        
        # RICOSTRUISCI la riga corretta
        if codice_corretto and variante_corretta and um_corretta and quantita_corretta:
            riga_corretta = f"{codice_corretto}   {variante_corretta}   {descrizione_corretta}   {um_corretta}    {quantita_corretta}"
            
            if riga_corretta.strip() != line_orig.strip():
                print(f"[IA] Riga materiale corretta:")
                print(f"     Prima:  {line_orig.strip()}")
                print(f"     Dopo:   {riga_corretta}")
            
            return riga_corretta
        
        return line_orig
    

    
    # Applica correzioni riga per riga
    linee = corrected.split('\n')
    linee_corrette = []
    
    for linea in linee:
        # Identifica righe che potrebbero contenere materiali
        # (hanno almeno 4 token e il primo sembra un codice)
        tokens = linea.strip().split()
        if (len(tokens) >= 4 and 
            len(tokens[0]) >= 6 and 
            any(c.isdigit() for c in tokens[0])):  # Primo token ha numeri
            
            linea_corretta = correggi_riga_materiale(linea)
            linee_corrette.append(linea_corretta)
        else:
            # Per le altre righe, correzioni generali
            linea_corretta = correggi_riga_generale(linea)
            linee_corrette.append(linea_corretta)
    
    corrected = '\n'.join(linee_corrette)
    
    # 2. CORREZIONI PER NUMERI DDT
    def correggi_numero_ddt(match):
        numero = match.group(1)
        
        # Correzioni per numeri DDT
        correzioni_ddt = {
            'O': '0',
            'o': '0', 
            'l': '1',
            'I': '1',
            'S': '5',
        }
        
        numero_corretto = numero
        for errato, corretto in correzioni_ddt.items():
            numero_corretto = numero_corretto.replace(errato, corretto)
            
        if numero_corretto != numero:
            print(f"[IA] Numero DDT corretto: '{numero}' -> '{numero_corretto}'")
            
        return f"D.d.T. Numero {numero_corretto}"
    
    # Correggi numeri DDT
    pattern_ddt = r'D\.?d\.?T\.?\s*Numero\s*([0-9OolIS]+(?:\s+[A-Z])?)'
    corrected = re.sub(pattern_ddt, correggi_numero_ddt, corrected, flags=re.IGNORECASE)
    
    # 3. CORREZIONI PER DATE
    def correggi_data(match):
        data = match.group(1)
        
        # Correzioni per date
        data_corretta = data.replace('O', '0').replace('o', '0').replace('l', '1').replace('I', '1')
        
        if data_corretta != data:
            print(f"[IA] Data corretta: '{data}' -> '{data_corretta}'")
            
        return f"del {data_corretta}"
    
    # Correggi date
    pattern_date = r'del\s*([0-9OolI\/]+)'
    corrected = re.sub(pattern_date, correggi_data, corrected, flags=re.IGNORECASE)
    
    # 4. CORREZIONI PER QUANTITÀ
    def correggi_quantita_match(match):
        qta = match.group(0)
        
        # Le quantità sono sempre numeri puri
        qta_corretta = qta.replace('O', '0').replace('o', '0').replace('l', '1').replace('I', '1').replace('S', '5')
        
        if qta_corretta != qta and qta_corretta.isdigit():
            print(f"[IA] Quantità corretta: '{qta}' -> '{qta_corretta}'")
            return qta_corretta
        
        return qta
    
    # Correggi quantità (numeri alla fine delle righe preceduti da spazi)
    pattern_quantita = r'\s+([0-9OolIS]+)\s*$'
    corrected = re.sub(pattern_quantita, lambda m: f" {correggi_quantita_match(m)}", corrected, flags=re.MULTILINE)
    
    # 5. CORREZIONI CONTESTUALI INTELLIGENTI
    
    # Correggi "NR" confuso con altre lettere
    corrected = re.sub(r'\b(NF|NK|NB|N8|NH)\b', 'NR', corrected)
    
    # Correggi "DMG" confuso
    corrected = re.sub(r'\b(DM6|DMC|0MG|OMG)\b', 'DMG', corrected)
    
    # Correggi separatori in codici
    corrected = re.sub(r'(\d{8,})\s*([A-Z]{2,})', r'\1\2', corrected)  # Rimuovi spazi tra numero e lettere
    
    # 6. VALIDAZIONE FINALE
    linee_originali = len(text.split('\n'))
    linee_corrette = len(corrected.split('\n'))
    
    if linee_corrette != linee_originali:
        print(f"[IA] ATTENZIONE: Numero di righe cambiato durante correzione!")
        return text  # Ritorna originale se struttura alterata
    
    correzioni_applicate = sum([
        text.count(char) - corrected.count(char) 
        for char in ['O', 'o', 'l', 'I', 'S'] 
        if corrected.count(char) < text.count(char)
    ])
    
    if correzioni_applicate > 0:
        print(f"[IA] Applicate {correzioni_applicate} correzioni automatiche")
    
    return corrected


def valida_codice_articolo(codice):
    """
    Valida e corregge intelligentemente un codice articolo
    VERSIONE PERMISSIVA per OCR con errori
    """
    import re
    
    if not codice:
        return codice
        
    codice_pulito = codice.strip()
    
    # Rimuovi caratteri non validi all'inizio/fine
    codice_pulito = re.sub(r'^[^0-9A-Za-zOolISGBD]+|[^0-9A-Za-zOolISGBD]+$', '', codice_pulito)
    
    # Se il codice è troppo corto, potrebbe essere un frammento
    if len(codice_pulito) < 6:
        print(f"[IA] Codice troppo corto ignorato: '{codice}'")
        return ""
    
    # Pattern PERMISSIVO per codice con errori OCR: 
    # Formato: 8 cifre numeriche + 0-6 caratteri alfanumerici
    # Prima parte: esattamente 8 cifre (con possibili confusioni OCR)
    # Seconda parte: 0-6 caratteri alfanumerici finali
    pattern_permissivo = r'^([0-9OolISGBD]{8})([A-Za-z0-9]{0,6})$'
    match = re.match(pattern_permissivo, codice_pulito)
    
    if match:
        parte_numerica = match.group(1)
        parte_lettere = match.group(2).upper()
        
        print(f"[IA] Pattern permissivo riconosciuto: '{parte_numerica}' + '{parte_lettere}'")
        
        # CORREZIONI AGGRESSIVE per parte numerica
        numeri_corretti = parte_numerica
        correzioni_num = {'O': '0', 'o': '0', 'l': '1', 'I': '1', 'S': '5', 'G': '6', 'D': '0'}
        
        # Correzioni per i primi 8 caratteri (parte numerica)
        for i in range(min(8, len(numeri_corretti))):
            char = numeri_corretti[i]
            if char in correzioni_num:
                numeri_corretti = numeri_corretti[:i] + correzioni_num[char] + numeri_corretti[i+1:]
            elif char == 'B' and i < 8:  # B -> 8 solo nella parte numerica (primi 8)
                numeri_corretti = numeri_corretti[:i] + '8' + numeri_corretti[i+1:]
        
        # Correzioni per parte lettere (inverso delle correzioni numeriche)
        lettere_corrette = parte_lettere.replace('0', 'O').replace('1', 'I').replace('5', 'S').replace('6', 'G')
        
        # CORREZIONI SPECIFICHE PER ERRORI OCR COMUNI
        # BLK -> BR (errore OCR molto comune!)
        lettere_corrette = lettere_corrette.replace('BLK', 'BR')
        lettere_corrette = lettere_corrette.replace('BL', 'BR')  # Anche BL -> BR
        lettere_corrette = lettere_corrette.replace('LK', 'R')   # LK -> R
        
        # Per 'B' mantienilo come B se è alla fine, non convertire 8->B se è già B
        if '8' in lettere_corrette and len(lettere_corrette) <= 2:
            lettere_corrette = lettere_corrette.replace('8', 'B')
        
        codice_finale = numeri_corretti + lettere_corrette
        
        if codice_finale != codice_pulito:
            print(f"[IA] Codice validato e corretto: '{codice}' -> '{codice_finale}'")
        
        return codice_finale
    else:
        # Pattern fallback ANCORA PIÙ PERMISSIVO
        print(f"[IA] Pattern standard fallito, provo estrazione...")
        
        # Estrai sequenze che sembrano codici con formato corretto (8+ caratteri)
        sequenze = re.findall(r'[0-9A-Za-zOolISGBD]{8,14}', codice_pulito)
        
        if sequenze:
            codice_candidato = sequenze[0]  # Prende il primo
            
            # CORREZIONI OCR SPECIFICHE prima delle altre correzioni
            corrected = codice_candidato.replace('BLK', 'BR').replace('BL', 'BR')
            
            # Applica correzioni carattere per carattere
            correzioni_numeriche = {'O': '0', 'o': '0', 'l': '1', 'I': '1', 'S': '5', 'G': '6', 'D': '0'}
            
            # Correggi esattamente i primi 8 caratteri (parte numerica)
            for i in range(min(8, len(corrected))):
                char = corrected[i]
                if char in correzioni_numeriche:
                    corrected = corrected[:i] + correzioni_numeriche[char] + corrected[i+1:]
                elif char == 'B':  # B -> 8 solo nella parte numerica
                    corrected = corrected[:i] + '8' + corrected[i+1:]
            
            print(f"[IA] Codice estratto e corretto: '{codice}' -> '{corrected}'")
            return corrected
        
        print(f"[IA] Codice non valido scartato: '{codice}'")
        return ""


def analizza_confidence_ocr(text, image_path):
    """
    Analizza la confidence dell'OCR e suggerisce miglioramenti
    """
    if not text or len(text.strip()) < 10:
        print(f"[IA] Testo estratto insufficiente. Suggerimenti:")
        print(f"     - Verifica illuminazione della foto")
        print(f"     - Assicurati che il testo sia nitido") 
        print(f"     - Prova a fotografare da distanza diversa")
        return False
    
    # Analizza caratteristiche del testo per determinare qualità
    caratteri_problematici = text.count('?') + text.count('~') + text.count('|')
    parole_corte = len([p for p in text.split() if len(p) <= 2])
    parole_totali = len(text.split())
    
    if caratteri_problematici > parole_totali * 0.1:  # >10% caratteri strani
        print(f"[IA] OCR di bassa qualità rilevato ({caratteri_problematici} caratteri problematici)")
        return False
    
    if parole_totali > 0 and parole_corte / parole_totali > 0.5:  # >50% parole troppo corte
        print(f"[IA] Possibile frammentazione testo (troppe parole corte)")
        return False
    
    print(f"[IA] Qualità OCR accettabile ({parole_totali} parole, {caratteri_problematici} errori)")
    return True


def estrai_dati_ddt(testo_ocr):
    """
    Estrae i dati strutturati dal testo OCR del DDT
    """
    import re  # Import necessario per i pattern regex
    
    dati = {
        'numero_ddt': None,
        'data_ddt': None,
        'fornitore': None,
        'materiali': []
    }
    
    try:
        print("=== TESTO OCR GREZZO ===")
        print(testo_ocr[:500])  # Prime 500 caratteri
        print("=" * 30)
        
        # Pattern specifico per "D.d.T. Numero 2659 B" (con eventuale lettera)
        pattern_ddt = r'D\.?d\.?T\.?\s*Numero\s*(\d+(?:\s+[A-Z])?)'
        match = re.search(pattern_ddt, testo_ocr, re.IGNORECASE)
        if match:
            dati['numero_ddt'] = match.group(1).strip()
            print(f"DDT trovato: {dati['numero_ddt']}")
        else:
            # Fallback per altre varianti
            patterns_fallback = [
                r'(?:DDT|ddt)[\s\:\.\-]*(?:N\.?|NUM\.?|NUMERO)[\s\:\.\-]*(\d{4,}(?:\s+[A-Z])?)',
                r'Numero\s*(\d{4,}(?:\s+[A-Z])?)',
            ]
            for pattern in patterns_fallback:
                match = re.search(pattern, testo_ocr, re.IGNORECASE)
                if match:
                    dati['numero_ddt'] = match.group(1).strip()
                    print(f"DDT trovato (fallback): {dati['numero_ddt']}")
                    break
        
        # Pattern per data in formato "del 6/11/25" 
        pattern_data_del = r'del\s*(\d{1,2}\/\d{1,2}\/\d{2,4})'
        match = re.search(pattern_data_del, testo_ocr, re.IGNORECASE)
        if match:
            data_str = match.group(1)
            try:
                # Converte formato g/mm/yy in data completa
                giorno, mese, anno = data_str.split('/')
                if len(anno) == 2:
                    anno_completo = f"20{anno}" if int(anno) < 50 else f"19{anno}"  # Assume 2000+ se < 50
                else:
                    anno_completo = anno
                data_completa = f"{giorno.zfill(2)}/{mese.zfill(2)}/{anno_completo}"
                dati['data_ddt'] = datetime.datetime.strptime(data_completa, '%d/%m/%Y').date()
                print(f"Data trovata: {dati['data_ddt']}")
            except Exception as e:
                print(f"Errore parsing data: {e}")
        
        # Pattern specifico per data in formato g/mm/yy dopo il numero DDT (fallback)
        elif dati['numero_ddt']:
            # Cerca la data dopo il numero DDT trovato
            numero_pulito = dati['numero_ddt'].replace(' ', r'\s*')
            pattern_data_dopo_ddt = rf"{numero_pulito}\s*(\d{{1,2}}\/\d{{1,2}}\/\d{{2,4}})"
            match = re.search(pattern_data_dopo_ddt, testo_ocr)
            if match:
                data_str = match.group(1)
                try:
                    # Converte formato g/mm/yy in data completa
                    giorno, mese, anno = data_str.split('/')
                    if len(anno) == 2:
                        anno_completo = f"20{anno}" if int(anno) < 50 else f"19{anno}"  # Assume 2000+ se < 50
                    else:
                        anno_completo = anno
                    data_completa = f"{giorno.zfill(2)}/{mese.zfill(2)}/{anno_completo}"
                    dati['data_ddt'] = datetime.datetime.strptime(data_completa, '%d/%m/%Y').date()
                    print(f"Data trovata (dopo DDT): {dati['data_ddt']}")
                except Exception as e:
                    print(f"Errore parsing data: {e}")
        
        # Fallback per date in altri formati
        if not dati['data_ddt']:
            patterns_data_fallback = [
                r'(\d{1,2}\/\d{2}\/\d{2})',  # g/mm/yy
                r'(\d{1,2}\/\d{1,2}\/\d{4})',  # g/mm/yyyy
            ]
            for pattern in patterns_data_fallback:
                matches = re.findall(pattern, testo_ocr)
                for data_str in matches:
                    try:
                        if len(data_str.split('/')[-1]) == 2:  # Anno a 2 cifre
                            giorno, mese, anno = data_str.split('/')
                            anno_completo = f"20{anno}" if int(anno) < 50 else f"19{anno}"
                            data_completa = f"{giorno.zfill(2)}/{mese}/{anno_completo}"
                            data_obj = datetime.datetime.strptime(data_completa, '%d/%m/%Y').date()
                        else:  # Anno a 4 cifre
                            data_obj = datetime.datetime.strptime(data_str, '%d/%m/%Y').date()
                        
                        if 2020 <= data_obj.year <= 2030:
                            dati['data_ddt'] = data_obj
                            print(f"Data trovata (fallback): {data_obj}")
                            break
                    except:
                        continue
                if dati['data_ddt']:
                    break
        
        # FORNITORE FISSO - Sempre DMG spa per questi DDT
        dati['fornitore'] = "DMG spa"
        print(f"Fornitore impostato: {dati['fornitore']}")
        
        # ESTRAZIONE MATERIALI - Pattern per formato DMG reale
        linee = testo_ocr.split('\n')
        
        for linea in linee:
            linea = linea.strip()
            if len(linea) < 5:  # Ignora righe troppo corte
                continue
            
            print(f"Analizzando riga: {linea}")
            
            # Pattern per formato DMG con varianti multiple:
            # Codice: almeno 8 numeri + lettere/simboli (es: 18140070BR)
            # Variante: 3 caratteri che possono essere:
            #   - CHP (3 lettere)
            #   - _-2 (underscore, trattino, numero)  
            #   - __1 (doppio underscore, numero)
            #   - -R (trattino, lettera)
            # Descrizione: testo descrittivo
            # UM: NR o M
            # Quantità: numero
            
            # PATTERN SUPER PERMISSIVI - cattura tutto, IA correggerà dopo
            patterns_dmg = [
                # Pattern 1: SUPER PERMISSIVO - qualsiasi sequenza che sembra codice+quantità
                r'([A-Za-z0-9OolI8B]{6,15})\s+([^\s]*)\s+(.*?)\s+([A-Za-z]{1,3})\s+([0-9OolI8B.,]+)',
                
                # Pattern 2: ANCORA PIÙ PERMISSIVO - anche senza UM definita
                r'([A-Za-z0-9OolI8B]{6,15})\s+([^\s]{0,5})\s+(.*?)\s+([0-9OolI8B.,]+)',
                
                # Pattern 3: CATTURA TUTTO - qualsiasi cosa con numeri lunghi 
                r'([A-Za-z0-9OolI8B]{6,})\s+(.*?)\s+([0-9OolI8B.,]+)',
                
                # Pattern 4: SOLO CODICE E QUANTITÀ FINALE
                r'([A-Za-z0-9OolI8B]{6,})\s.*?([0-9OolI8B.,]+)\s*$',
            ]
            
            match = None
            pattern_usato = 0
            
            for i, pattern in enumerate(patterns_dmg):
                match = re.match(pattern, linea, re.IGNORECASE)
                if match:
                    pattern_usato = i + 1
                    break
            
            if match:
                # GESTIONE DINAMICA GRUPPI (pattern diversi hanno diversi numeri di gruppi)
                groups = match.groups()
                
                codice = groups[0].strip() if len(groups) > 0 else ""
                
                # Il resto dipende da quanti gruppi abbiamo
                if len(groups) == 5:  # Pattern 1 completo
                    variante = groups[1].strip()
                    descrizione_raw = groups[2].strip() 
                    um = groups[3].strip()
                    quantita_str = groups[4].strip()
                elif len(groups) == 4:  # Pattern 2 senza UM
                    variante = groups[1].strip() 
                    descrizione_raw = groups[2].strip()
                    um = "NR"  # Default
                    quantita_str = groups[3].strip()
                elif len(groups) == 3:  # Pattern 3 minimo
                    variante = ""
                    descrizione_raw = groups[1].strip()
                    um = "NR" # Default
                    quantita_str = groups[2].strip()
                else:  # Pattern 4 super minimo
                    variante = ""
                    descrizione_raw = ""
                    um = "NR"
                    quantita_str = groups[1].strip() if len(groups) > 1 else ""
                
                # CORREZIONE IA SUPER AGGRESSIVA
                print(f"  [RAW] Codice: '{codice}', Variante: '{variante}', UM: '{um}', Qta: '{quantita_str}'")
                
                codice_corretto = correggi_codice_con_8B(codice)
                variante_corretta = correggi_variante(variante) if variante else ""
                um_corretta = correggi_um(um)
                quantita_corretta = correggi_quantita(quantita_str)
                
                print(f"  [CORR] Codice: '{codice_corretto}', Variante: '{variante_corretta}', UM: '{um_corretta}', Qta: '{quantita_corretta}'")
                
                # VALIDAZIONE FINALE CON IA
                codice_validato = valida_codice_articolo(codice)  # Usa il codice ORIGINALE per validazione
                if codice_validato:  # Se la validazione ha successo
                    # NON aggiungere la variante alla descrizione - tienile separate!
                    descrizione = descrizione_raw.strip()
                    
                    print(f"  ✓ CATTURATO (Pattern {pattern_usato}) - Codice validato: {codice_validato}")
                    
                    try:
                        # Pulizia quantità più aggressiva
                        qta_clean = quantita_corretta.replace(',', '.').replace(' ', '')
                        # Estrai solo i numeri e punti/virgole
                        import re
                        qta_nums = re.findall(r'[\d.,]+', qta_clean)
                        if qta_nums:
                            qta = float(qta_nums[0])
                            
                            if qta > 0 and qta < 100000:  # Quantità ragionevole
                                materiale = {
                                    'codice': codice_validato,  # Usa il codice validato dalla IA
                                    'variante': variante_corretta,  # Campo separato per la variante
                                    'quantita': qta,
                                    'descrizione': descrizione,
                                    'um': um_corretta,
                                    'riga_originale': linea
                                }
                                dati['materiali'].append(materiale)
                                print(f"✓ MATERIALE ESTRATTO: {codice_validato} | Variante: {variante_corretta} | Desc: {descrizione} | {qta} {um_corretta}")
                            else:
                                print(f"  ⚠ Quantità non valida: {qta}")
                        else:
                            print(f"  ⚠ Nessun numero trovato in quantità: {quantita_corretta}")
                            
                    except ValueError as e:
                        print(f"  ⚠ Errore conversione quantità: {quantita_corretta} -> {e}")
                else:
                    print(f"  ❌ Codice non validato: {codice}")
            else:
                # Pattern fallback più permissivi per variazioni del formato DMG
                patterns_fallback = [
                    # Pattern 1: Con variante generica
                    r'^([0-9OolI8B]{6,}[A-Za-z0-9]*)\s+([^\s]{1,5})\s+(.+?)\s+(NR|M|NF|NK)\s+([0-9OolI8B]+)',
                    
                    # Pattern 2: Senza UM esplicita (variante + descrizione + quantità)
                    r'^([0-9OolI8B]{6,}[A-Za-z0-9]*)\s+([^\s]{1,5})\s+(.+?)\s+([0-9OolI8B]+)\s*$',
                    
                    # Pattern 3: Solo codice, descrizione, UM, quantità (senza variante)
                    r'^([0-9OolI8B]{6,}[A-Za-z0-9]*)\s+(.+?)\s+(NR|M|NF|NK)\s+([0-9OolI8B]+)',
                ]
                
                for i, pattern_fb in enumerate(patterns_fallback):
                    match_fb = re.match(pattern_fb, linea)
                    if match_fb:
                        groups = match_fb.groups()
                        
                        # CORREZIONE IA su tutti i gruppi
                        codice_raw = groups[0].strip()
                        codice_corretto = correggi_codice_con_8B(codice_raw)
                        
                        if len(groups) == 5:  # Pattern completo: codice, variante, descrizione, um, quantità
                            variante_raw = groups[1].strip()
                            descrizione_raw = groups[2].strip()
                            um_raw = groups[3].strip()
                            quantita_raw = groups[4].strip()
                            
                            variante_corretta = correggi_variante(variante_raw)
                            um_corretta = correggi_um(um_raw)
                            quantita_corretta = correggi_quantita(quantita_raw)
                            descrizione_completa = f"{variante_corretta} {descrizione_raw}".strip()
                            
                        elif len(groups) == 4 and any(g.upper() in ['NR', 'M', 'NF', 'NK'] for g in groups[1:3]):  # Pattern senza variante: codice, descrizione, um, quantità
                            # Trova quale gruppo è l'UM
                            for j in range(1, 3):
                                if groups[j].upper() in ['NR', 'M', 'NF', 'NK']:
                                    descrizione_raw = ' '.join(groups[1:j])
                                    um_raw = groups[j]
                                    quantita_raw = groups[j+1]
                                    break
                            else:
                                continue
                            
                            variante_corretta = ""
                            um_corretta = correggi_um(um_raw)
                            quantita_corretta = correggi_quantita(quantita_raw)
                            descrizione_completa = descrizione_raw.strip()
                            
                        elif len(groups) == 4:  # Pattern: codice, variante, descrizione, quantità (UM implicita)
                            variante_raw = groups[1].strip()
                            descrizione_raw = groups[2].strip()
                            quantita_raw = groups[3].strip()
                            
                            variante_corretta = correggi_variante(variante_raw)
                            um_corretta = "NR"  # Default
                            quantita_corretta = correggi_quantita(quantita_raw)
                            descrizione_completa = f"{variante_corretta} {descrizione_raw}".strip()
                        else:
                            continue
                        
                        print(f"  ⚡ Fallback {i+1} - Codice: {codice_corretto}, Variante: {variante_corretta}, UM: {um_corretta}, Qta: {quantita_corretta}")
                        
                        try:
                            qta = float(quantita_corretta.replace(',', '.'))
                            
                            # VALIDAZIONE FINALE
                            codice_validato = valida_codice_articolo(codice_corretto)
                            
                            if qta > 0 and len(codice_validato) >= 6:
                                materiale = {
                                    'codice': codice_validato,
                                    'quantita': qta,
                                    'descrizione': descrizione_completa,
                                    'um': um_corretta,
                                    'riga_originale': linea
                                }
                                dati['materiali'].append(materiale)
                                print(f"✓ MATERIALE (fallback {i+1}): {codice_validato} - {descrizione_completa} - {qta} {um_corretta}")
                                break
                        except ValueError:
                            continue
    
    except Exception as e:
        print(f"Errore nell'estrazione dati: {str(e)}")
    
    return dati


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwCaricaDDT(request):
    """
    View per caricare e elaborare foto di DDT
    """
    # Assicurati che la directory di upload esista
    from django.conf import settings
    upload_dir = os.path.join(settings.MEDIA_ROOT, 'ddt_ingresso')
    if not os.path.exists(upload_dir):
        os.makedirs(upload_dir)
    
    if request.method == 'POST':
        try:
            if 'foto_ddt' not in request.FILES:
                messages.error(request, 'Nessuna foto selezionata')
                return redirect('carica_ddt')
            
            foto = request.FILES['foto_ddt']
            
            # Validazione del file
            if foto.size == 0:
                messages.error(request, 'Il file caricato è vuoto')
                return redirect('carica_ddt')
            
            # Controlla l'estensione del file
            nome_file = foto.name.lower()
            estensioni_valide = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif']
            if not any(nome_file.endswith(ext) for ext in estensioni_valide):
                messages.error(request, 'Formato file non supportato. Usa JPG, PNG, BMP o TIFF')
                return redirect('carica_ddt')
            
            # Controlla la dimensione del file (max 10MB)
            if foto.size > 10 * 1024 * 1024:
                messages.error(request, 'File troppo grande. Massimo 10MB')
                return redirect('carica_ddt')
            
            # Crea il record DDT
            ddt = DDTIngresso(
                foto_originale=foto,
                utente=request.user
            )
            ddt.save()
            
            # Aspetta un momento per assicurarsi che il file sia completamente salvato
            import time
            time.sleep(0.1)
            
            # Elabora l'immagine
            image_path = ddt.foto_originale.path
            
            # Verifica che il file sia stato salvato correttamente
            if not os.path.exists(image_path):
                messages.error(request, 'Errore nel salvataggio del file')
                ddt.delete()
                return redirect('carica_ddt')
            
            print(f"Elaborando immagine: {image_path}")
            
            # Controlla se OCR è disponibile
            if not OCR_AVAILABLE:
                ddt.errore_elaborazione = "OCR non disponibile su questo sistema. Richiede OpenCV e Tesseract."
                ddt.save()
                messages.error(request, 'OCR non disponibile su questo sistema')
                return redirect('verifica_ddt', ddt_id=ddt.id)
            
            risultato_ocr = elabora_immagine_ddt(image_path)
            
            if risultato_ocr and risultato_ocr['text']:
                testo_ocr = risultato_ocr['text']
                binary_path = risultato_ocr['binary_path']
                
                # Salva il path dell'immagine binaria nel modello
                from django.core.files import File
                if os.path.exists(binary_path):
                    with open(binary_path, 'rb') as f:
                        binary_name = os.path.basename(binary_path)
                        ddt.foto_binaria.save(binary_name, File(f), save=False)
                    print(f"[MODEL] Immagine binaria allegata al DDT: {binary_name}")
                
                # Estrai i dati
                dati_estratti = estrai_dati_ddt(testo_ocr)
                
                # Aggiorna i dati del DDT
                if dati_estratti['numero_ddt']:
                    ddt.numero_ddt = dati_estratti['numero_ddt']
                if dati_estratti['data_ddt']:
                    ddt.data_ddt = dati_estratti['data_ddt']
                if dati_estratti['fornitore']:
                    ddt.fornitore = dati_estratti['fornitore']
                
                ddt.elaborato = True
                ddt.save()
                
                # Salva i materiali estratti
                for mat_data in dati_estratti['materiali']:
                    MaterialeIngresso.objects.create(
                        ddt=ddt,
                        codice=mat_data['codice'],
                        descrizione=mat_data.get('descrizione', ''),
                        quantita=mat_data['quantita'],
                        data_ingresso=dati_estratti['data_ddt'] or datetime.date.today()
                    )
                
                messages.success(request, f'DDT elaborato con successo! Trovati {len(dati_estratti["materiali"])} materiali.')
                return redirect('verifica_ddt', ddt_id=ddt.id)
            
            else:
                ddt.errore_elaborazione = "Errore nell'elaborazione OCR"
                ddt.save()
                messages.error(request, 'Errore nell\'elaborazione dell\'immagine')
                
        except Exception as e:
            messages.error(request, f'Errore durante l\'elaborazione: {str(e)}')
    
    # Lista degli ultimi DDT caricati
    ddt_recenti = DDTIngresso.objects.filter(utente=request.user).order_by('-data_elaborazione')[:10]
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Carica DDT Ingresso',
        'ddt_recenti': ddt_recenti,
    }
    
    return render(request, 'Inventario/tplCaricaDDT.html', context)


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwVerificaDDT(request, ddt_id):
    """
    View per verificare e correggere i dati estratti dal DDT
    """
    try:
        ddt = DDTIngresso.objects.get(id=ddt_id, utente=request.user)
    except DDTIngresso.DoesNotExist:
        messages.error(request, 'DDT non trovato')
        return redirect('carica_ddt')
    
    if request.method == 'POST':
        # Aggiorna i dati del DDT
        ddt.numero_ddt = request.POST.get('numero_ddt', '')
        ddt.data_ddt = request.POST.get('data_ddt') or None
        ddt.fornitore = request.POST.get('fornitore', '')
        ddt.save()
        
        # Aggiorna i materiali
        materiali = ddt.materiali.all()
        for materiale in materiali:
            materiale.codice = request.POST.get(f'codice_{materiale.id}', materiale.codice)
            materiale.variante = request.POST.get(f'variante_{materiale.id}', '')
            materiale.descrizione = request.POST.get(f'descrizione_{materiale.id}', '')
            materiale.quantita = float(request.POST.get(f'quantita_{materiale.id}', 0) or 0)
            materiale.unita_misura = request.POST.get(f'um_{materiale.id}', '')
            materiale.verificato = request.POST.get(f'verificato_{materiale.id}') == 'on'
            materiale.save()
        
        messages.success(request, 'Dati aggiornati con successo!')
        return redirect('ricerca_materiali')
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Verifica DDT',
        'ddt': ddt,
        'materiali': ddt.materiali.all(),
    }
    
    return render(request, 'Inventario/tplVerificaDDT.html', context)


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwRicercaMateriali(request):
    """
    View per cercare materiali in ingresso
    """
    materiali = MaterialeIngresso.objects.none()
    
    if request.GET:
        query = MaterialeIngresso.objects.all()
        
        # Filtro per codice
        codice = request.GET.get('codice', '').strip()
        if codice:
            query = query.filter(Q(codice__icontains=codice) | Q(variante__icontains=codice))
        
        # Filtro per data ingresso
        data_da = request.GET.get('data_da')
        data_a = request.GET.get('data_a')
        
        if data_da:
            query = query.filter(data_ingresso__gte=data_da)
        if data_a:
            query = query.filter(data_ingresso__lte=data_a)
        
        # Filtro per fornitore
        fornitore = request.GET.get('fornitore', '').strip()
        if fornitore:
            query = query.filter(ddt__fornitore__icontains=fornitore)
        
        # Filtro solo verificati
        solo_verificati = request.GET.get('solo_verificati')
        if solo_verificati:
            query = query.filter(verificato=True)
        
        materiali = query.select_related('ddt').order_by('-data_ingresso')
        
        # Esportazione Excel
        if request.GET.get('export'):
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = 'attachment; filename=MaterialiIngresso.xlsx'
            
            wb = xlsxwriter.Workbook(response, {'in_memory': True})
            ws = wb.add_worksheet('Materiali')
            
            # Headers
            headers = ['Codice', 'Variante', 'Descrizione', 'Quantità', 'UM', 'Data Ingresso', 
                      'DDT', 'Fornitore', 'Verificato']
            for col, header in enumerate(headers):
                ws.write(0, col, header)
            
            # Dati
            for row, materiale in enumerate(materiali, 1):
                format_date = wb.add_format({'num_format': 'dd/mm/yyyy'})
                ws.write(row, 0, materiale.codice)
                ws.write(row, 1, materiale.variante or '')
                ws.write(row, 2, materiale.descrizione or '')
                ws.write(row, 3, materiale.quantita)
                ws.write(row, 4, materiale.unita_misura or '')
                ws.write(row, 5, materiale.data_ingresso, format_date)
                ws.write(row, 6, materiale.ddt.numero_ddt or '')
                ws.write(row, 7, materiale.ddt.fornitore or '')
                ws.write(row, 8, 'Sì' if materiale.verificato else 'No')
            
            wb.close()
            return response
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Ricerca Materiali Ingresso',
        'materiali': materiali,
    }
    
    return render(request, 'Inventario/tplRicercaMateriali.html', context)


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwDebugOCR(request, ddt_id):
    """
    View per debug e miglioramento dell'OCR
    """
    try:
        ddt = DDTIngresso.objects.get(id=ddt_id)
        
        # Rielabora l'immagine se richiesto
        if request.method == 'POST' and 'rielabora' in request.POST:
            image_path = ddt.foto_originale.path
            risultato_ocr = elabora_immagine_ddt(image_path)
            
            if risultato_ocr and risultato_ocr['text']:
                testo_ocr = risultato_ocr['text']
                dati_estratti = estrai_dati_ddt(testo_ocr)
                # Aggiorna i dati
                if dati_estratti['numero_ddt']:
                    ddt.numero_ddt = dati_estratti['numero_ddt']
                if dati_estratti['data_ddt']:
                    ddt.data_ddt = dati_estratti['data_ddt']
                if dati_estratti['fornitore']:
                    ddt.fornitore = dati_estratti['fornitore']
                ddt.save()
                
                # Rimuovi materiali esistenti e ricrea
                ddt.materiali.all().delete()
                for mat_data in dati_estratti['materiali']:
                    MaterialeIngresso.objects.create(
                        ddt=ddt,
                        codice=mat_data['codice'],
                        descrizione=mat_data.get('descrizione', ''),
                        quantita=mat_data['quantita'],
                        data_ingresso=ddt.data_ddt or datetime.date.today()
                    )
                
                messages.success(request, 'DDT rielaborato con successo!')
            else:
                messages.error(request, 'Errore nella rielaborazione')
        
        # Testo OCR grezzo per debug
        if os.path.exists(ddt.foto_originale.path):
            risultato_debug = elabora_immagine_ddt(ddt.foto_originale.path)
            testo_debug = risultato_debug['text'] if risultato_debug and risultato_debug['text'] else "Nessun testo estratto"
        else:
            testo_debug = "File immagine non trovato"
        
        context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle': 'Debug OCR DDT',
            'ddt': ddt,
            'materiali': ddt.materiali.all(),
            'testo_ocr': testo_debug,
        }
        
        return render(request, 'Inventario/tplDebugOCR.html', context)
        
    except DDTIngresso.DoesNotExist:
        messages.error(request, 'DDT non trovato')
        return redirect('carica_ddt')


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
    
    # Recupera tutti gli articoli finiti
    search = request.GET.get('search', '')
    if search:
        articoli = Anagrafica.objects.filter(
            models.Q(articolo__icontains=search) | 
            models.Q(description__icontains=search)
        ).select_related('location', 'risorsa_1', 'risorsa_2', 'risorsa_3').order_by('articolo')
    else:
        articoli = Anagrafica.objects.all().select_related(
            'location', 'risorsa_1', 'risorsa_2', 'risorsa_3'
        ).order_by('articolo')
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Anagrafica Codici Finiti',
        'articoli': articoli,
        'search': search,
    }
    
    if request.GET.get('uixList', False):
        return render(request, template_name='Inventario/uixListaAnagraficaFiniti.html', context=context)
    else:
        return render(request, template_name='Inventario/tplAnagraficaFiniti.html', context=context)
