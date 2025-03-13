from django.urls import path
from . import views

urlpatterns = [

    path('', views.index, name="index"),
    path("SaveAll", views.saveAll, name="saveAll"),
    path("RemoveLast", views.removeLast, name="saveAll"),
    path('Consultazione', views.consultazione, name="consultazione"),
    path('ConsultazioneOper', views.consultazione, name="consultazione operatore"),
    path('SAP', views.SAP, name="SAP"),
    path('importaSAP', views.SAPImport, name="Import_Excel_pandas"), 
    path('Clean', views.delete_everything, name="Rimuobi Ordini"),
    path("order", views.getOrder, name="order"),

    path("controlloOre", views.controlloOre, name="Controllo Ore"),
    path("test", views.test, name="test"),
    path("orderOperation", views.getOrderOperation, name="orderOperation"),
]

