from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from .forms import TimbraturaForm  # You'll need to create this form
from django.http import JsonResponse
from .models import Timbratura
from django.contrib.auth.models import User

def isGeko(user):
    return user.groups.filter(name='Geko').exists()


@user_passes_test(isGeko)
@login_required
def TimbraturaView(request):

    resource = User.objects.get(username = request.user)
    initial_data = {
    'resource': resource}
    form = TimbraturaForm(initial=initial_data)
    form.fields['resource'].widget.attrs['readonly'] = True 

    context = {'form': form, 
                'user': request.user,       
                'resource': resource,
                "site": "Metodo",        
                "app": "TIMBRATURA",}
    
    return render(request, 'timbratura/timbratura_form.html', context)

@user_passes_test(isGeko)
@login_required   
def create_timbratura(request):
    print('in')
    if request.method == "POST":
        form = TimbraturaForm(request.POST)
        print(form)
        if form.is_valid():
            timbratura = form.save()
            return JsonResponse({'message': 'Timbratura created successfully!'})
    return JsonResponse({'message': 'Invalid request.'}, status_code=400)