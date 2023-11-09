from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name="index"),
    path('suddivisione', views.suddivisione, name="suddivisione"),
    path('tools/consegne', views.toolsConsegne, name="toolsConsegne"),
    path('statistiche', views.statistiche,name="statistiche"),
    path('produzione', views.produzione,name="produzione"),
    path('commessa', views.commessa,name="commessa")
]