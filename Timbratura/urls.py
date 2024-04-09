from django.urls import path
from .views import *

urlpatterns = [
    path('', TimbraturaView, name='timbratura'),
    path('timbratura/create/', create_timbratura, name='timbratura-create'),
    path('upload', upload_file, name='upload'),
]