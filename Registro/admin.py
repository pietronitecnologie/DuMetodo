from django.contrib import admin
from .models import *
from import_export.admin import ImportExportModelAdmin

# Register your models here.


class OrdiniAdmin(ImportExportModelAdmin):
    list_display = ('numero', 'confirmation_ref', 'referencedate', 'notification', 'location')
    search_fields = ('numero', 'confirmation_ref', 'referencedate', 'notification', 'location')
    list_per_page = 25


class RegistrazioniAdmin(ImportExportModelAdmin):
    list_display = ('confirmation_ref', 'workorder_ref', 'operatore', 'data_registrazione')
    search_fields = ('operatore__nome', 'confirmation_ref', 'workorder_ref__numero',)
    list_per_page = 25

class DitteAdmin(ImportExportModelAdmin):
    list_display = ('nome', 'codiceSAP', 'vendor',)
    list_per_page = 25

class QualificheAdmin(ImportExportModelAdmin):
    list_display = ('qualifica', 'codiceSAP')
    list_per_page = 25

class OperatoriAdmin(ImportExportModelAdmin):
    list_display = ('nome', 'Cognome', 'ditta', 'qualifica', 'codice')
    search_fields = ('nome', 'Cognome', 'ditta__nome', 'qualifica', 'codice')
    list_per_page = 25
    list_filter = ['nome','Cognome','ditta','codice','qualifica']

#admin:LXAdmin@2023
admin.site.register(ditte, DitteAdmin)
admin.site.register(qualifiche,QualificheAdmin)
admin.site.register(registrazioni,RegistrazioniAdmin)
admin.site.register(registrazioniTemp, RegistrazioniAdmin)
admin.site.register(operatori, OperatoriAdmin)
admin.site.register(ordini, OrdiniAdmin)
