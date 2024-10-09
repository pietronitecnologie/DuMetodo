from django.urls import path

from . import views
from . import allocazione

urlpatterns = [
    path('', views.index, name="index"),
    path('table', views.tables, name="tables"),
    path('modal', views.modal, name="modal"),
    path('wo/list', views.woList, name="woList"),
    path('wo/schedule', views.woSchedule, name="woSchedule"),
    path('task', views.tasksOperations, name="taskOperation"),
    path('develop', views.develop, name = "develop"),
    path('asset', views.assetMain, name="asset"),
    path('gestionePostazioni', allocazione.vwGestionePostazioni, name="gestionePostazioni"),
    
]