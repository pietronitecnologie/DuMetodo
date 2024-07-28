from django.shortcuts import render

# Create your views here.

def home(request,): 
    context = {
        "site": "Metodo",
        "app": "PERMISSION",
    }
    return render(request, "registration/home.html", context)