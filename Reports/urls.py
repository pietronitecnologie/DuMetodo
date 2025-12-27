from django.urls import path
from . import views
from . import dashboard
from . import produzione

urlpatterns = [
    path('', views.index, name="index"),
    path('main', views.index, name="main"),
    path('suddivisione', views.suddivisione, name="suddivisione"),
    path('tools/consegne', views.toolsConsegne, name="toolsConsegne"),
    path('statistiche', views.statistiche,name="statistiche"),
    path('produzione', views.produzione,name="produzione"),
    path('ricerca', views.ricerca,name="ricerca"),
    path('timbrature', views.timbrature, name="timbrature"),
    path('uxTotalizzatori', dashboard.vwTotalizzatori, name="totalizzatori"),
    path('uxAree', dashboard.vwAree, name="Aree"),
    path('produzione/listaOrdini', produzione.vwProduzione, name="ReportProduzione"),
    path('produzione/controlloPrezzi', produzione.vwControlloPrezzi, name="ControlloPrezzi"),
    path('produzione/controlloPrezziOrdiniInseriti', produzione.vwControlloPrezziOrdiniInseriti, name="ControlloPrezziOrdiniInseriti"),
    path('produzione/pianificazione', produzione.vwPianificazione, name="Pianificazione"),
    path('produzione/anagrafica', produzione.vwAnagrafica, name="Anagrafica"),
    path('produzione/storicoPrezziArticolo', produzione.vwStoricoPrezziArticolo, name="StoricoPrezziArticolo"),
    path('produzione/analisiDDT', produzione.vwAnalisiDDT, name="AnalisiDDT"),
]