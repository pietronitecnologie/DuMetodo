from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.http import JsonResponse
from .models import Timbratura
from Plan.models import Location, Resource
from django.contrib.auth.models import User
import pytz

from datetime import datetime
from django.db.models import Min, Max, F, ExpressionWrapper, fields, Case, When, Value, Subquery, OuterRef
from django.db.models import Q

def isGeko(user):
    return user.groups.filter(name='Geko').exists()


@user_passes_test(isGeko)
@login_required
def TimbraturaView(request):
    
    location = ''
    try:
        location = Location.objects.get(path__code = request.GET.get('path')).area
        instLoc = Location.objects.get(path__code = request.GET.get('path'))
        
    except:
        location = Location.objects.get(path__code = "GK01-IN").area
        instLoc = Location.objects.get(path__code = "GK01-IN")
        

    if instLoc.path.code == "GK01-IN":
        tt = Timbratura.objects.filter(duration__isnull=True ).filter(~Q(location__path__code = "GK01-OUT" ))
    else:
        tt = Timbratura.objects.filter(location = instLoc).filter(duration__isnull=True )

    resources = Resource.objects.all()
    context = { 'user': request.user, 
                'location':location,
                "site": "Metodo",        
                "app": "TIMBRATURA",
                "tt":tt,
                "resources":resources}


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

        tt = Timbratura.objects.filter(location = l).filter(duration__isnull=True )
        context = { 'user': request.user, 
                "site": "Metodo",        
                "app": "TIMBRATURA",
                "tt":tt,
                'view':"reply",
                'status':'sucess'}
        
        return render(request, 'timbratura/timbratura_form_clean.html', context)

    return JsonResponse({'message': 'Invalid request.'})
    
