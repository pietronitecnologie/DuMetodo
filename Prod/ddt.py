from http.client import TEMPORARY_REDIRECT
from urllib import response
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery
from collections import OrderedDict
import os
import logging

from Metodo import settings
from .models import *
from .mailing import sendEmail
from django.http import HttpResponse, FileResponse

from Prod import mailing



loggerScheduler = logging.getLogger('schedule')
loggerMetodo = logging.getLogger('metodo')
loggerOrdini = logging.getLogger('ordini')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
def vwDDT(request):
    emailTo = Configuration.objects.get(chiave="EMAIL_FIETECNICO_ADDRESS")
    emailFrom = Configuration.objects.get(chiave="EMAIL_METODO_ADDRESS")
    emailReply = emailFrom

    # Limite di 100 righe per evitare errori POST/GET
    MAX_ROWS = 500
    ddts = DocumentiTrasporto.objects.filter(inviato=False)[:MAX_ROWS]
    total_count = DocumentiTrasporto.objects.filter(inviato=False).count()
    
    ddtFile = []
    if request.POST:
        noDDT = request.POST.get('noDDT', False)
        for d in ddts:
            cfr = f"linea_{d.pk}"
            if request.POST.get(cfr, False):
                 d.no_ddt = noDDT
                 d.data_ddt = datetime.date.today()
                 d.inviato = True 
                 d.save()
                 ddtFile.append(d)

        file_path, filename = generate_file(ddtFile, noDDT)
        sendEmail("File Tecnico","Come da Oggetto",emailFrom.valore, emailTo.valore,emailReply.valore,file_path, filename)
        
        # Redirect per aggiornare la pagina e mostrare i prossimi 100 oggetti
        return redirect('DDT')
        
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Genera File Tecnico',
        'ddts': ddts,
        'total_count': total_count,
        'max_rows': MAX_ROWS,
    }
    return render(request, template_name='Ordini/tplDDT.html', context=context)

def generate_file(ddts, no_ddt):
    # Generate file content
    filename = f"DDT_3649_{datetime.date.today().year}_{no_ddt}.txt"
    content = ""
    testata = "T+R"
    for l in ddts:
        # Format variante
        var = l.variante if l.variante else ''

        # Format qta
        qta = str(l.qta).replace(".0", "").replace(".", ",")

        # Serie
        serie = l.serie.lstrip('0') if l.serie else '-'

        # Ordine
        rif_ordine = l.rif_ordine.lstrip('0') if l.rif_ordine else '-'

        # Appendice
        appendice = l.appendice.lstrip('0') if l.appendice else '-'

        # N_riga
        n_riga = l.n_riga.lstrip('0') if l.n_riga else '-'

        #data
        dataDMY = l.data_ddt.strftime("%d/%m/%Y")
        content += f"{testata}@3649@{dataDMY}@{l.no_ddt}@{l.articolo}@{var}@{qta}@"
        content += f"{l.anno}.{serie}.{rif_ordine}"
        if l.appendice != '0':
            content += f".{appendice}"
        
        content += f".{n_riga},00@1\r\n"
        
        testata = "RIG"

    # Save content to a file
    file_path = os.path.join(settings.MEDIA_DIR+"fileTecnici", filename)  # Change to your desired path
    with open(file_path, 'w') as file:
        file.write(content)

    return (file_path, filename)

@user_passes_test(isGeko)
def vwGeneraBollaDaDDT(request):
    # Solo download nel formato di vwConsegnaSingolo: non invia email e non modifica inviato/no_ddt/data_ddt.
    if request.method != 'POST':
        return redirect('DDT')

    ddts = DocumentiTrasporto.objects.filter(inviato=False)

    gruppi = OrderedDict()
    for d in ddts:
        cfr = f"linea_{d.pk}"
        if request.POST.get(cfr, False):
            chiave_ordine = (d.serie, d.rif_ordine, d.anno, d.appendice)
            gruppi.setdefault(chiave_ordine, []).append(d)

    content = ""
    for (serie, rif_ordine, anno, appendice), righe in gruppi.items():
        content += f"Riferimento |ordine {serie}.{rif_ordine}\r\n"
        for d in righe:
            linea = Linea.objects.filter(
                rif_ordine=d.rif_ordine,
                anno=d.anno,
                appendice=d.appendice,
                serie=d.serie,
                articolo=d.articolo,
                variante=d.variante,
                n_riga=d.n_riga,
            ).first()
            prezzoLinea = linea.prezzo_ea if linea else ""

            try:
                variante = d.variante.replace("_", "")
            except AttributeError:
                variante = d.variante

            if variante == "" or variante == None:
                content += f"{d.articolo}||{int(d.qta)}|PZ|{prezzoLinea}\r\n"
            else:
                content += f"{d.articolo}.{variante}||{int(d.qta)}|PZ|{prezzoLinea}\r\n"

    data = datetime.date.today().strftime("%Y%m%d")
    filename = f"bolla-{data}.txt"

    response = HttpResponse(content, content_type='text/plain')
    response['Content-Disposition'] = 'attachment; filename={0}'.format(filename)
    return response