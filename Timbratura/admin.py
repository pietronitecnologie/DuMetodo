from django.contrib import admin
from .models import Timbratura

from import_export import resources
from import_export.admin import ExportMixin
from import_export.admin import ImportExportModelAdmin


@admin.register(Timbratura)
class TimbraturaAdmin(ImportExportModelAdmin):
    list_display = ('resource', 'location', 'date', 'duration')
    list_filter = ('resource', 'location', 'date')
    search_fields = ('resource__name', 'location__name')
    readonly_fields = ('date_created',)
