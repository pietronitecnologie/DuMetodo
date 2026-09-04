from django.contrib import admin
from .models import *
from import_export.admin import ImportExportModelAdmin

# Register your models here.
@admin.register(gekoSAS_orders)
class gekoSAS_ordersAdmin(ImportExportModelAdmin):
    list_display = ["Ord_num","Per_rif", "Cod_art", "Variante", "Quant", "Cons_date", "Reg_date", "Status"]

@admin.register(ListinoPrezzi)
class gekoSAS_ordersAdmin(ImportExportModelAdmin):
    list_display = ["codice","descrizione", "prezzo", "data_aggiornamento"]
    search_fields =  ["codice","descrizione", "prezzo", "data_aggiornamento"]

@admin.register(ResourcePayrollSettings)
class ResourcePayrollSettingsAdmin(admin.ModelAdmin):
    list_display = ["resource", "hourly_cost", "contracted_hours", "travel_allowance", "hour_bank_balance", "percentuale_oraria"]
    search_fields = ["resource__name", "resource__lastname"]
    list_filter = ["resource"]
