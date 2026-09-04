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
    path('timbrature/bustepaga', views.vwBustePaga, name="bustepaga"),
    path('timbrature/bustepaga/timbrature', views.vwBustePagaTimbratura, name="bustepaga_timbratura"),
    path('uxTotalizzatori', dashboard.vwTotalizzatori, name="totalizzatori"),
    path('uxAree', dashboard.vwAree, name="Aree"),
    path('produzione/controlloPrezzi', produzione.vwControlloPrezzi, name="ControlloPrezzi"),
    path('produzione/controlloPrezziOrdiniInseriti', produzione.vwControlloPrezziOrdiniInseriti, name="ControlloPrezziOrdiniInseriti"),
    path('produzione/anagrafica', produzione.vwAnagrafica, name="Anagrafica"),
    path('produzione/storicoPrezziArticolo', produzione.vwStoricoPrezziArticolo, name="StoricoPrezziArticolo"),
    path('produzione/analisiDDT', produzione.vwAnalisiDDT, name="AnalisiDDT"),
    path('produzione/lineeOrdine', produzione.vwLineeOrdine, name="LineeOrdine"),
    path('produzione/analisiProduttivita', produzione.vwAnalisiProduttivita, name="AnalisiProduttivita"),
    path('produzione/analisiProduttivita/giornaliero', produzione.vwAnalisiProduttivitaGiornaliero, name="AnalisiProduttivitaGiornaliero"),
    path('produzione/materialeReparto', produzione.vwAnalisiMateriale, name="AnalisiMateriale"),
    path('produzione/datiFatturazione', produzione.vwDatiFatturazione, name="DatiFatturazione"),
    path('produzione/datiFatturazione/exportTimbrature', produzione.exportTimbratureFatturazione, name="ExportTimbratureFatturazione"),
    path('produzione/datiFatturazione/exportOrdini', produzione.exportOrdiniFatturazione, name="ExportOrdiniFatturazione"),
    path('produzione/datiFatturazione/exportLineeScorporate', produzione.exportLineeScorporateFatturazione, name="ExportLineeScorporateFatturazione"),
]