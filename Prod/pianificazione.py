from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q, Subquery, OuterRef, Sum, F, FloatField, Value, Case, When, CharField
from django.db.models.functions import Cast, Replace, Concat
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
    config_soglie = Configuration.objects.filter(chiave__startswith='SOGLIA_')
    for config in config_soglie:
        # Estrae il nome dell'area dalla chiave (es: SOGLIA_QUADRI -> QUADRI)
        area_nome = config.chiave.replace('SOGLIA_', '')
        try:
            valore = float(config.valore.replace(',', '.'))
            soglie[area_nome] = valore
        except (ValueError, AttributeError):
            soglie[area_nome] = 0
    
    # Recupera PREZZO_RESA_ORARIA
    try:
        resa_oraria = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
        fResa = float(resa_oraria.valore.replace(",", "."))
    except (Configuration.DoesNotExist, ValueError, AttributeError):
        fResa = 1  # Valore di default per evitare divisione per zero
    
    # Crea mapping area -> lista articoli (una sola query)
    area_articoli_map = {}
    for area in aree:
        area_articoli_map[area.id] = list(Anagrafica.objects.filter(location=area).values_list("articolo", flat=True))
    
    # Recupera subquery per location dall'anagrafica
    anag_location_subquery = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__id")[:1]
    anag_area_subquery = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")[:1]
    
    # Calcola tutte le date range per le 3 settimane
    data_inizio_totale = settimane[0]['inizio']
    data_fine_totale = settimane[-1]['fine']
    
    # QUERY PER ORDINI ARRETRATI: Recupera le linee con scadenza nelle 4 settimane precedenti
    # Conteggia solamente le linee non ancora consegnate o consegnate parzialmente
    data_limite_arretrati = data_inizio_totale - timedelta(weeks=4)
    linee_arretrati = Linea.objects.filter(
        data_scadenza__gte=data_limite_arretrati,
        data_scadenza__lt=data_inizio_totale,
    ).exclude(
        annullata=True
    ).exclude(
        duplicata=True
    ).exclude(
        emessa_bolla=True  # Escludi le linee già consegnate
    ).annotate(
        location_id=Subquery(anag_location_subquery),
        location_area=Subquery(anag_area_subquery),
        prezzoFloat=Cast(Replace(F('prezzo_ea'), Value(","), Value(".")), FloatField()),
        prezzoLinea=F('qta') * F('prezzoFloat'),
        ordine_key=Concat(
            F('rif_ordine'), Value('|'),
            F('serie'), Value('|'),
            F('appendice'), Value('|'),
            F('anno'),
            output_field=CharField()
        )
    ).values(
        'location_id', 'location_area', 'ordine_key',
        'rif_ordine', 'serie', 'appendice', 'anno'
    ).annotate(
        tempo=Sum('prezzoLinea') / fResa
    ).order_by('location_id', 'ordine_key')
    
    # QUERY UNICA: Recupera tutte le linee delle prossime 3 settimane con calcolo tempo
    linee_aggregate = Linea.objects.filter(
        data_scadenza__gte=data_inizio_totale,
        data_scadenza__lte=data_fine_totale,
    ).exclude(
        annullata=True
    ).exclude(
        duplicata=True
    ).annotate(
        location_id=Subquery(anag_location_subquery),
        location_area=Subquery(anag_area_subquery),
        prezzoFloat=Cast(Replace(F('prezzo_ea'), Value(","), Value(".")), FloatField()),
        prezzoLinea=F('qta') * F('prezzoFloat'),
        # Crea una chiave univoca per l'ordine
        ordine_key=Concat(
            F('rif_ordine'), Value('|'),
            F('serie'), Value('|'),
            F('appendice'), Value('|'),
            F('anno'),
            output_field=CharField()
        ),
        # Determina a quale settimana appartiene
        settimana_num=Case(
            When(data_scadenza__gte=settimane[0]['inizio'], data_scadenza__lte=settimane[0]['fine'], then=Value(1)),
            When(data_scadenza__gte=settimane[1]['inizio'], data_scadenza__lte=settimane[1]['fine'], then=Value(2)),
            When(data_scadenza__gte=settimane[2]['inizio'], data_scadenza__lte=settimane[2]['fine'], then=Value(3)),
            default=Value(0)
        )
    ).values(
        'location_id', 'location_area', 'settimana_num', 'ordine_key', 
        'rif_ordine', 'serie', 'appendice', 'anno'
    ).annotate(
        tempo=Sum('prezzoLinea') / fResa
    ).order_by('location_id', 'settimana_num', 'ordine_key')
    
    # Organizza i dati per area e settimana
    dati_per_area = {}
    arretrati_per_area = {}  # Per tenere traccia degli ordini arretrati
    ordini_per_area_settimana = {}  # Per tenere traccia degli ordini unici
    
    # Processa gli ordini arretrati
    for linea_agg in linee_arretrati:
        location_id = linea_agg['location_id']
        ordine_key = linea_agg['ordine_key']
        tempo = linea_agg['tempo'] or 0
        
        if location_id not in arretrati_per_area:
            arretrati_per_area[location_id] = {'tempo': 0, 'ordini': set()}
        
        arretrati_per_area[location_id]['tempo'] += tempo
        arretrati_per_area[location_id]['ordini'].add(ordine_key)
    
    for linea_agg in linee_aggregate:
        location_id = linea_agg['location_id']
        settimana_num = linea_agg['settimana_num']
        ordine_key = linea_agg['ordine_key']
        tempo = linea_agg['tempo'] or 0
        
        if location_id not in dati_per_area:
            dati_per_area[location_id] = {
                1: {'tempo': 0, 'ordini': set()},
                2: {'tempo': 0, 'ordini': set()},
                3: {'tempo': 0, 'ordini': set()}
            }
        
        if settimana_num > 0:
            dati_per_area[location_id][settimana_num]['tempo'] += tempo
            dati_per_area[location_id][settimana_num]['ordini'].add(ordine_key)
    
    # Struttura dati per i risultati
    pianificazione = []
    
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
        
        # La soglia configurata è già su base settimanale
        soglia_settimanale = area_data['soglia']
        
        for i, settimana in enumerate(settimane, start=1):
            sett_dati = area_dati[i]
            tempo_totale = round(sett_dati['tempo'], 2)
            num_ordini = len(sett_dati['ordini'])
            
            # Calcola lo stato per questa settimana
            if soglia_settimanale > 0:
                percentuale_sett = (tempo_totale / soglia_settimanale) * 100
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
                'soglia': round(soglia_settimanale, 2)
            })
            
            area_data['totale'] += tempo_totale
        
        area_data['totale'] = round(area_data['totale'], 2)
        
        # Calcola lo stato (OK, Warning, Critico) basato sulla soglia totale (3 settimane)
        # Include anche gli arretrati nel calcolo dello stato
        soglia_totale_3_settimane = area_data['soglia'] * 3 if area_data['soglia'] > 0 else 0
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
        
        # Aggiorna la soglia visualizzata nel totale (3 settimane)
        area_data['soglia'] = soglia_totale_3_settimane
        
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
    }
    
    return render(request, template_name='Pianificazione/tplPianificazione.html', context=context)
