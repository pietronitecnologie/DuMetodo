from django.urls import path

from . import views

app_name = "registro"
urlpatterns = [
    path("", views.pagina, name="pagina"),
    path("lavori/", views.lavori_programmati, name="lavori"),
]
