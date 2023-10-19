from django.shortcuts import render

# Create your views here.

def redirect(request):
    next = request.GET.get("next") == "REGISTRO"

    return render(request, next+"/")
    
  
