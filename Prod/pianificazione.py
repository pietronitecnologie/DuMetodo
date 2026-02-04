from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q, Subquery, OuterRef, Sum, F, FloatField, Value, Case, When, CharField
from django.db.models.functions import Cast, Replace, Concat
from django.http import JsonResponse
from datetime import datetime, timedelta
from Plan.models import Location
from .models import Ordine, Configuration, Linea, Anagrafica

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

@user_passes_test(lambda u: isGeko(u))
@login_required
def vwPianificazione(request):
    """
    Vista per la pianificazione della produzione.
    Mostra il tempo di produzione teorico per area per le prossime 3 settimane.
    
    Criteri di calcolo:
    - Esclude linee annullate, duplicate e già consegnate (emessa_bolla=True)
    - Esclude appendice '0'
    - Esclude ordini con stato: CON (Consegnato), ANN (Annullato), LAV (Lavorazione), SPE (Spedito)
    - Include arretrati delle 4 settimane precedenti con gli stessi criteri
    - Calcola le ore in base al prezzo totale della linea diviso per la resa oraria
    """
    
    # Calcola le date per le prossime 3 settimane
    oggi = datetime.now().date()
    inizio_settimana_1 = oggi - timedelta(days=oggi.weekday())  # Lunedì di questa settimana
    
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
    # Orario lavorativo: Lunedì-Venerdì, 8:00-17:00 (9 ore al giorno, 45 ore a settimana)
    ora_corrente = datetime.now()
    giorno_corrente = ora_corrente.weekday()  # 0=Lunedì, 6=Domenica
    ore_rimanenti_settimana_corrente = 0
    
    if giorno_corrente < 5:  # Da Lunedì (0) a Venerdì (4)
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
    # Se è sabato (5) o domenica (6), ore_rimanenti_settimana_corrente rimane 0
    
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
    # - Linee annullate, duplicate, già consegnate (emessa_bolla)
    # - Appendice '0'
    # - Ordini con stato CON, ANN, LAV, SPE
    data_limite_arretrati = data_inizio_totale - timedelta(weeks=4)
    linee_arretrati_qs = Linea.objects.filter(
        data_scadenza__gte=data_limite_arretrati,
        data_scadenza__lt=data_inizio_totale,
    ).exclude(
        annullata=True
    ).exclude(
        duplicata=True
    ).exclude(
        emessa_bolla=True  # Escludi le linee già consegnate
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
        emessa_bolla=True  # Escludi le linee già consegnate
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
        
        # La soglia configurata è già su base settimanale (45 ore)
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
    
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle': 'Pianificazione Produzione',
        'pianificazione': pianificazione,
        'settimane': settimane,
        'oggi': oggi,
        'aree': aree,  # Aggiungi tutte le aree per il form di modifica
        'soglie_per_area': soglie_per_area,  # Soglie indicizzate per area_id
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
