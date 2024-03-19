from django.shortcuts import render

# Create your views here.

def redirect(request):
    next = request.GET.get("next") == "REGISTRO"

    return render(request, next+"/")
    
  
def home(request,): 
    context = {
        "site": "Metodo",
        "app": "PERMISSION",
    }
    return render(request, "registration/home.html", context)