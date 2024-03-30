from django.contrib import admin
from .models import *

from import_export import resources
from import_export.admin import ExportMixin
from import_export.admin import ImportExportModelAdmin

@admin.register(Tracciabilita)
class TracciabilitaAdmin(ImportExportModelAdmin):
    list_display = ["stored_item","rif_ordine", "data_inserimento", "data", "chiave", "valore", "location", "asset"]


@admin.register(Stored_Item)
class SotoredItemAdmin(ImportExportModelAdmin):
    list_display = ['codice', "linea"]

    
@admin.register(Note)
class NoteAdmin(ImportExportModelAdmin):
    list_display = ["testo", "data", "user"]
                    
                    
@admin.register(File)
class FileAdmin(ImportExportModelAdmin):
    list_display = ["nome", "file"]

    
@admin.register(Linea)
class LineaAdmin(ImportExportModelAdmin):
    list_display = ["articolo", "qta", "prezzo_ea"]

@admin.register(Ordine)
class OrdineAdmin(ImportExportModelAdmin):
    list_display = ["rif_ordine", "data_inserimento", "data_consegna", "anno"]

@admin.register(Configuration)
class ConfigurationAdmin(ImportExportModelAdmin):
    list_display = ["chiave", "valore"]

@admin.register(WorkOrderTraccia)
class WOTracciaAdmin(ImportExportModelAdmin):
    list_display = ["traccia", "stato"]


@admin.register(ExtraFields)
class ExtraFieldsAdmin(ImportExportModelAdmin):
    list_display = ["variante", "magazzino", "cliente", "serie"]

@admin.register(ControlloQlta)
class ControlloQltaAdmin(ImportExportModelAdmin):
    list_display = ['ordine', 'data_inserimento', 'campione','ko']