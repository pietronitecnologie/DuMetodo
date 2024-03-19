from django.contrib import admin
from .models import Timbratura

@admin.register(Timbratura)
class TimbraturaAdmin(admin.ModelAdmin):
    list_display = ('resource', 'location', 'date_created')
    list_filter = ('resource', 'location', 'date_created')
    search_fields = ('resource__name', 'location__name')
    readonly_fields = ('date_created',)
