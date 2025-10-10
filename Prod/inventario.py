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

     #DOWNLOAD REPORT
    if request.GET.get("export"):
        export = request.GET.get("export")
        # create the HttpResponse object ...
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = "attachment; filename=Inventario.xlsx"
        
        wb = xlsxwriter.Workbook(response, {'in_memory': True, 'remove_timezone': True})
        ws = wb.add_worksheet()

        if export == '1':
            articoli = Inventario.objects.values('articolo', 'variante').annotate(tot=Sum('qta'))
        else:
            articoli = Inventario.objects.values('articolo','variante', 'qta', 'data')

        row = 1
        ws.write(0,0,"Articolo")
        ws.write(0,1,"Variante")
        ws.write(0,2,"Quantita")
        if export =="2":
            ws.write(0,3,"Data")

        for instance in articoli:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            try:
                ws.write(row,0,instance['articolo'])
            except:
                pass
            try:
                ws.write(row,1,instance['variante'])
            except:
                pass
            try:
                if export == '1':
                    ws.write(row,2,instance['tot'])
                else:
                    ws.write(row,2,instance['qta'])
            except:
                pass
            if export =="2":
                try:
                    ws.write(row,3,instance['data'],format2)
                except:
                    pass
                
            row = row +1

        
        wb.close()
        return response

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
        ws.write(0,2,"Data Richiesta")
        ws.write(0,3,"Numero Richieste")
        ws.write(0,4,"Materiale Urgente")
        ws.write(0,5,"Mail Mancante")
        ws.write(0,6,"Mail Urgente")
        ws.write(0,7,"Mail Sollecito")

        for instance in dati:
            format2 = wb.add_format({'num_format': 'dd/mm/yyyy'})
            ws.write(row,0,instance.codice or '')
            ws.write(row,1,instance.variante or '')
            ws.write(row,2,instance.data_richiesta, format2)
            ws.write(row,3,instance.numero_richieste or 0)
            ws.write(row,4,"Sì" if instance.materiale_urgente else "No")
            ws.write(row,5,"Sì" if instance.mail_inviata_1 else "No")
            ws.write(row,6,"Sì" if instance.mail_inviata_2 else "No")
            ws.write(row,7,"Sì" if instance.mail_inviata_3 else "No")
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
