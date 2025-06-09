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

@admin.register(FileOrdini)
class FileOrdiniAdmin(ImportExportModelAdmin):
    list_display = ["rif_ordine", "anno", "serie", "appendice", "file"]
    list_editable = ("anno", "serie", "appendice")
    search_fields =  ["rif_ordine", "anno", "serie", "appendice"]

    
@admin.register(Linea)
class LineaAdmin(ImportExportModelAdmin):
    list_display = ["rif_ordine", "anno", "serie", "appendice", "n_riga", "articolo", "variante", "qta", "prezzo_ea", "evasione_parziale" ,"emessa_bolla","blocca_linea","duplicata", "annullata", "data_inserimento"]
    search_fields =  ["rif_ordine", "anno", "serie", "articolo", "variante"]
    list_editable = ('evasione_parziale',"emessa_bolla", "blocca_linea", "duplicata", "annullata",)

@admin.register(Ordine)
class OrdineAdmin(ImportExportModelAdmin):
    list_display = ["rif_ordine", "serie", "appendice", "data_inserimento", "data_scadenza", "data_consegna", "anno"]
    search_fields =  ["rif_ordine", "data_scadenza", "serie", "appendice"]

@admin.register(Configuration)
class ConfigurationAdmin(ImportExportModelAdmin):
    list_display = ["chiave", "valore"]

@admin.register(WorkOrderTraccia)
class WOTracciaAdmin(ImportExportModelAdmin):
    list_display = ["traccia", "stato"]

@admin.register(ControlloQlta)
class ControlloQltaAdmin(ImportExportModelAdmin):
    list_display = ['ordine', 'codiceProdotto', 'check_rif', 'data_inserimento', 'campione','ko']
    list_editable = ('codiceProdotto', 'check_rif','campione','ko')

@admin.register(ProcessedEmail)
class ProcessedEmailAdmin(ImportExportModelAdmin):
    list_display = ["message_id", 'subject', "data_inserimento"]
    search_fields =  ["subject"]

@admin.register(Email)
class EmailAdmin(ImportExportModelAdmin):
    list_display = ["message_id", 'subject']

@admin.register(Anagrafica)
class AnagraficaAdmin(ImportExportModelAdmin):
    list_display = ["articolo", 'location','prezzo', 'um','risorsa_1','risorsa_2','risorsa_3']
    search_fields =  ["articolo"]
    list_editable = ( 'prezzo', 'location', 'um','risorsa_1','risorsa_2','risorsa_3')
    


@admin.register(Test)
class TestAdmin(ImportExportModelAdmin):
    list_display = ["nome", 'descrizione','tipo']

@admin.register(Check)
class CheckAdmin(ImportExportModelAdmin):
    list_display = ["nome", 'descrizione', "id"]
    readonly_fields = ('id',)

@admin.register(Reclami)
class ReclamiAdmin(ImportExportModelAdmin):
    list_display = ["ordine", 'articolo', "codice", "reparto"]


@admin.register(DocumentiTrasporto)
class DocumentiTrasportoAdmin(ImportExportModelAdmin):
    list_display = ['no_ddt', 'data_ddt', "rif_ordine", 'serie','appendice', 'anno', 'articolo', 'variante', 'qta', 'inviato']
    search_fields =  ['no_ddt', 'data_ddt', "rif_ordine", 'serie','appendice', 'anno', 'articolo', 'variante',]
    list_editable = ( 'inviato', )

@admin.register(Errori)
class ErroriAdmin(ImportExportModelAdmin):
    list_display = ["name","rif_ordine", 'serie','appendice', 'anno', 'testo', 'accettato']
    search_fields =  ["name","rif_ordine", 'serie','appendice', 'anno', 'testo']
    list_editable = ( 'accettato',)

@admin.register(Inventario)
class InventarioAdmin(ImportExportModelAdmin):
    list_display = ["articolo","variante", 'qta','data']
    search_fields =  ["articolo","variante", 'qta','data']

@admin.register(RichiesteMateriali)
class RichiestaMaterialiAdmin(ImportExportModelAdmin):
    list_display = ['data_richiesta',"codice","variante",'data_ricezione', 'numero_richieste', 'mail_inviata_1', 'mail_inviata_2', 'mail_inviata_3', 'materiale_ricevuto', 'reparto','materiale_urgente']
    search_fields =  ["codice","variante", 'data_richiesta','data_ricezione']
    list_editable = ( "codice","variante", 'mail_inviata_1', 'mail_inviata_2', 'mail_inviata_3', 'materiale_ricevuto','reparto', 'materiale_urgente')

@admin.register(SentEmail)
class SentEmailAdmin(ImportExportModelAdmin):
    list_display = ["subject","to_address", 'sent_at']
    search_fields =  ["subject","to_address", 'sent_at']