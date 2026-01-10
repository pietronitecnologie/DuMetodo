from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import JsonResponse
from .models import Timbratura
from Plan.models import Location, Resource
from django.contrib.auth.models import User
import pytz
import openpyxl

from datetime import datetime
from django.db.models import Min, Max, F, ExpressionWrapper, fields, Case, When, Value, Subquery, OuterRef
from django.db.models import Q

def isGeko(user):
    return user.groups.filter(name='Geko').exists()


@user_passes_test(isGeko)
@login_required
def TimbraturaView(request):
    
    location = ''
    path_code = request.GET.get('path', 'GK01-IN')
    print(f"DEBUG: path_code={path_code}, HX-Request={request.headers.get('HX-Request')}")
    
    try:
        instLoc = Location.objects.get(path__code=path_code)
        location = instLoc.area
        print(f"DEBUG: location={location}")
    except:
        instLoc = Location.objects.get(path__code="GK01-IN")
        location = instLoc.area
        print(f"DEBUG: fallback location={location}")
        

    if instLoc.path.code == "GK01-IN":
        # Mostra tutte le risorse presenti in qualsiasi zona tranne uscita
        tt = Timbratura.objects.filter(
            duration__isnull=True
        ).exclude(
            location__path__code="GK01-OUT"
        )
    elif not instLoc.path.code == "GK01-OUT":
        tt = Timbratura.objects.filter(location = instLoc).filter(duration__isnull=True )
    else:
        tt= []

    resources = Resource.objects.filter(active=True)
    view_type = request.GET.get('view', 'desktop')
    context = { 'user': request.user, 
                'location':location,
                "site": "Metodo",        
                "app": "TIMBRATURA",
                "tt":tt,
                "resources":resources,
                "view_type":view_type}

    # Se è una richiesta HTMX e richiede un aggiornamento parziale (ha il parametro path)
    if request.headers.get('HX-Request') and request.GET.get('path'):
        print(f"DEBUG: Returning partial template, mode={request.GET.get('mode')}")
        if request.GET.get("mode") == "clean":
            return render(request, 'timbratura/timbratura_partial_clean.html', context)    
        return render(request, 'timbratura/timbratura_partial.html', context)
    
    # Altrimenti restituisci la pagina completa (incluse richieste HTMX iniziali senza path)
    print(f"DEBUG: Returning full template, mode={request.GET.get('mode')}")
    if request.GET.get("mode") == "clean":
        return render(request, 'timbratura/timbratura_form_clean.html', context)    

    return render(request, 'timbratura/timbratura_form.html', context)

@user_passes_test(isGeko)
@login_required   
def create_timbratura(request):
    if request.method == "POST":
        try:
            l = Location.objects.get(area = request.POST.get('location'))
        except Location.DoesNotExist:
            return JsonResponse({'message': 'Invalid Location.'})

        try:
            r = Resource.objects.get(id = request.POST.get('resource'))
        except Resource.DoesNotExist:
            return JsonResponse({'message': 'Invalid Resource.'})
        
        tzRome = pytz.timezone("Europe/Rome")
        it = Timbratura(location=l, resource = r, date = datetime.now(tzRome))
        it.save()

        # Ottieni la lista aggiornata delle persone presenti
        if l.path.code == "GK01-IN":
            tt = Timbratura.objects.filter(
                duration__isnull=True
            ).exclude(
                location__path__code="GK01-OUT"
            )
        elif not l.path.code == "GK01-OUT":
            tt = Timbratura.objects.filter(location = l).filter(duration__isnull=True )
        else:
            tt = []
        
        # Determina quale location usare per il reload
        reload_path = request.POST.get('reload_path')
        if reload_path:
            # Caso: pulsante "Timbra Uscita" - usa l'area specificata
            try:
                reload_location = Location.objects.get(path__code=reload_path)
            except Location.DoesNotExist:
                reload_location = l
        else:
            # Caso: form submit - usa la location della timbratura appena creata
            reload_location = l
        
        # Ricalcola la lista per l'area da visualizzare
        if reload_location.path.code == "GK01-IN":
            tt = Timbratura.objects.filter(
                duration__isnull=True
            ).exclude(
                location__path__code="GK01-OUT"
            )
        elif not reload_location.path.code == "GK01-OUT":
            tt = Timbratura.objects.filter(location=reload_location).filter(duration__isnull=True)
        else:
            tt = []
        
        resources = Resource.objects.filter(active=True)
        context = {
            'user': request.user,
            'site': 'Metodo',
            'app': 'TIMBRATURA',
            'location': reload_location,
            'resources': resources,
            'tt': tt
        }
        
        # Se è la versione clean, aggiungi view_type e restituisci partial clean
        if request.POST.get('mode') == 'clean':
            context['view_type'] = request.POST.get('view', 'desktop')
            return render(request, 'timbratura/timbratura_partial_clean.html', context)
        
        return render(request, 'timbratura/timbratura_partial.html', context)

    return JsonResponse({'message': 'Invalid request.'})
    
def upload_file(request):
    if request.method == 'POST' and request.FILES['myfile']:
        myfile = request.FILES['myfile']
        # Parse the Excel file
        workbook = openpyxl.load_workbook(myfile)
        sheet = workbook.active

        # Assuming the first row contains headers
        headers = [sheet.cell(row=1, column=col).value for col in range(1, sheet.max_column + 1)]

        # Assuming your model fields match the headers exactly
        for row_idx in range(2, sheet.max_row + 1):
            row_data = [sheet.cell(row=row_idx, column=col).value for col in range(1, sheet.max_column + 1)]
            # Create an instance of your model and save it
            d = dict(zip(headers, row_data))
            print(d)
            r = Resource.objects.get(id = d['resource'])
            l = Location.objects.get(id = d['location'])
            try:
                instance= Timbratura(id=d['id'], resource = r, location = l, date_created=d['date_created'],date=d['date'], duration = d['duration'] )
                instance.save()
            except:
                pass

    return render(request, 'timbratura/upload.html')