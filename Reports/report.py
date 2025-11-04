from sqlite3 import DataError
from urllib.request import HTTPDefaultErrorHandler
from Prod.templatetags.custom_filters import toHours
import xlsxwriter
import io
from django.shortcuts import render
from Plan.models import WorkOrder
from Timbratura.models import Timbratura
from Prod.models import Ordine, Anagrafica, ControlloQlta, Tracciabilita, Linea
from django.db.models import Max, FloatField, IntegerField
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import F, Subquery, OuterRef, Sum, Count, Q, ExpressionWrapper, DurationField, Avg, Case, When, CharField
from django.db.models.functions import ExtractWeek, Cast
from .dashboard import NumeroArticoliConsegnati, NumeroOreLavorate, NumeroOrdiniConsegnati
import datetime


def productionReport(dF,dT, export):
    output = io.BytesIO()

    # Create an new Excel file and add a worksheet.
    workbook = xlsxwriter.Workbook(output,{'remove_timezone':True,'default_date_format':'dd/mm/yyyy'})
    
    reportTotalizzatori(workbook, dF, dT, export)
    reportListati(workbook, dF, dT, export)

    workbook.close()

    output.seek(0)
    
    return output

def reportTotalizzatori(workbook, dF, dT, export):
    worksheet = workbook.add_worksheet("Report")
    worksheet.hide_gridlines(2)

    #title
    fTitle = workbook.add_format()
    fTitle.set_font_size(32)
    fTitle.set_font_color('white')
    fTitle.set_bg_color('black')
    fTitle.set_align('center')
    fTitle.set_align('vcenter')
    worksheet.merge_range('A1:F1', 'Geko srl', fTitle)

    #subtitle
    fSTitle = workbook.add_format()
    fSTitle.set_font_size(20)
    fSTitle.set_font_color('white')
    fSTitle.set_bg_color('black')
    fSTitle.set_align('left')
    fSTitle.set_align('vcenter')
    worksheet.merge_range('G1:M1', 'Metodo Report', fSTitle)


    #data
    fHeader = workbook.add_format()
    fHeader.set_bold()
    worksheet.merge_range('A3:B3', 'Data Inizio', fHeader)
    worksheet.merge_range('A4:B4', 'Data Fine', fHeader)
    worksheet.write('C3',f'{dF}')
    worksheet.write('C4',f'{dT}')

    #note
    fNote = workbook.add_format({'align': 'left'})
    fNote.set_border(1)
    fNote.set_align('top')
    worksheet.merge_range('H3:M5', 'Report di produzione. Generazione atuomatica da Metodo.', fNote)
    worksheet.write('H2','Note',fHeader)

    #section
    fSection = workbook.add_format()
    fSection.set_font_size(18)
    fSection.set_bold()
    fSection.set_bottom(1)
    fSection.set_align('center')
    worksheet.merge_range('A7:M7', 'Totalizzatori', fSection)

    #tabella
    worksheet.write('A9','Asset',fHeader)
    worksheet.write('E9','Totale',fHeader)

    #dati
    fDati = workbook.add_format()
    fDati.set_font_size(10)

    #numeri
    fNumeri = workbook.add_format()
    fNumeri.set_num_format('#,##00.00')

    #duration
    fDuration = workbook.add_format({'num_format': '[h]:mm'})

    #prendo dati totalizzatori
    stats = getTotalizzatori(dtF=dF, dtT=dT)

    n = 10
    #worksheet.write(f'A{n}','Controlli Qualita',fDati)
    #worksheet.write_number(f'E{n}',float(stats['noQlta']),fNumeri)
    #n += 1
    worksheet.write(f'A{n}','Tracciature',fDati)
    worksheet.write_number(f'E{n}',float(stats['noTrcc']),fNumeri)
    worksheet.write(f'F{n}',f"EA",fDati)
    n += 1
    worksheet.write(f'A{n}','Articoli',fDati)
    worksheet.write_number(f'E{n}',float(stats['noArt']),fNumeri)
    worksheet.write(f'F{n}',f"Pezzi",fDati)
    n += 1
    if export == "produzione":
        worksheet.write(f'A{n}','Ore',fDati)
        worksheet.write_number(f'E{n}',float(stats['noOre']),fNumeri)
        worksheet.write(f'F{n}',f"ore",fDati)
        n += 1

    worksheet.write(f'A{n}','Commesse',fDati)
    worksheet.write_number(f'E{n}',float(stats['noOrd']),fNumeri)
    worksheet.write(f'F{n}',f"EA",fDati)
    n += 3
    
    worksheet.write(f'A{n}','Ordini Consegnati in Tempo',fDati)
    worksheet.write_number(f'E{n}',float(stats['inTimeOrd']),fNumeri)
    worksheet.write(f'F{n}',f"EA",fDati)
    n += 1

    worksheet.write(f'A{n}','On Time Delivery',fDati)
    worksheet.write_number(f'E{n}',float(stats['OTD']),fNumeri)
    worksheet.write(f'F{n}',f"%",fDati)
    n += 1

    worksheet.write(f'A{n}','Ordini Conseganti in Ritardo',fDati)
    worksheet.write_number(f'E{n}',float(stats['outTimeOrd']),fNumeri)
    worksheet.write(f'F{n}',f"EA",fDati)
    worksheet.write_number(f'G{n}',float(stats['outTimeOrd'])/float(stats['noOrd'])*100,fNumeri)
    worksheet.write(f'H{n}',f"%",fDati)
    n += 1

    worksheet.write(f'A{n}','Ordini in Ritardo dovuti a mancanza materiale',fDati)
    worksheet.write_number(f'E{n}',float(stats['outTimeNote']),fNumeri)
    worksheet.write(f'F{n}',f"EA",fDati)
    worksheet.write_number(f'G{n}',float(stats['outTimeNote'])/float(stats['noOrd'])*100,fNumeri)
    worksheet.write(f'H{n}',f"%",fDati)
    n += 1

    worksheet.write(f'A{n}','Ordini Inseriti in Ritardo dal cliente e consegnati in ritardo',fDati)
    worksheet.write_number(f'E{n}',float(stats['ordInsRit']),fNumeri)
    worksheet.write(f'F{n}',f"EA",fDati)
    worksheet.write_number(f'G{n}',float(stats['ordInsRit'])/float(stats['noOrd'])*100,fNumeri)
    worksheet.write(f'H{n}',f"%",fDati)
    n += 1

    worksheet.write(f'A{n}','Ordini Inseriti in Ritardo dal cliente e consegnati in tempo',fDati)
    worksheet.write_number(f'E{n}',float(stats['ordInsCon']),fNumeri)
    worksheet.write(f'F{n}',f"EA",fDati)
    n += 1

    worksheet.write(f'A{n}','Tempo medio di ritardo',fDati)
    worksheet.write_datetime(f'E{n}',stats['delayAvg'],fDuration)
    n += 1

    if export == "produzione":
        #aree
        worksheet.merge_range(f'A{n}:M{n}', 'Aree', fSection)
        stats = getAree(dtF=dF, dtT=dT)
        n += 2

        worksheet.write(f'A{n}',f"Area",fHeader)
        worksheet.write(f'E{n}',f"Ore",fHeader)
        worksheet.write(f'F{n}',f"Pezzi",fHeader)
        worksheet.write(f'G{n}',f"PezziOra",fHeader)

        n += 1
        ni = n
        for area in stats['Areas']:
            worksheet.write(f'A{n}',f"{area['location']}",fDati)
            worksheet.write_number(f'E{n}',float(area['locationT']),fNumeri)
            worksheet.write_number(f'F{n}',float(area['locationN']),fNumeri)
            worksheet.write(f'G{n}',f"=F{n}/E{n}",fDati)
            n += 1
        nf = n
        
        #somme
        worksheet.write(f'E{nf}',f"=SUM(E{ni}:E{nf-1})",fHeader)
        worksheet.write(f'F{nf}',f"=SUM(F{ni}:F{nf-1})",fHeader)
        n = nf+2

    #TOPLISTS

    ko = getTopKo(dtF=dF,dtT=dT)
    worksheet.merge_range(f'A{n}:M{n}', 'Top 10 Ko per Articolo', fSection)
    n += 2
    worksheet.write(f'A{n}','Articolo',fHeader)
    worksheet.write(f'E{n}','# Ordini in Ko',fHeader)

    worksheet.write(f'H{n}','Controllo',fHeader)
    worksheet.write(f'K{n}','# Ordini in Ko',fHeader)

    na = n + 1
    nc = n + 1
    
    #TopCodice
    for k in ko['topCodice']:
        worksheet.write(f'A{na}',str(k['codiceProdotto']),fDati)
        worksheet.write_number(f'E{na}',k['totale'],fNumeri)
        na += 1

    #TopCheck
    for k in ko['topCheck']:
        worksheet.write(f'H{nc}',str(k['check_rif__nome']),fDati)
        worksheet.write_number(f'K{nc}',k['totale'],fNumeri)
        nc += 1
    
    n = na + 1

def reportListati(workbook, dF, dT, export):
    listati = getListati(dF,dT)
    #header
    fHeader = workbook.add_format()
    fHeader.set_bold()

    #dati
    fDati = workbook.add_format()
    fDati.set_font_size(10)

    #numeri
    fNumeri = workbook.add_format()
    fNumeri.set_num_format('#,##00.00')
    
    #date
    fDate = workbook.add_format({'num_format': 'dd/mm/yyy'})

    worksheet = workbook.add_worksheet("Listato Qlta")
    worksheet.hide_gridlines(2)


    worksheet.write(f'A1',"Ordine",fHeader)
    worksheet.write(f'B1',"Codice",fHeader)
    worksheet.write(f'C1',"Controllo",fHeader)
    worksheet.write(f'D1',"Data",fHeader)
    worksheet.write(f'E1',"Ko",fHeader)
    worksheet.write(f'F1',"Qta In Ordine",fHeader)
    n=2
    for l in listati['Qlta']:
        worksheet.write(f'A{n}',l.ordine,fDati)
        worksheet.write(f'B{n}',l.codiceProdotto,fDati)
        worksheet.write(f'C{n}',l.check_rif.nome,fDati)
        worksheet.write_datetime(f'D{n}',l.data_inserimento,fDate)
        worksheet.write(f'E{n}',l.ko,fDati)
        worksheet.write(f'F{n}',l.qtaInOrdine,fDati)
        n += 1
    
    worksheet = workbook.add_worksheet("Listato Ordini")
    worksheet.hide_gridlines(2)


    worksheet.write(f'A1',"Ordine",fHeader)
    worksheet.write(f'B1',"Data Scadenza",fHeader)
    worksheet.write(f'C1',"Data Consegna",fHeader)
    worksheet.write(f'D1',"Anno",fHeader)
    worksheet.write(f'E1',"Serie",fHeader)
    worksheet.write(f'F1',"Appendice",fHeader)
    n=2
    for l in listati['Ord']:
        worksheet.write(f'A{n}',l.rif_ordine,fDati)
        worksheet.write_datetime(f'B{n}',l.data_scadenza,fDate)
        if l.data_consegna:
            worksheet.write_datetime(f'C{n}',l.data_consegna,fDate)
        worksheet.write(f'D{n}',l.anno,fDati)
        worksheet.write(f'E{n}',l.serie,fDati)
        worksheet.write(f'F{n}',l.appendice,fDati)
        n += 1

    worksheet = workbook.add_worksheet("Listato Articoli")
    worksheet.hide_gridlines(2)


    worksheet.write(f'A1',"Articolo",fHeader)
    worksheet.write(f'B1',"Variante",fHeader)
    worksheet.write(f'C1',"Quantita-Metraggio",fHeader)
    worksheet.write(f'D1',"UM",fHeader)
    worksheet.write(f'E1',"Oggetti [EA]",fHeader)
    worksheet.write(f'F1',"Settimana",fHeader)
    worksheet.write(f'G1',"Reparto",fHeader)
    n=2
    for l in listati['Art']:
        worksheet.write(f'A{n}',l['articolo'],fDati)
        worksheet.write(f'B{n}',l['variante'],fDati)
        worksheet.write_number(f'C{n}',float(l['totale']),fNumeri)
        worksheet.write(f'D{n}',l['um'],fDati)
        worksheet.write_number(f'E{n}',float(l['oggetti']),fNumeri)
        worksheet.write(f'F{n}',l['settimana'],fDati)
        worksheet.write(f'G{n}',l['reparto'],fDati)
        n += 1

def getTotalizzatori(dtF,dtT):
    tplStats = {}

    # Workorders
    woCreated = WorkOrder.objects.filter(date_created__range = [dtF,dtT])
    woClosed = WorkOrder.objects.filter(date_close__range = [dtF,dtT])
    
    tplStats['noWO']=len(woCreated)
    if len(woCreated)>0: 
        tplStats['rWO']=len(woClosed)/len(woCreated)
    else:
        tplStats['rWO']=0
        
    # Controllo Qualita
    qlta = ControlloQlta.objects.filter(data_inserimento__range = [dtF,dtT] )

    # Tracciabilita
    trcc = Tracciabilita.objects.filter(data_inserimento__range = [dtF,dtT])
     
    #Consegne
    #ordConInTime = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(Q(data_consegna__lte=F('data_scadenza')))
    ordConInTime = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(~Q(appendice='0')) \
    .annotate(
        scadenza_settimana=ExtractWeek('data_scadenza'),
        consegna_settimana=ExtractWeek('data_consegna')) \
    .filter(
        Q(data_consegna__isnull=False), 
        Q(consegna_settimana__lte=F('scadenza_settimana')) 
    )
    #ordConNotInTime = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(data_consegna__gt=F('data_scadenza'))
    ordConNotInTime = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(~Q(appendice='0')) \
    .annotate(
        scadenza_settimana=ExtractWeek('data_scadenza'),
        consegna_settimana=ExtractWeek('data_consegna')) \
    .filter(
        Q(data_consegna__isnull=False), 
        Q(consegna_settimana__gt=F('scadenza_settimana')) 
    )

    ordConNotInTimeWithNote = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(~Q(appendice='0')) \
    .annotate(
        scadenza_settimana=ExtractWeek('data_scadenza'),
        consegna_settimana=ExtractWeek('data_consegna')) \
    .filter(
        Q(data_consegna__isnull=False), 
        Q(consegna_settimana__gt=F('scadenza_settimana')),
        note__isnull=False) \
    .filter(
        Q(note__testo__icontains='manca') | Q(note__testo__icontains='blocca') | Q(note__testo__icontains='oropress') | Q(note__testo__icontains='attesa') | Q(note__testo__icontains='oropress') | Q(note__testo__icontains='annullato')
    ).distinct()

    ordInsRit = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(~Q(appendice='0')).filter(data_consegna__gt=F('data_scadenza')).filter(data_inserimento__gte=F('data_scadenza') - datetime.timedelta(days=1))
    ordInsCon = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato = "CON").filter(~Q(appendice='0')).filter(Q(data_consegna__lte=F('data_scadenza'))).filter(data_inserimento__gte=F('data_scadenza') - datetime.timedelta(days=1))
    media_ritardo = ordConNotInTime.annotate(ritardo=ExpressionWrapper(F('data_consegna') - F('data_scadenza'), output_field=DurationField())).aggregate(media=Avg('ritardo'))['media']

    #production_trend = getProductionTrend(dtF, dtT)
    tplStats['noQlta']=qlta.count() 
    tplStats['noTrcc']=trcc.count()
    tplStats['noArt']=NumeroArticoliConsegnati(dtF, dtT)
    tplStats['noOre']=NumeroOreLavorate(dtF, dtT) 
    tplStats['noOrd']=NumeroOrdiniConsegnati(dtF, dtT)
    tplStats['inTimeOrd']=ordConInTime.count() 
    tplStats['outTimeOrd']=ordConNotInTime.count()
    tplStats['outTimeNote']=ordConNotInTimeWithNote.count()
    tplStats['ordInsRit']=ordInsRit.count()
    tplStats['ordInsCon']=ordInsCon.count()
    tplStats['delayAvg']=media_ritardo
    tplStats['OTD']=tplStats['inTimeOrd'] / tplStats['noOrd'] * 100
    

    return tplStats

def getAree(dtF,dtT):
    tplStats = {}

     # timbratura per ogni area
    tArea = (Timbratura.objects
                    .filter(date__range = [dtF,dtT])
                    .values('location__area')
                    .annotate(time_spent = Sum('duration'))
                    .values('location__area', 'time_spent')
                    .order_by('location__area')
        )

     # Articoli per ogni area
    anag = Anagrafica.objects.filter(articolo=OuterRef('articolo')).values("location__area")
    
    orderList = Ordine.objects.filter(data_scadenza__range = [dtF,dtT], stato="CON").filter(~Q(appendice='0')).values_list('rif_ordine',flat=True)
    nArea = (
            Linea.objects.filter(~Q(annullata=True)).filter(~Q(duplicata=True))
            .filter(rif_ordine__in=orderList)
            .annotate(location = Subquery(anag))
            .values('location')
            .annotate(totale = Sum('qta'))
    )
    combined_data = []
    
    # Processing Areas
    for t_entry in tArea:
        area_name = t_entry['location__area']
        time_spent = t_entry['time_spent']
        combined_entry = {
            'location': area_name,
            'locationT': toHours(time_spent),
            'locationN': 0
        }
        # Find corresponding nArea entry
        for n_entry in nArea:
            if n_entry['location'] == area_name:
                total = n_entry['totale']
                combined_entry['locationN'] = total
        
        combined_data.append(combined_entry)
        

    
    tplStats['tArea']=tArea
    tplStats['Areas']=combined_data

    return tplStats

def getTopKo(dtF,dtT):
    ctr = ControlloQlta.objects.filter(data_inserimento__range=[dtF,dtT])
    topCodice = ctr.filter(data_inserimento__range=[dtF,dtT]).filter(~Q(ko__iregex = r'.*Presente.*'), ~Q(ko__iregex=r'0')  ) \
        .values('codiceProdotto').annotate(totale=Count('ordine')).order_by('-totale')
    topCheck = ctr.filter(data_inserimento__range=[dtF,dtT]).filter(~Q(ko__regex = r'.*Presente.*'), ~Q(ko__regex=r'0') ) \
        .values('check_rif__nome') \
        .annotate(totale=Count('ko')) \
        .order_by('-totale')

    return {'topCodice':topCodice[:10], 'topCheck':topCheck[:10]}

def getListati(dtF,dtT):
    # controlli qualita
    ctr = ControlloQlta.objects.filter(data_inserimento__range=[dtF,dtT])

    # ordini consegnati
    ord = Ordine.objects.filter(data_scadenza__range=[dtF, dtT], stato="CON").filter(~Q(appendice='0'))

    # tutti gli articoli
    ordList = ord.values_list('rif_ordine', flat=True)

    # Query unica per articoli, varianti, totale, oggetti, settimana e reparto
    art = (
        Linea.objects
        .filter(
            rif_ordine__in=ordList,
            data_scadenza__range=[dtF, dtT])
        .filter(
            ~Q(annullata=True),
            ~Q(duplicata=True)
        )
        .annotate(
            um=Subquery(
                Anagrafica.objects.filter(articolo=OuterRef('articolo')).values('um')[:1]
            ),
            reparto=Subquery(
                Anagrafica.objects.filter(articolo=OuterRef('articolo')).values('location__area')[:1]
            ),
            settimana=ExtractWeek('data_scadenza')
        )
        .values('articolo', 'variante', 'um', 'reparto', 'settimana')
        .annotate(
            totale=Sum('qta'),
            oggetti=Count('id')
        )
        .annotate(
            oggetti_final=Case(
                When(um='M', then=F('oggetti')),
                default=F('totale'),
                output_field=FloatField()
            )
        )
        .values(
            'um',
            'articolo',
            'variante',
            'totale',
            'reparto',
            'settimana',
            oggetti=F('oggetti_final'),
         )
    )
    return {'Qlta':ctr,'Ord':ord,'Art':art}

