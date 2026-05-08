import io
import os
import logging
import openpyxl
from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q, Subquery, OuterRef, Sum, F, FloatField, Value, Case, When, CharField
from django.db.models.functions import Cast, Replace, Concat
from django.http import HttpResponse, JsonResponse
from datetime import datetime, timedelta
from Plan.models import Location
from .models import Ordine, Configuration, Linea, Anagrafica
from .mailing import sendEmail

loggerScheduler = logging.getLogger('schedule')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomerAnalisi(user):
    return user.groups.filter(name='CustomerAnalisi').exists()

@user_passes_test(lambda u: isGeko(u) or isCustomerAnalisi(u))
@login_required
def vwPianificazione(request):
    """
    Vista per la pianificazione della produzione.
    Mostra il tempo di produzione teorico per area per le prossime 3 settimane.
    
    Criteri di calcolo:
    - Esclude linee annullate, duplicate e giÃ  consegnate (emessa_bolla=True)
    - Esclude appendice '0'
    - Esclude ordini con stato: CON (Consegnato), ANN (Annullato), LAV (Lavorazione), SPE (Spedito)
    - Include arretrati delle 4 settimane precedenti con gli stessi criteri
    - Calcola le ore in base al prezzo totale della linea diviso per la resa oraria
    """
    
    # Calcola le date per le prossime 3 settimane
    oggi = datetime.now().date()
    inizio_settimana_1 = oggi - timedelta(days=oggi.weekday())  # LunedÃ¬ di questa settimana
    
    settimane = []
    for i in range(3):
        inizio = inizio_settimana_1 + timedelta(weeks=i)
        fine = inizio + timedelta(days=6)
        settimane.append({
            'numero': i + 1,
            'inizio': inizio,
            'fine': fine,
            'label': f"Sett. {i+1} ({inizio.strftime('%d/%m')} - {fine.strftime('%d/%m')})"
        })
    
    # Recupera tutte le aree/location
    aree = Location.objects.all().order_by('area')
    
    # Recupera le soglie dalla configurazione
    soglie = {}
    soglie_per_area = {}  # Mappa area_id -> soglia per il template
    config_soglie = Configuration.objects.filter(chiave__startswith='SOGLIA_')
    for config in config_soglie:
        # Estrae il nome dell'area dalla chiave (es: SOGLIA_QUADRI -> QUADRI)
        area_nome = config.chiave.replace('SOGLIA_', '')
        try:
            valore = float(config.valore.replace(',', '.'))
            soglie[area_nome] = valore
        except (ValueError, AttributeError):
            soglie[area_nome] = 0
    
    # Crea mappa area_id -> soglia per il template
    for area in aree:
        area_nome_normalizzato = area.area.upper().replace(' ', '_')
        soglie_per_area[area.id] = soglie.get(area_nome_normalizzato, 0)
    
    # Recupera PREZZO_RESA_ORARIA
    try:
        resa_oraria = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
        fResa = float(resa_oraria.valore.replace(",", "."))
    except (Configuration.DoesNotExist, ValueError, AttributeError):
        fResa = 1  # Valore di default per evitare divisione per zero
    
    # Calcola le ore lavorative rimanenti nella settimana corrente
    # Orario lavorativo: LunedÃ¬-VenerdÃ¬, 8:00-17:00 (9 ore al giorno, 45 ore a settimana)
    ora_corrente = datetime.now()
    giorno_corrente = ora_corrente.weekday()  # 0=LunedÃ¬, 6=Domenica
    ore_rimanenti_settimana_corrente = 0
    
    if giorno_corrente < 5:  # Da LunedÃ¬ (0) a VenerdÃ¬ (4)
        # Ore rimanenti oggi
        ora_del_giorno = ora_corrente.hour + ora_corrente.minute / 60
        if ora_del_giorno < 8:
            # Prima delle 8, giornata intera disponibile
            ore_oggi = 9
        elif ora_del_giorno < 17:
            # Durante l'orario lavorativo
            ore_oggi = 17 - ora_del_giorno
        else:
            # Dopo le 17, giornata finita
            ore_oggi = 0
        
        # Giorni lavorativi rimanenti nella settimana (escluso oggi)
        giorni_rimanenti = 4 - giorno_corrente
        ore_giorni_rimanenti = giorni_rimanenti * 9
        
        ore_rimanenti_settimana_corrente = ore_oggi + ore_giorni_rimanenti
    # Se Ã¨ sabato (5) o domenica (6), ore_rimanenti_settimana_corrente rimane 0
    
    # Crea mapping area -> lista articoli (una sola query)
    area_articoli_map = {}
    for area in aree:
        area_articoli_map[area.id] = list(Anagrafica.objects.filter(location=area).values_list("articolo", flat=True))
    
    # OTTIMIZZAZIONE: Crea dizionari per mapping veloce invece di subquery
    # Mappa articolo -> location_id e location_area
    articolo_location_map = {}
    anagrafiche = Anagrafica.objects.select_related('location').values('articolo', 'location__id', 'location__area')
    for anag in anagrafiche:
        if anag['articolo'] not in articolo_location_map:
            articolo_location_map[anag['articolo']] = {
                'location_id': anag['location__id'],
                'location_area': anag['location__area']
            }
    
    # Mappa (rif_ordine, serie, appendice, anno) -> stato
    ordine_key_stato_map = {}
    ordini = Ordine.objects.values('rif_ordine', 'serie', 'appendice', 'anno', 'stato')
    for ordine in ordini:
        key = (ordine['rif_ordine'], ordine['serie'], ordine['appendice'], ordine['anno'])
        ordine_key_stato_map[key] = ordine['stato']
    
    # Calcola tutte le date range per le 3 settimane
    data_inizio_totale = settimane[0]['inizio']
    data_fine_totale = settimane[-1]['fine']
    
    # QUERY PER ORDINI ARRETRATI: Recupera le linee con scadenza nelle 4 settimane precedenti
    # Conteggia solamente le linee non ancora consegnate, escludendo:
    # - Linee annullate, duplicate, giÃ  consegnate (emessa_bolla)
    # - Appendice '0'
    # - Ordini con stato CON, ANN, LAV, SPE
    data_limite_arretrati = data_inizio_totale - timedelta(weeks=8)
    linee_arretrati_qs = Linea.objects.filter(
        data_scadenza__gte=data_limite_arretrati,
        data_scadenza__lt=data_inizio_totale,
    ).exclude(
        annullata=True
    ).exclude(
        duplicata=True
    ).exclude(
        emessa_bolla=True  # Escludi le linee giÃ  consegnate
    ).exclude(
        appendice='0'  # Escludi appendice 0
    ).values(
        'articolo', 'rif_ordine', 'serie', 'appendice', 'anno', 'qta', 'prezzo_ea'
    )
    
    # Processa gli arretrati in memoria con i dizionari
    arretrati_per_area = {}
    for linea in linee_arretrati_qs:
        # Filtra per stato ordine
        ordine_key = (linea['rif_ordine'], linea['serie'], linea['appendice'], linea['anno'])
        stato = ordine_key_stato_map.get(ordine_key)
        if stato in ['CON', 'ANN', 'LAV', 'SPE']:
            continue
        
        # Ottieni location dall'anagrafica
        loc_info = articolo_location_map.get(linea['articolo'])
        if not loc_info:
            continue
        
        location_id = loc_info['location_id']
        
        # Calcola tempo
        try:
            prezzo_float = float(linea['prezzo_ea'].replace(',', '.'))
            prezzo_linea = linea['qta'] * prezzo_float
            tempo = prezzo_linea / fResa
        except (ValueError, AttributeError):
            continue
        
        ordine_key_str = f"{linea['rif_ordine']}|{linea['serie']}|{linea['appendice']}|{linea['anno']}"
        
        if location_id not in arretrati_per_area:
            arretrati_per_area[location_id] = {'tempo': 0, 'ordini': set()}
        
        arretrati_per_area[location_id]['tempo'] += tempo
        arretrati_per_area[location_id]['ordini'].add(ordine_key_str)
    
    # QUERY UNICA: Recupera tutte le linee delle prossime 3 settimane con calcolo tempo
    # Applica gli stessi filtri degli arretrati per garantire coerenza con i tabulati settimanali
    linee_aggregate_qs = Linea.objects.filter(
        data_scadenza__gte=data_inizio_totale,
        data_scadenza__lte=data_fine_totale,
    ).exclude(
        annullata=True
    ).exclude(
        duplicata=True
    ).exclude(
        emessa_bolla=True  # Escludi le linee giÃ  consegnate
    ).exclude(
        appendice='0'  # Escludi appendice 0
    ).values(
        'articolo', 'rif_ordine', 'serie', 'appendice', 'anno', 'qta', 'prezzo_ea', 'data_scadenza'
    )
    
    # Processa le linee aggregate in memoria con i dizionari
    dati_per_area = {}
    
    for linea in linee_aggregate_qs:
        # Filtra per stato ordine
        ordine_key = (linea['rif_ordine'], linea['serie'], linea['appendice'], linea['anno'])
        stato = ordine_key_stato_map.get(ordine_key)
        if stato in ['CON', 'ANN', 'LAV', 'SPE']:
            continue
        
        # Ottieni location dall'anagrafica
        loc_info = articolo_location_map.get(linea['articolo'])
        if not loc_info:
            continue
        
        location_id = loc_info['location_id']
        
        # Calcola tempo
        try:
            prezzo_float = float(linea['prezzo_ea'].replace(',', '.'))
            prezzo_linea = linea['qta'] * prezzo_float
            tempo = prezzo_linea / fResa
        except (ValueError, AttributeError):
            continue
        
        # Determina settimana
        data_scadenza = linea['data_scadenza']
        settimana_num = 0
        for i, sett in enumerate(settimane, start=1):
            if sett['inizio'] <= data_scadenza <= sett['fine']:
                settimana_num = i
                break
        
        if settimana_num == 0:
            continue
        
        ordine_key_str = f"{linea['rif_ordine']}|{linea['serie']}|{linea['appendice']}|{linea['anno']}"
        
        if location_id not in dati_per_area:
            dati_per_area[location_id] = {
                1: {'tempo': 0, 'ordini': set()},
                2: {'tempo': 0, 'ordini': set()},
                3: {'tempo': 0, 'ordini': set()}
            }
        
        dati_per_area[location_id][settimana_num]['tempo'] += tempo
        dati_per_area[location_id][settimana_num]['ordini'].add(ordine_key_str)
    
    # Struttura dati per i risultati
    pianificazione = []
    
    # Aggiungi soglia a ciascuna area per il template
    for area in aree:
        area.soglia_settimanale = soglie_per_area.get(area.id, 0)
    
    for area in aree:
        # Normalizza il nome dell'area: maiuscolo e spazi -> underscore
        area_nome_normalizzato = area.area.upper().replace(' ', '_')
        
        # Cerca la soglia con il nome normalizzato
        soglia_trovata = soglie.get(area_nome_normalizzato, 0)
        
        area_data = {
            'area': area,
            'settimane': [],
            'arretrato': 0,
            'num_ordini_arretrati': 0,
            'totale': 0,
            'soglia': soglia_trovata,
        }
        
        # Recupera i dati degli ordini arretrati per questa area
        arretrato_dati = arretrati_per_area.get(area.id, {'tempo': 0, 'ordini': set()})
        area_data['arretrato'] = round(arretrato_dati['tempo'], 2)
        area_data['num_ordini_arretrati'] = len(arretrato_dati['ordini'])
        
        # Recupera i dati pre-calcolati per questa area
        area_dati = dati_per_area.get(area.id, {
            1: {'tempo': 0, 'ordini': set()},
            2: {'tempo': 0, 'ordini': set()},
            3: {'tempo': 0, 'ordini': set()}
        })
        
        # La soglia configurata Ã¨ giÃ  su base settimanale (45 ore)
        soglia_settimanale = area_data['soglia']
        
        for i, settimana in enumerate(settimane, start=1):
            sett_dati = area_dati[i]
            tempo_totale = round(sett_dati['tempo'], 2)
            num_ordini = len(sett_dati['ordini'])
            
            # Per la settimana corrente, riproporziona la soglia in base alle ore rimanenti
            if i == 1:
                soglia_corrente = (ore_rimanenti_settimana_corrente / 45) * soglia_settimanale if soglia_settimanale > 0 else 0
            else:
                soglia_corrente = soglia_settimanale
            
            # Calcola lo stato per questa settimana
            if soglia_corrente > 0:
                percentuale_sett = (tempo_totale / soglia_corrente) * 100
                if percentuale_sett > 100:
                    stato_sett = 'danger'
                elif percentuale_sett > 80:
                    stato_sett = 'warning'
                else:
                    stato_sett = 'success'
            else:
                stato_sett = 'secondary'
                percentuale_sett = 0
            
            area_data['settimane'].append({
                'info': settimana,
                'tempo': tempo_totale,
                'num_ordini': num_ordini,
                'stato': stato_sett,
                'percentuale': round(percentuale_sett, 1),
                'soglia': round(soglia_corrente, 2)
            })
            
            area_data['totale'] += tempo_totale
        
        area_data['totale'] = round(area_data['totale'], 2)
        
        # Calcola lo stato (OK, Warning, Critico) basato sulla soglia totale (3 settimane)
        # Include anche gli arretrati nel calcolo dello stato
        # Per la soglia totale, considera la settimana corrente riproporzionata
        soglia_sett_1_riproporzionata = (ore_rimanenti_settimana_corrente / 45) * area_data['soglia'] if area_data['soglia'] > 0 else 0
        soglia_totale_3_settimane = soglia_sett_1_riproporzionata + (area_data['soglia'] * 2) if area_data['soglia'] > 0 else 0
        totale_con_arretrati = area_data['totale'] + area_data['arretrato']
        
        if soglia_totale_3_settimane > 0:
            percentuale = (totale_con_arretrati / soglia_totale_3_settimane) * 100
            if percentuale > 100:
                area_data['stato'] = 'danger'
                area_data['stato_label'] = 'Critico'
            elif percentuale > 80:
                area_data['stato'] = 'warning'
                area_data['stato_label'] = 'Attenzione'
            else:
                area_data['stato'] = 'success'
                area_data['stato_label'] = 'OK'
            area_data['percentuale'] = round(percentuale, 1)
        else:
            area_data['stato'] = 'secondary'
            area_data['stato_label'] = 'N/A'
            area_data['percentuale'] = 0
        
        # Aggiorna la soglia visualizzata nel totale (con settimana 1 riproporzionata)
        area_data['soglia'] = round(soglia_totale_3_settimane, 2)
        
        # Aggiungi solo se ha ordini (inclusi arretrati)
        if area_data['totale'] > 0 or area_data['arretrato'] > 0:
            pianificazione.append(area_data)
    
    # Determina se l'utente puÃ² gestire le soglie
    can_manage_soglie = isGeko(request.user)
    # Suggerisci destinatari email da Configuration
    suggested_emails = []
    try:
        to_raw = Configuration.objects.get(chiave="EMAIL_REPORT_PRODUZIONE_TO").valore
    except Configuration.DoesNotExist:
        to_raw = ''
    suggested_emails = [addr for addr in [e.strip() for e in to_raw.replace(';', ',').split(',')] if addr]
    suggested_to = ';'.join(suggested_emails)

    try:
        cc_raw = Configuration.objects.get(chiave="EMAIL_REPORT_PRODUZIONE_CC").valore
    except Configuration.DoesNotExist:
        cc_raw = ''
    suggested_cc = ';'.join([addr for addr in [e.strip() for e in cc_raw.replace(';', ',').split(',')] if addr])

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Pianificazione Produzione',
        'pianificazione': pianificazione,
        'settimane': settimane,
        'oggi': oggi,
        'aree': aree,  # Aggiungi tutte le aree per il form di modifica
        'soglie_per_area': soglie_per_area,  # Soglie indicizzate per area_id
        'can_manage_soglie': can_manage_soglie,
        'suggested_emails': suggested_emails,
        'suggested_to': suggested_to,
        'suggested_cc': suggested_cc,
    }
    return render(request, template_name='Pianificazione/tplPianificazione.html', context=context)


@user_passes_test(lambda u: isGeko(u))
@login_required
def vwAggiornaSoglia(request):
    """
    Vista AJAX per aggiornare la soglia di un'area.
    """
    if request.method == 'POST':
        try:
            area_id = request.POST.get('area_id')
            nuova_soglia = request.POST.get('soglia')
            
            if not area_id or nuova_soglia is None:
                return JsonResponse({'success': False, 'error': 'Parametri mancanti'}, status=400)
            
            # Recupera l'area
            area = Location.objects.get(id=area_id)
            
            # Normalizza il nome dell'area
            area_nome_normalizzato = area.area.upper().replace(' ', '_')
            chiave_config = f'SOGLIA_{area_nome_normalizzato}'
            
            # Converte la soglia in float e poi in stringa con virgola
            try:
                soglia_float = float(nuova_soglia)
                soglia_str = str(soglia_float).replace('.', ',')
            except ValueError:
                return JsonResponse({'success': False, 'error': 'Valore soglia non valido'}, status=400)
            
            # Aggiorna o crea la configurazione
            config, created = Configuration.objects.update_or_create(
                chiave=chiave_config,
                defaults={'valore': soglia_str}
            )
            
            return JsonResponse({
                'success': True, 
                'message': f'Soglia aggiornata per {area.area}',
                'area': area.area,
                'soglia': soglia_float
            })
            
        except Location.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Area non trovata'}, status=404)
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=500)
    
    return JsonResponse({'success': False, 'error': 'Metodo non consentito'}, status=405)


# ---------------------------------------------------------------------------
# Helpers privati per export/email pianificazione
# ---------------------------------------------------------------------------

def _build_pianificazione_data():
    """
    Restituisce (pianificazione, settimane, oggi) con la stessa logica di vwPianificazione.
    """
    oggi = datetime.now().date()
    inizio_settimana_1 = oggi - timedelta(days=oggi.weekday())

    settimane = []
    for i in range(3):
        inizio = inizio_settimana_1 + timedelta(weeks=i)
        fine = inizio + timedelta(days=6)
        settimane.append({
            'numero': i + 1,
            'inizio': inizio,
            'fine': fine,
            'label': f"Sett. {i+1} ({inizio.strftime('%d/%m')} - {fine.strftime('%d/%m')})"
        })

    aree = Location.objects.all().order_by('area')

    soglie = {}
    config_soglie = Configuration.objects.filter(chiave__startswith='SOGLIA_')
    for cfg in config_soglie:
        area_nome = cfg.chiave.replace('SOGLIA_', '')
        try:
            soglie[area_nome] = float(cfg.valore.replace(',', '.'))
        except (ValueError, AttributeError):
            soglie[area_nome] = 0

    try:
        resa_oraria = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
        fResa = float(resa_oraria.valore.replace(",", "."))
    except (Configuration.DoesNotExist, ValueError, AttributeError):
        fResa = 1

    ora_corrente = datetime.now()
    giorno_corrente = ora_corrente.weekday()
    ore_rimanenti_settimana_corrente = 0
    if giorno_corrente < 5:
        ora_del_giorno = ora_corrente.hour + ora_corrente.minute / 60
        if ora_del_giorno < 8:
            ore_oggi = 9
        elif ora_del_giorno < 17:
            ore_oggi = 17 - ora_del_giorno
        else:
            ore_oggi = 0
        ore_rimanenti_settimana_corrente = ore_oggi + (4 - giorno_corrente) * 9

    articolo_location_map = {}
    for anag in Anagrafica.objects.select_related('location').values('articolo', 'location__id', 'location__area'):
        if anag['articolo'] not in articolo_location_map:
            articolo_location_map[anag['articolo']] = {
                'location_id': anag['location__id'],
                'location_area': anag['location__area'],
            }

    ordine_key_stato_map = {}
    for ordine in Ordine.objects.values('rif_ordine', 'serie', 'appendice', 'anno', 'stato'):
        key = (ordine['rif_ordine'], ordine['serie'], ordine['appendice'], ordine['anno'])
        ordine_key_stato_map[key] = ordine['stato']

    data_inizio_totale = settimane[0]['inizio']
    data_fine_totale = settimane[-1]['fine']
    data_limite_arretrati = data_inizio_totale - timedelta(weeks=8)

    STATI_ESCLUSI = ['CON', 'ANN', 'LAV', 'SPE']

    # Arretrati
    arretrati_per_area = {}
    linee_arretrati_qs = (
        Linea.objects
        .filter(data_scadenza__gte=data_limite_arretrati, data_scadenza__lt=data_inizio_totale)
        .exclude(annullata=True).exclude(duplicata=True).exclude(emessa_bolla=True).exclude(appendice='0')
        .values('articolo', 'rif_ordine', 'serie', 'appendice', 'anno', 'qta', 'prezzo_ea')
    )
    for linea in linee_arretrati_qs:
        ordine_key = (linea['rif_ordine'], linea['serie'], linea['appendice'], linea['anno'])
        if ordine_key_stato_map.get(ordine_key) in STATI_ESCLUSI:
            continue
        loc_info = articolo_location_map.get(linea['articolo'])
        if not loc_info:
            continue
        try:
            prezzo_float = float(linea['prezzo_ea'].replace(',', '.'))
            tempo = linea['qta'] * prezzo_float / fResa
        except (ValueError, AttributeError):
            continue
        location_id = loc_info['location_id']
        if location_id not in arretrati_per_area:
            arretrati_per_area[location_id] = {'tempo': 0, 'ordini': set()}
        arretrati_per_area[location_id]['tempo'] += tempo
        arretrati_per_area[location_id]['ordini'].add(
            f"{linea['rif_ordine']}|{linea['serie']}|{linea['appendice']}|{linea['anno']}"
        )

    # Linee future
    dati_per_area = {}
    linee_aggregate_qs = (
        Linea.objects
        .filter(data_scadenza__gte=data_inizio_totale, data_scadenza__lte=data_fine_totale)
        .exclude(annullata=True).exclude(duplicata=True).exclude(emessa_bolla=True).exclude(appendice='0')
        .values('articolo', 'rif_ordine', 'serie', 'appendice', 'anno', 'qta', 'prezzo_ea', 'data_scadenza')
    )
    for linea in linee_aggregate_qs:
        ordine_key = (linea['rif_ordine'], linea['serie'], linea['appendice'], linea['anno'])
        if ordine_key_stato_map.get(ordine_key) in STATI_ESCLUSI:
            continue
        loc_info = articolo_location_map.get(linea['articolo'])
        if not loc_info:
            continue
        try:
            prezzo_float = float(linea['prezzo_ea'].replace(',', '.'))
            tempo = linea['qta'] * prezzo_float / fResa
        except (ValueError, AttributeError):
            continue
        settimana_num = 0
        for i, sett in enumerate(settimane, start=1):
            if sett['inizio'] <= linea['data_scadenza'] <= sett['fine']:
                settimana_num = i
                break
        if settimana_num == 0:
            continue
        location_id = loc_info['location_id']
        if location_id not in dati_per_area:
            dati_per_area[location_id] = {1: {'tempo': 0, 'ordini': set()},
                                           2: {'tempo': 0, 'ordini': set()},
                                           3: {'tempo': 0, 'ordini': set()}}
        dati_per_area[location_id][settimana_num]['tempo'] += tempo
        dati_per_area[location_id][settimana_num]['ordini'].add(
            f"{linea['rif_ordine']}|{linea['serie']}|{linea['appendice']}|{linea['anno']}"
        )

    # Assembla risultato per area
    pianificazione = []
    for area in aree:
        area_nome_normalizzato = area.area.upper().replace(' ', '_')
        soglia_trovata = soglie.get(area_nome_normalizzato, 0)

        area_data = {
            'area': area,
            'settimane': [],
            'arretrato': 0,
            'num_ordini_arretrati': 0,
            'totale': 0,
            'soglia': soglia_trovata,
        }

        arretrato_dati = arretrati_per_area.get(area.id, {'tempo': 0, 'ordini': set()})
        area_data['arretrato'] = round(arretrato_dati['tempo'], 2)
        area_data['num_ordini_arretrati'] = len(arretrato_dati['ordini'])

        area_dati = dati_per_area.get(area.id, {1: {'tempo': 0, 'ordini': set()},
                                                  2: {'tempo': 0, 'ordini': set()},
                                                  3: {'tempo': 0, 'ordini': set()}})
        soglia_settimanale = area_data['soglia']

        for i, settimana in enumerate(settimane, start=1):
            sett_dati = area_dati[i]
            tempo_totale = round(sett_dati['tempo'], 2)
            num_ordini = len(sett_dati['ordini'])
            if i == 1:
                soglia_corrente = (ore_rimanenti_settimana_corrente / 45) * soglia_settimanale if soglia_settimanale > 0 else 0
            else:
                soglia_corrente = soglia_settimanale
            percentuale_sett = (tempo_totale / soglia_corrente * 100) if soglia_corrente > 0 else 0
            area_data['settimane'].append({
                'info': settimana,
                'tempo': tempo_totale,
                'num_ordini': num_ordini,
                'percentuale': round(percentuale_sett, 1),
                'soglia': round(soglia_corrente, 2),
            })
            area_data['totale'] += tempo_totale

        area_data['totale'] = round(area_data['totale'], 2)
        soglia_sett_1_riproporzionata = (ore_rimanenti_settimana_corrente / 45) * area_data['soglia'] if area_data['soglia'] > 0 else 0
        soglia_totale_3_settimane = soglia_sett_1_riproporzionata + area_data['soglia'] * 2 if area_data['soglia'] > 0 else 0
        area_data['soglia'] = round(soglia_totale_3_settimane, 2)

        if area_data['totale'] > 0 or area_data['arretrato'] > 0:
            pianificazione.append(area_data)

    return pianificazione, settimane, oggi


def _get_commesse_bloccate_for_export():
    """
    Restituisce la lista ordini bloccati per export Excel.
    Criteri:
    - stato in INS, LAV, SPP
    - almeno una nota contenente: manca, mancante, bloccato, bloccata
    """
    note_filter = (
        Q(note__testo__icontains='manca') |
        Q(note__testo__icontains='mancante') |
        Q(note__testo__icontains='bloccato') |
        Q(note__testo__icontains='bloccata')
    )

    ordini_qs = (
        Ordine.objects
        .filter(stato__in=['INS', 'LAV', 'SPP'])
        .filter(note_filter)
        .select_related('location')
        .prefetch_related('note')
        .distinct()
        .order_by('data_scadenza', 'anno', 'serie', 'rif_ordine', 'appendice')
    )

    commesse = []
    for ordine in ordini_qs:
        if ordine.appendice and ordine.appendice != '0':
            riferimento = f"{ordine.serie}.{ordine.rif_ordine}.{ordine.appendice}-{ordine.anno}"
        else:
            riferimento = f"{ordine.serie}.{ordine.rif_ordine}-{ordine.anno}"

        note_rilevanti = []
        for n in ordine.note.all():
            testo = (n.testo or '').strip()
            testo_l = testo.lower()
            if (
                'manca' in testo_l or
                'mancante' in testo_l or
                'bloccato' in testo_l or
                'bloccata' in testo_l
            ):
                note_rilevanti.append(testo)

        if not note_rilevanti:
            continue

        # Calcola il numero totale di oggetti dalle linee dell'ordine
        num_oggetti = Linea.objects.filter(
            rif_ordine=ordine.rif_ordine,
            serie=ordine.serie,
            appendice=ordine.appendice,
            anno=ordine.anno
        ).exclude(
            annullata=True
        ).exclude(
            duplicata=True
        ).exclude(
            emessa_bolla=True
        ).aggregate(
            totale_qta=Sum('qta')
        )['totale_qta'] or 0

        commesse.append({
            'riferimento': riferimento,
            'stato': ordine.stato,
            'data_scadenza': ordine.data_scadenza,
            'num_oggetti': num_oggetti,
            'note': ' | '.join(note_rilevanti),
        })

    return commesse


def _build_pianificazione_xlsx_bytes(pianificazione, settimane, oggi):
    """
    Costruisce il file XLSX professionale in memoria e restituisce (BytesIO, filename).
    Layout:
      Riga 1 – Titolo (merge)
      Riga 2 – Data generazione + periodo (merge)
      Riga 3 – Legenda colori (merge)
      Riga 4 – Intestazioni raggruppamento settimane (merge per gruppo)
      Riga 5 – Intestazioni colonne (con commento descrittivo)
      Righe 6+ – Dati con celle colorate per stato (verde/giallo/rosso)
    Colori Bootstrap: primary=#0A5796, success=#198754, warning=#FFC107, danger=#DC3545
    """
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.comments import Comment as XLComment

    # Raggruppamento richiesto solo per export Excel.
    GROUPED_INTO_QUADRISITCA = {
        "AREA CATENE",
        "AREA CAVI FLESSIBILI",
        "AREA ELETTRONICA",
        "AREA JUNIOR",
        "AREA KIT COMMESSE",
        "AREA QUADRI",
    }
    QUADRISITCA_LABEL = "Area Quadrisitca"

    def aggregate_pianificazione_for_export(rows):
        aggregated = {}
        order = []

        for row in rows:
            area_name = row['area'].area
            target_name = (
                QUADRISITCA_LABEL
                if area_name.strip().upper() in GROUPED_INTO_QUADRISITCA
                else area_name
            )

            if target_name not in aggregated:
                aggregated[target_name] = {
                    'area_label': target_name,
                    'settimane': [
                        {'tempo': 0.0, 'num_ordini': 0, 'soglia': 0.0, 'percentuale': 0.0}
                        for _ in settimane
                    ],
                    'arretrato': 0.0,
                    'num_ordini_arretrati': 0,
                    'totale': 0.0,
                    'soglia': 0.0,
                }
                order.append(target_name)

            dest = aggregated[target_name]
            dest['arretrato'] += row.get('arretrato', 0) or 0
            dest['num_ordini_arretrati'] += row.get('num_ordini_arretrati', 0) or 0
            dest['totale'] += row.get('totale', 0) or 0
            dest['soglia'] += row.get('soglia', 0) or 0

            for idx, sett in enumerate(row.get('settimane', [])):
                if idx >= len(dest['settimane']):
                    continue
                dest['settimane'][idx]['tempo'] += sett.get('tempo', 0) or 0
                dest['settimane'][idx]['num_ordini'] += sett.get('num_ordini', 0) or 0
                dest['settimane'][idx]['soglia'] += sett.get('soglia', 0) or 0

        result = []
        for name in order:
            item = aggregated[name]
            item['arretrato'] = round(item['arretrato'], 2)
            item['totale'] = round(item['totale'], 2)
            item['soglia'] = round(item['soglia'], 2)

            for sett in item['settimane']:
                sett['tempo'] = round(sett['tempo'], 2)
                sett['soglia'] = round(sett['soglia'], 2)
                sett['percentuale'] = round((sett['tempo'] / sett['soglia'] * 100), 1) if sett['soglia'] > 0 else 0

            result.append(item)

        return result

    pianificazione = aggregate_pianificazione_for_export(pianificazione)

    # ---- palette colori Bootstrap ----
    C_HEADER     = "0A5796"   # blu scuro — titolo e intestazioni
    C_SUBHDR     = "BDD7EE"   # azzurro chiaro — raggruppamenti settimana
    C_SUCCESS    = "198754"   # verde Bootstrap
    C_SUCCESS_LT = "D1E7DD"   # verde chiaro — celle dati OK
    C_WARNING    = "FFC107"   # giallo Bootstrap
    C_WARNING_LT = "FFF3CD"   # giallo chiaro — celle dati Attenzione
    C_DANGER     = "DC3545"   # rosso Bootstrap
    C_DANGER_LT  = "F8D7DA"   # rosso chiaro — celle dati Critico
    C_SECONDARY  = "6C757D"   # grigio Bootstrap
    C_SECONDARY_LT = "E9ECEF" # grigio chiaro — celle N/D
    C_ORANGE_LT  = "FFF8E1"   # ambra chiaro — arretrato
    C_LEGEND     = "F8F9FA"   # grigio sfondo legenda
    C_WHITE      = "FFFFFF"

    def fill(c): return PatternFill("solid", fgColor=c)
    def font(bold=False, color="000000", size=11, italic=False):
        return Font(bold=bold, color=color, size=size, italic=italic, name="Calibri")
    def align(h="center", v="center", wrap=False):
        return Alignment(horizontal=h, vertical=v, wrap_text=wrap)

    thin = Side(style='thin', color='CCCCCC')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    def status_fill(perc, has_cap):
        if not has_cap: return fill(C_SECONDARY_LT)
        if perc > 100:  return fill(C_DANGER_LT)
        if perc > 80:   return fill(C_WARNING_LT)
        return fill(C_SUCCESS_LT)

    def status_font(perc, has_cap, bold=False):
        if not has_cap: return font(bold=bold, color=C_SECONDARY)
        if perc > 100:  return font(bold=bold, color="842029")
        if perc > 80:   return font(bold=bold, color="664D03")
        return font(bold=bold, color="0F5132")

    # ---- struttura colonne ----
    # Fixed left: Area, Arretrato(h), N°Ord.Arr
    # Per settimana: Ore Pian.(h), N°Ord, Capacità(h), Saturaz.(%)
    # Fixed right: Totale(h), Capacità Tot.(h), Stato
    FIXED_LEFT  = 3
    COLS_SETT   = 4
    FIXED_RIGHT = 3
    n_sett = len(settimane)
    total_cols = FIXED_LEFT + n_sett * COLS_SETT + FIXED_RIGHT
    last_col = get_column_letter(total_cols)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pianificazione"

    # ---- Riga 1: Titolo ----
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"] = "PIANIFICAZIONE PRODUZIONE"
    ws["A1"].fill = fill(C_HEADER)
    ws["A1"].font = font(bold=True, color=C_WHITE, size=16)
    ws["A1"].alignment = align()
    ws.row_dimensions[1].height = 32

    # ---- Riga 2: Generazione + periodo ----
    periodo = (f"{settimane[0]['inizio'].strftime('%d/%m/%Y')} "
               f"→ {settimane[-1]['fine'].strftime('%d/%m/%Y')}")
    ws.merge_cells(f"A2:{last_col}2")
    ws["A2"] = f"Generato il {oggi.strftime('%d/%m/%Y')}   |   Periodo: {periodo}"
    ws["A2"].fill = fill(C_SUBHDR)
    ws["A2"].font = font(size=10, color="1F3864")
    ws["A2"].alignment = align()
    ws.row_dimensions[2].height = 18

    # ---- Riga 3: Legenda ----
    ws.merge_cells(f"A3:{last_col}3")
    ws["A3"] = ("Legenda:   VERDE = OK (≤ 80% capacità)   "
                "GIALLO = Attenzione (80–100%)   "
                "ROSSO = Critico (> 100%)   |   "
                "Arretrato = ore scadute non ancora evase (ultime 8 settimane)")
    ws["A3"].fill = fill(C_LEGEND)
    ws["A3"].font = font(size=9, italic=True, color="555555")
    ws["A3"].alignment = align(h="left")
    ws.row_dimensions[3].height = 16

    # ---- Riga 4: Raggruppamenti settimane ----
    ws.row_dimensions[4].height = 20
    ws.merge_cells("A4:C4")
    ws["A4"] = ""
    ws["A4"].fill = fill(C_LEGEND)

    col_off = FIXED_LEFT + 1
    for sett in settimane:
        start_l = get_column_letter(col_off)
        end_l   = get_column_letter(col_off + COLS_SETT - 1)
        ws.merge_cells(f"{start_l}4:{end_l}4")
        cell = ws[f"{start_l}4"]
        cell.value     = sett['label']
        cell.fill      = fill(C_SUBHDR)
        cell.font      = font(bold=True, color="1F3864", size=10)
        cell.alignment = align()
        col_off += COLS_SETT

    start_tot = get_column_letter(col_off)
    end_tot   = get_column_letter(col_off + FIXED_RIGHT - 1)
    ws.merge_cells(f"{start_tot}4:{end_tot}4")
    cell = ws[f"{start_tot}4"]
    cell.value     = "Riepilogo Totale (3 settimane)"
    cell.fill      = fill(C_SUBHDR)
    cell.font      = font(bold=True, color="1F3864", size=10)
    cell.alignment = align()

    # ---- Riga 5: Intestazioni colonne ----
    ws.row_dimensions[5].height = 45
    HEADERS = [
        ("Area di\nProduzione",
         "Nome del reparto/area produttiva"),
        ("Arretrato\n(ore)",
         "Ore di lavoro teoriche relative a ordini con scadenza nelle ultime 8 "
         "settimane, non ancora evasi.\nFormula: Σ(Qtà × Prezzo unit.) / Resa Oraria"),
        ("N° Ord.\nArretrati",
         "Numero di ordini distinti in stato di arretrato"),
    ]
    for s in settimane:
        HEADERS += [
            (f"Ore\nPianificate\n(h)",
             f"Ore di lavoro teoriche da produrre nella settimana {s['label']}.\n"
             "Formula: Σ(Qtà × Prezzo unit.) / Resa Oraria\n"
             "Escluse: annullate, duplicate, già consegnate (bolla emessa), appendice 0."),
            ("N°\nOrdini",
             f"Numero di ordini con scadenza nella settimana {s['label']}"),
            ("Capacità\nDisp. (h)",
             f"Ore produttive disponibili nella settimana {s['label']}.\n"
             "Basato su 9 ore/giorno × 5 giorni = 45 ore/settimana per operatore.\n"
             "Settimana corrente: proporzionata alle ore lavorative rimanenti."),
            ("Saturaz.\n(%)",
             "Percentuale di saturazione = Ore Pianificate / Capacità × 100.\n"
             "Verde ≤ 80% | Giallo 80–100% | Rosso > 100%"),
        ]
    HEADERS += [
        ("Totale 3\nSett. (h)",
         "Somma delle ore pianificate nelle 3 settimane future"),
        ("Capacità\nTot. (h)",
         "Somma delle capacità disponibili nelle 3 settimane\n"
         "(settimana corrente proporzionata + 2 settimane intere)"),
        ("Stato\nComplessivo",
         "Stato calcolato su (Totale + Arretrato) rispetto alla Capacità Totale.\n"
         "OK / ATTENZIONE / CRITICO"),
    ]

    for c_idx, (header_text, desc) in enumerate(HEADERS, start=1):
        cell = ws.cell(row=5, column=c_idx)
        cell.value     = header_text
        cell.fill      = fill(C_HEADER)
        cell.font      = font(bold=True, color=C_WHITE, size=9)
        cell.alignment = align(wrap=True)
        cell.border    = border
        cmt = XLComment(desc, "METODO")
        cmt.width  = 220
        cmt.height = 90
        cell.comment = cmt

    # Intestazione Arretrato – colore ambra per distinguerla
    ws.cell(row=5, column=2).fill = fill("D4A017")
    ws.cell(row=5, column=3).fill = fill("D4A017")

    # ---- Righe dati ----
    for row_idx, item in enumerate(pianificazione, start=6):
        ws.row_dimensions[row_idx].height = 18
        col = 1

        # Area
        c = ws.cell(row=row_idx, column=col, value=item['area_label'])
        c.font = font(bold=True, size=10)
        c.alignment = align(h="left")
        c.border = border
        col += 1

        # Arretrato (h)
        has_arr = item['arretrato'] > 0
        c = ws.cell(row=row_idx, column=col, value=item['arretrato'])
        c.fill = fill(C_ORANGE_LT) if has_arr else fill(C_WHITE)
        c.font = font(bold=has_arr, color="664D03" if has_arr else "000000")
        c.number_format = '0.00'
        c.alignment = align()
        c.border = border
        col += 1

        # N° ordini arretrati
        c = ws.cell(row=row_idx, column=col, value=item['num_ordini_arretrati'])
        c.fill = fill(C_ORANGE_LT) if has_arr else fill(C_WHITE)
        c.alignment = align()
        c.border = border
        col += 1

        # Per settimana
        for sett_data in item['settimane']:
            perc     = sett_data['percentuale']
            has_cap  = sett_data['soglia'] > 0
            s_fill   = status_fill(perc, has_cap)
            s_font   = status_font(perc, has_cap)

            # Ore pianificate
            c = ws.cell(row=row_idx, column=col, value=sett_data['tempo'])
            c.fill = s_fill; c.font = s_font
            c.number_format = '0.00'; c.alignment = align(); c.border = border
            col += 1

            # N° ordini
            c = ws.cell(row=row_idx, column=col, value=sett_data['num_ordini'])
            c.fill = s_fill; c.alignment = align(); c.border = border
            col += 1

            # Capacità disponibile
            c = ws.cell(row=row_idx, column=col, value=sett_data['soglia'])
            c.font = font(italic=True, color="555555", size=9)
            c.number_format = '0.00'; c.alignment = align(); c.border = border
            col += 1

            # Saturazione %
            c = ws.cell(row=row_idx, column=col, value=perc)
            c.fill = s_fill; c.font = status_font(perc, has_cap, bold=True)
            c.number_format = '0.0"%"'; c.alignment = align(); c.border = border
            col += 1

        # Totale (h)
        totale_con_arr = item['totale'] + item['arretrato']
        perc_tot = (totale_con_arr / item['soglia'] * 100) if item['soglia'] > 0 else 0
        has_cap_tot = item['soglia'] > 0
        c = ws.cell(row=row_idx, column=col, value=item['totale'])
        c.fill = status_fill(perc_tot, has_cap_tot)
        c.font = status_font(perc_tot, has_cap_tot, bold=True)
        c.number_format = '0.00'; c.alignment = align(); c.border = border
        col += 1

        # Capacità totale (h)
        c = ws.cell(row=row_idx, column=col, value=item['soglia'])
        c.font = font(italic=True, color="555555", size=9)
        c.number_format = '0.00'; c.alignment = align(); c.border = border
        col += 1

        # Stato
        if has_cap_tot:
            if perc_tot > 100:
                stato_label = "CRITICO"
                s_fill = fill(C_DANGER); s_font = font(bold=True, color=C_WHITE)
            elif perc_tot > 80:
                stato_label = "ATTENZIONE"
                s_fill = fill(C_WARNING); s_font = font(bold=True, color="000000")
            else:
                stato_label = "OK"
                s_fill = fill(C_SUCCESS); s_font = font(bold=True, color=C_WHITE)
        else:
            stato_label = "N/D"
            s_fill = fill(C_SECONDARY_LT); s_font = font(color=C_SECONDARY)
        c = ws.cell(row=row_idx, column=col, value=stato_label)
        c.fill = s_fill; c.font = s_font
        c.alignment = align(); c.border = border

    # ---- Larghezze colonne ottimizzate ----
    COL_WIDTHS = [22, 12, 10]  # Area, Arretrato, N°OrdArr
    for _ in settimane:
        COL_WIDTHS += [13, 9, 12, 10]  # Ore, N°Ord, Capacità, Saturaz
    COL_WIDTHS += [13, 13, 12]  # Totale, CapTot, Stato
    for c_idx, w in enumerate(COL_WIDTHS, start=1):
        ws.column_dimensions[get_column_letter(c_idx)].width = w

    # ---- Blocca riquadri: intestazioni fisse ----
    ws.freeze_panes = "B6"

    # ---- Sheet 2: Commesse bloccate ----
    commesse_bloccate = _get_commesse_bloccate_for_export()
    ws_blocked = wb.create_sheet(title="Commesse Bloccate")

    ws_blocked.merge_cells("A1:E1")
    ws_blocked["A1"] = "COMMESSE BLOCCATE"
    ws_blocked["A1"].fill = fill(C_HEADER)
    ws_blocked["A1"].font = font(bold=True, color=C_WHITE, size=14)
    ws_blocked["A1"].alignment = align()
    ws_blocked.row_dimensions[1].height = 28

    ws_blocked.merge_cells("A2:E2")
    ws_blocked["A2"] = (
        f"Generato il {oggi.strftime('%d/%m/%Y')} | "
        "Criteri: Stato in INS/LAV/SPP e note contenenti "
        "Manca, Mancante, Bloccato, Bloccata"
    )
    ws_blocked["A2"].fill = fill(C_SUBHDR)
    ws_blocked["A2"].font = font(size=10, color="1F3864")
    ws_blocked["A2"].alignment = align(h="left")
    ws_blocked.row_dimensions[2].height = 20

    blocked_headers = [
        "Commessa",
        "Stato",
        "Data Scadenza",
        "N° Oggetti",
        "Note Bloccanti",
    ]
    for idx, h in enumerate(blocked_headers, start=1):
        c = ws_blocked.cell(row=4, column=idx, value=h)
        c.fill = fill(C_HEADER)
        c.font = font(bold=True, color=C_WHITE, size=10)
        c.alignment = align()
        c.border = border

    if commesse_bloccate:
        for row_idx, item in enumerate(commesse_bloccate, start=5):
            c = ws_blocked.cell(row=row_idx, column=1, value=item['riferimento'])
            c.alignment = align(h="left")
            c.border = border

            c = ws_blocked.cell(row=row_idx, column=2, value=item['stato'])
            c.alignment = align()
            c.border = border

            c = ws_blocked.cell(row=row_idx, column=3, value=item['data_scadenza'])
            c.number_format = 'DD/MM/YYYY'
            c.alignment = align()
            c.border = border

            c = ws_blocked.cell(row=row_idx, column=4, value=item['num_oggetti'])
            c.alignment = align()
            c.border = border

            c = ws_blocked.cell(row=row_idx, column=5, value=item['note'])
            c.alignment = align(h="left", wrap=True)
            c.border = border
    else:
        ws_blocked.merge_cells("A5:E5")
        c = ws_blocked["A5"]
        c.value = "Nessuna commessa bloccata trovata con i criteri selezionati."
        c.fill = fill(C_SECONDARY_LT)
        c.font = font(italic=True, color=C_SECONDARY)
        c.alignment = align(h="left")
        c.border = border

    ws_blocked.column_dimensions["A"].width = 24
    ws_blocked.column_dimensions["B"].width = 12
    ws_blocked.column_dimensions["C"].width = 16
    ws_blocked.column_dimensions["D"].width = 12
    ws_blocked.column_dimensions["E"].width = 90
    ws_blocked.freeze_panes = "A5"

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    filename = "pianificazione_{}.xlsx".format(oggi.strftime('%Y%m%d'))
    return output, filename


@user_passes_test(lambda u: isGeko(u) or isCustomerAnalisi(u))
@login_required
def export_pianificazione_xlsx(request):
    """
    Esporta la pianificazione in formato XLSX.
    """
    pianificazione, settimane, oggi = _build_pianificazione_data()
    output, filename = _build_pianificazione_xlsx_bytes(pianificazione, settimane, oggi)
    response = HttpResponse(output, content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


PIANIFICAZIONE_URL = "https://metodo.gekotecnologie.com/PRODUZIONE/vwPianificazione"
PIANIFICAZIONE_REPLY_TO = "geko.sas@gmail.com"


def _parse_recipient_list(raw_value):
    if not raw_value:
        return []
    return [addr.strip() for addr in raw_value.replace(';', ',').split(',') if addr.strip()]


def _get_pianificazione_report_recipients(override_to=None):
    to_recipients = _parse_recipient_list(override_to)
    if not to_recipients:
        try:
            to_raw = Configuration.objects.get(chiave="EMAIL_REPORT_PRODUZIONE_TO").valore
        except Configuration.DoesNotExist:
            to_raw = ''
        to_recipients.extend(_parse_recipient_list(to_raw))

    cc_recipients = []
    try:
        cc_raw = Configuration.objects.get(chiave="EMAIL_REPORT_PRODUZIONE_CC").valore
    except Configuration.DoesNotExist:
        cc_raw = ''
    cc_recipients.extend(_parse_recipient_list(cc_raw))

    to_recipients = list(dict.fromkeys(to_recipients))
    cc_recipients = [addr for addr in dict.fromkeys(cc_recipients) if addr not in to_recipients]
    return to_recipients, cc_recipients


def _send_pianificazione_report_email(to_override=None, subject='Report Pianificazione Produzione', user_message=''):
    to_recipients, cc_recipients = _get_pianificazione_report_recipients(to_override)
    if not to_recipients:
        raise ValueError('Destinatari principali non configurati')

    try:
        from_addr = Configuration.objects.get(chiave="EMAIL_METODO_USER").valore
    except Configuration.DoesNotExist as exc:
        raise ValueError('Configurazione email mittente mancante') from exc

    pianificazione, settimane, oggi = _build_pianificazione_data()
    output, filename = _build_pianificazione_xlsx_bytes(pianificazione, settimane, oggi)

    periodo = (f"{settimane[0]['inizio'].strftime('%d/%m/%Y')} "
               f"&ndash; {settimane[-1]['fine'].strftime('%d/%m/%Y')}")
    body_parts = []
    if user_message:
        body_parts.append(f"<p>{user_message}</p>")
    body_parts.append(
        f"<p>In allegato il report di pianificazione produzione "
        f"per il periodo <strong>{periodo}</strong>, "
        f"generato il <strong>{oggi.strftime('%d/%m/%Y')}</strong>.</p>"
    )
    body_parts.append(
        f'<p>Puoi visualizzare la pianificazione aggiornata in tempo reale al seguente link:<br>'
        f'<a href="{PIANIFICAZIONE_URL}">{PIANIFICAZIONE_URL}</a></p>'
    )
    body_parts.append(
        "<p style='color:#888;font-size:12px;'>-- METODO | Gekotecnologie --</p>"
    )
    message_body = "\n".join(body_parts)

    reports_dir = os.path.join('Metodo', 'media', 'mailAttachments', 'pianificazione_reports')
    os.makedirs(reports_dir, exist_ok=True)
    safe_filename = f"pianificazione_{oggi.strftime('%Y%m%d')}_{datetime.now().strftime('%H%M%S')}.xlsx"
    report_path = os.path.join(reports_dir, safe_filename)

    try:
        with open(report_path, 'wb') as report_file:
            report_file.write(output.getvalue())
        sendEmail(
            subject,
            message_body,
            from_addr,
            ', '.join(to_recipients),
            PIANIFICAZIONE_REPLY_TO,
            attachment_path=report_path,
            filename=safe_filename,
            ccAddress=', '.join(cc_recipients) if cc_recipients else None,
        )
    except Exception:
        if os.path.exists(report_path):
            os.remove(report_path)
        raise

    return {
        'to': to_recipients,
        'cc': cc_recipients,
        'filename': safe_filename,
    }


def scSendPianificazioneReportEmail():
    try:
        result = _send_pianificazione_report_email()
        loggerScheduler.info(
            "Report pianificazione inviato automaticamente. To: %s | Cc: %s | File: %s",
            ', '.join(result['to']),
            ', '.join(result['cc']) or '-',
            result['filename'],
        )
    except Exception as exc:
        loggerScheduler.error("Errore invio automatico report pianificazione: %s", str(exc))


@user_passes_test(lambda u: isGeko(u) or isCustomerAnalisi(u))
@login_required
def send_pianificazione_report_email(request):
    """
    Genera il report pianificazione in xlsx e lo invia via email.
    Parametri POST: to, subject (opzionale), message (opzionale)
    """
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Metodo non consentito'}, status=405)

    to_raw = request.POST.get('to', '').strip()
    if not to_raw:
        return JsonResponse({'status': 'error', 'message': 'Destinatario mancante'}, status=400)

    subject = request.POST.get('subject', 'Report Pianificazione Produzione')
    user_message = request.POST.get('message', '').strip()

    try:
        _send_pianificazione_report_email(
            to_override=to_raw,
            subject=subject,
            user_message=user_message,
        )
    except ValueError as exc:
        return JsonResponse({'status': 'error', 'message': str(exc)}, status=400)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': f'Errore invio email: {str(e)}'}, status=500)

    return JsonResponse({'status': 'ok', 'message': 'Email inviata con successo'})