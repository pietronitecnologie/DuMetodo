from django.urls import path, include
from .views import *

urlpatterns = [
    path('', vwProductionHome, name='ProductionHome'),
    path('TracciaBatteria', vwTracciaBatteria, name="TracciaBatteria"),
    path('ListaBatterie', vwTracciaBatteria, name="ListaBatterie"),
    path('genCode', genCodiceBatteria, name="GeneraCodice"),
]
