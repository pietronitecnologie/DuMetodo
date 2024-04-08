from django.urls import path, include
from .views import *
from .traccia import *
from .orders import *
from .migrateDb import *
from .mailbox import *
from .debug import *

urlpatterns = [
    path('', vwProductionHome, name='ProductionHome'),
    path('TracciaBatteria', vwTracciaBatteria, name="TracciaBatteria"),
    path('ListaBatterie', vwListBatterie, name="ListaBatterie"),
    path('ListaCavi', vwListCavi, name="ListaCavi"),
    path('genCode', genCodiceBatteria, name="GeneraCodice"),
    path('print', vwPrint, name="Print"),
    path('wotHandle', wotHandle, name="GestioneWOT"),
    path('vwListaOrdini', vwListaOrdini, name="ListaOrdini"),
    path('vwOrdine', vwOrdine, name="ModalOrdine"),
    path('setOrdine', setOrdine,  name="SettaOrdine"),
    path('creaTraccia', vwCreaTraccia, name="CreaTraccia"),
    path('listaTracce', vwListaTracce, name="ListaTracce"),
    path('tracciaQualita', vwControlloQlta, name="TracciaQualita"),
    path('listaQualita', vwListaQlta, name="ListaQualita"),
    path('debug', debug, name="debug"),
    path('loadOrders', vwloadOrders, name="CaricaOrdini"),
    path('insertTracciaCavi', insertTracciaCavi, name="InserisciCavo"),
    path('vwMailOrdini/', vwMailOrdini, name="MailOrdini"),
    path('vwMailOrdiniDetail/<int:pk>/', vwMailOrdiniDetail, name="MailDetail"),
]