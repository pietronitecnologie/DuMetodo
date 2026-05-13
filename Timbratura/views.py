from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import JsonResponse
from .models import Timbratura
from Plan.models import Location, Resource
from django.contrib.auth.models import User
import pytz
import openpyxl

from datetime import datetime
from django.db.models import Min, Max, F, ExpressionWrapper, fields, Case, When, Value, Subquery, OuterRef, Count, Window
from django.db.models import Q
from django.db.models.functions import RowNumber, Lead

def isGeko(user):
    return user.groups.filter(name='Geko').exists()


def isGekoAdmin(user):
    return user.groups.filter(name='Geko Admin').exists()


def get_current_presence_queryset(path_code=None):
    # Determine current status from the latest timestamp per resource.
    # Important: a backdated timbratura inserted later may have higher id,
    # so we must order by date desc first, then id desc as tie-break.
    qs = Timbratura.objects.annotate(
        row_number=Window(
            expression=RowNumber(),
            partition_by=[F('resource_id')],
            order_by=[F('date').desc(), F('id').desc()],
        )
    ).filter(
        row_number=1,
        duration__isnull=True
    ).exclude(
        location__path__code='GK01-OUT'
    ).select_related('resource', 'location', 'location__path')

    if path_code and path_code not in ('GK01-IN', 'GK01-OUT'):
        qs = qs.filter(location__path__code=path_code)

    if path_code == 'GK01-OUT':
        return Timbratura.objects.none()

    return qs


@user_passes_test(isGeko)
@login_required
def TimbraturaView(request):
    
    location = ''
    path_code = request.GET.get('path', 'GK01-IN')
    
    try:
        instLoc = Location.objects.get(path__code=path_code)
        location = instLoc.area
    except:
        instLoc = Location.objects.get(path__code="GK01-IN")
        location = instLoc.area
        

    tt = get_current_presence_queryset(instLoc.path.code)

    resources = Resource.objects.filter(active=True)
    view_type = request.GET.get('view', 'desktop')
    context = { 'user': request.user, 
                'location':location,
                "site": "Metodo",        
                "app": "TIMBRATURA",
                "tt":tt,
                "resources":resources,
                "is_geko_admin": isGekoAdmin(request.user),
                "view_type":view_type}

    # Se è una richiesta HTMX e richiede un aggiornamento parziale (ha il parametro path)
    if request.headers.get('HX-Request') and request.GET.get('path'):
        if request.GET.get("mode") == "clean":
            return render(request, 'timbratura/timbratura_partial_clean.html', context)    
        return render(request, 'timbratura/timbratura_partial.html', context)
    
    # Altrimenti restituisci la pagina completa (incluse richieste HTMX iniziali senza path)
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
        
        # Ricalcola la lista per l'area da visualizzare usando solo lo stato corrente
        tt = get_current_presence_queryset(reload_location.path.code)
        
        resources = Resource.objects.filter(active=True)
        context = {
            'user': request.user,
            'site': 'Metodo',
            'app': 'TIMBRATURA',
            'location': reload_location,
            'resources': resources,
            'tt': tt,
            'is_geko_admin': isGekoAdmin(request.user),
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


@user_passes_test(isGekoAdmin)
@login_required
def timbratura_diagnostics(request):
    stale_open_qs = Timbratura.objects.annotate(
        next_date=Window(
            expression=Lead('date', default=None),
            partition_by=[F('resource_id')],
            order_by=[F('date').asc(), F('id').asc()],
        )
    ).filter(
        duration__isnull=True
    ).exclude(
        location__path__code='GK01-OUT'
    ).filter(
        next_date__isnull=False
    )

    fixed_count = 0
    if request.method == 'POST' and request.POST.get('action') == 'fix_stale':
        for entry in stale_open_qs.only('id', 'date'):
            if entry.next_date and entry.next_date > entry.date:
                entry.duration = entry.next_date - entry.date
                entry.save(update_fields=['duration'])
                fixed_count += 1

        stale_open_qs = Timbratura.objects.annotate(
            next_date=Window(
                expression=Lead('date', default=None),
                partition_by=[F('resource_id')],
                order_by=[F('date').asc(), F('id').asc()],
            )
        ).filter(
            duration__isnull=True
        ).exclude(
            location__path__code='GK01-OUT'
        ).filter(
            next_date__isnull=False
        )

    stale_open_entries = stale_open_qs.select_related(
        'resource', 'location', 'location__path'
    ).order_by(
        'resource__lastname', 'resource__name', 'date'
    )[:200]

    multiple_open_resources = Timbratura.objects.filter(
        duration__isnull=True
    ).exclude(
        location__path__code='GK01-OUT'
    ).values(
        'resource_id', 'resource__name', 'resource__lastname'
    ).annotate(
        open_count=Count('id')
    ).filter(
        open_count__gt=1
    ).order_by('-open_count', 'resource__lastname')

    latest_presence = get_current_presence_queryset('GK01-IN')

    context = {
        'site': 'Metodo',
        'app': 'TIMBRATURA',
        'pageTitle': 'Diagnostica Timbrature',
        'fixed_count': fixed_count,
        'stale_open_count': stale_open_qs.count(),
        'stale_open_entries': stale_open_entries,
        'multiple_open_resources': multiple_open_resources,
        'current_presence': latest_presence,
    }
    return render(request, 'timbratura/diagnostics.html', context)