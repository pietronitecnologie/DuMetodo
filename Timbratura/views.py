from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test

def isGeko(user):
    return user.groups.filter(name='Geko').exists()


@user_passes_test(isGeko)
@login_required
def timbratura(request):

    context = {
        "site": "Metodo",
        "app": "TIMBRATURA",
    }

    return render(request, "timbratura/timbratura.html", context)