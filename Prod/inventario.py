from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum, Q, Count, OuterRef, Subquery, Max
import os
import datetime
import logging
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

        context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Inventario',
        'dati': dati,
        }

        return render(request, template_name='Inventario/uixListaInventario.html', context=context)

    dati = Inventario.objects.all().order_by('-data')

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Inventario',
        'dati': dati,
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

    item = Inventario(articolo=articolo, variante = variante, qta = qta, data= data)
    item.save()

    dati = Inventario.objects.all().order_by('-data')

    context = {
    'site': 'METODO',
    'app': 'Production',
    'pageTitle':'Inventario',
    'dati': dati,
    }

    return render(request, template_name='Inventario/uixLista.html', context=context)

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
            itm.mail_inviata_1 = False
            itm.mail_inviata_2 = False
            itm.mail_inviata_3 = False
            if urgente == 'on':
                itm.materiale_urgente = True

            if itm.numero_richieste:
                itm.numero_richieste = itm.numero_richieste + 1
            else:
                itm.numero_richieste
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


        dati = RichiesteMateriali.objects.filter(materiale_ricevuto=False, reparto=reparto).order_by("-id")
        
        context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Richiesta Materiale',
        'dati': dati,
        }

        return render(request, template_name='Inventario/uixListaMateriale.html', context=context)


    ricezione  = request.GET.get('ricezione', False)
    mail = request.GET.get('mail', False)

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
        dmgMail = Configuration.objects.get(chiave="EMAIL_MAGAZZINO_DMG").valore
        id = request.GET.get('id', False)
        type = request.GET.get('type', False)

        if id and type:
            itm = RichiesteMateriali.objects.get(id=id)

            if type == "Mancante":
                subject = f"Richiesta Materiale - {itm.codice} {itm.variante}"
                testo =  f"Con la presente si richiede {itm.codice} {itm.variante}. \n Materiale in esaurimento. \n"
                sendEmail(subject,testo,metodoMail,dmgMail,gekoMail)
                itm.mail_inviata_1 = True
                itm.save()

            if type == "Urgente":
                subject = f"Richiesta Materiale Urgente - {itm.codice} {itm.variante}"
                testo =  f"Con la presente si richiede {itm.codice} {itm.variante}. \n Materiale Urgente per commessa. \n"
                sendEmail(subject,testo,metodoMail,dmgMail,gekoMail)
                itm.mail_inviata_2 = True
                itm.save()

            if type == "Sollecito":
                subject = f"Sollecito di richiesta Materiale - {itm.codice} {itm.variante}"
                testo =  f"Con la presente si richiede {itm.codice} {itm.variante}.\n Sollecito Materiale. \n"
                sendEmail(subject,testo,metodoMail,dmgMail,gekoMail)
                itm.mail_inviata_3 = True
                itm.save()

        response = HttpResponse(headers={"HX-Refresh": "true"}) #refresh page on response
        response.write("Mail inviata")
        return response
    else:
        print('No ID') 

    page = request.GET.get('page',"GK01-PLS")
    reparto =Location.objects.get(path__code = page)
    dati = RichiesteMateriali.objects.filter(materiale_ricevuto=False, reparto = reparto).order_by("-id")

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Richiesta Materiale',
        'dati': dati,
    }
    if request.GET.get('uixList', False):
        return render(request, template_name='Inventario/uixListaMateriale.html', context=context)
    else:
        if page == "GK01-PLS": 
            return render(request, template_name='Inventario/tplRichiestaMaterialiPls.html', context=context)
        else:
            return render(request, template_name='Inventario/tplRichiestaMaterialiElett.html', context=context)
