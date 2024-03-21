from django.urls import path, include
from .views import *

urlpatterns = [
    path('', vwProductionHome, name='ProductionHome'),
    path('TracciaBatteria', vwTracciaBatteria, name="TracciaBatteria"),
    path('ListaBatterie', vwListBatterie, name="ListaBatterie"),
    path('genCode', genCodiceBatteria, name="GeneraCodice"),
    path('print', vwPrint, name="Print"),
    path('wotHandle', wotHandle, name="GestioneWOT"),
]
