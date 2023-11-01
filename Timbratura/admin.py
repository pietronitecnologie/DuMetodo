from django.contrib import admin
from .models import Timbratura

@admin.register(Timbratura)
class TimbraturaAdmin(admin.ModelAdmin):
    list_display = ('resource', 'location', 'date')
    list_filter = ('resource', 'location', 'date')
    search_fields = ('resource__name', 'location__name')
