from django.urls import path

from . import views

app_name = "committenti"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("nuovo/", views.modifica, name="nuovo"),
    path("<int:pk>/", views.modifica, name="modifica"),
    path("<int:pk>/impostazioni/", views.impostazioni, name="impostazioni"),
    path("<int:pk>/funzioni/", views.funzioni, name="funzioni"),
    path("scegli/", views.scegli, name="scegli"),
    path("<int:pk>/apri/", views.apri, name="apri"),
]
