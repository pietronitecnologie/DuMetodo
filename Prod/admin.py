from django.contrib import admin
import os
from django.conf import settings
from django.utils.html import format_html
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
    list_display = ["rif_ordine", "anno", "serie", "appendice", "n_riga", "articolo", "variante", "qta", "prezzo_ea", "evasione_parziale" ,"emessa_bolla","blocca_linea","duplicata", "annullata", "scorporato", "data_inserimento"]
    search_fields =  ["rif_ordine", "anno", "serie", "articolo", "variante"]
    list_editable = ('evasione_parziale',"emessa_bolla", "blocca_linea", "duplicata", "annullata", "scorporato",)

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
    list_display = ["articolo", 'location','prezzo', 'um','tabulato', 'nuovo_articolo']
    search_fields =  ["articolo","tabulato"]
    list_editable = ( 'prezzo', 'location', 'um','tabulato', 'nuovo_articolo')
    list_filter = ('location',)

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

@admin.register(CodiceComponente)
class CodiceComponenteAdmin(ImportExportModelAdmin):
    list_display = ["codice_completo", "descrizione", "um", "prezzo_medio", "fornitore", "attivo", "data_creazione"]
    list_filter = ["attivo", "um", "data_creazione"]
    search_fields =  ["codice", "variante", "descrizione", "fornitore"]
    list_editable = ("attivo",)
    readonly_fields = ("data_creazione", "data_modifica")
    
    def codice_completo(self, obj):
        """Visualizza il codice come codice.variante"""
        if obj.variante:
            return f"{obj.codice}.{obj.variante}"
        return obj.codice
    codice_completo.short_description = "Codice Completo"
    codice_completo.admin_order_field = "codice"
    
    fieldsets = (
        ('Identificazione', {
            'fields': ('codice', 'variante', 'descrizione')
        }),
        ('Dettagli Tecnici', {
            'fields': ('um', 'prezzo_medio', 'fornitore')
        }),
        ('Informazioni Aggiuntive', {
            'fields': ('note', 'attivo'),
        }),
        ('Tracciamento', {
            'fields': ('data_creazione', 'data_modifica'),
            'classes': ('collapse',)
        }),
    )

@admin.register(Inventario)
class InventarioAdmin(ImportExportModelAdmin):
    list_display = ["componente", "articolo_legacy", "variante_legacy", 'qta','data']
    search_fields =  ["componente__codice", "componente__variante", "articolo","variante"]
    list_filter = ["data"]
    
    def articolo_legacy(self, obj):
        """Mostra articolo legacy se presente"""
        return obj.articolo or "-"
    articolo_legacy.short_description = "Articolo (legacy)"
    
    def variante_legacy(self, obj):
        """Mostra variante legacy se presente"""
        return obj.variante or "-"
    variante_legacy.short_description = "Variante (legacy)"

@admin.register(RichiesteMateriali)
class RichiestaMaterialiAdmin(ImportExportModelAdmin):
    list_display = ['data_richiesta',"codice","variante",'data_ricezione', 'numero_richieste', 'mail_inviata_1', 'mail_inviata_2', 'mail_inviata_3', 'materiale_ricevuto', 'reparto','materiale_urgente']
    search_fields =  ["codice","variante", 'data_richiesta','data_ricezione']
    list_editable = ( "codice","variante", 'mail_inviata_1', 'mail_inviata_2', 'mail_inviata_3', 'materiale_ricevuto','reparto', 'materiale_urgente')

@admin.register(SentEmail)
class SentEmailAdmin(ImportExportModelAdmin):
    list_display = ["subject", "to_address", "cc_address", "attachment_link", 'sent_at']
    search_fields =  ["subject", "to_address", "cc_address", 'sent_at']

    def attachment_link(self, obj):
        if not obj.attachment_path:
            return "-"

        normalized = obj.attachment_path.replace('\\', '/')
        marker = '/Metodo/media/'

        if normalized.startswith('/media/'):
            url = normalized
        elif marker in normalized:
            url = '/media/' + normalized.split(marker, 1)[1]
        elif os.path.isabs(obj.attachment_path) and settings.MEDIA_ROOT.replace('\\', '/') in normalized:
            rel = os.path.relpath(obj.attachment_path, settings.MEDIA_ROOT).replace('\\', '/')
            url = f"{settings.MEDIA_URL}{rel}"
        else:
            return obj.attachment_path

        label = obj.attachment_name or 'Allegato'
        return format_html('<a href="{}" target="_blank">{}</a>', url, label)

    attachment_link.short_description = "File"


class MaterialeIngressoInline(admin.TabularInline):
    model = MaterialeIngresso
    extra = 0
    fields = ('codice', 'variante', 'descrizione', 'quantita', 'unita_misura', 'prezzo_unitario', 'data_ingresso', 'verificato', 'note')
    readonly_fields = ('codice', 'variante', 'descrizione', 'quantita', 'unita_misura', 'prezzo_unitario', 'data_ingresso')


@admin.register(DDTIngresso)
class DDTIngressoAdmin(ImportExportModelAdmin):
    list_display = ["numero_ddt", "data_ddt", "fornitore", "data_elaborazione", "elaborato", "utente"]
    list_filter = ["elaborato", "data_elaborazione", "data_ddt", "utente"]
    search_fields = ["numero_ddt", "fornitore", "utente__username"]
    readonly_fields = ("data_elaborazione", "utente", "foto_binaria")
    fields = ("numero_ddt", "data_ddt", "fornitore", "foto_originale", "foto_binaria", "elaborato", "errore_elaborazione", "data_elaborazione", "utente")
    inlines = [MaterialeIngressoInline]
    
    def save_model(self, request, obj, form, change):
        if not change:  # Solo per nuovi oggetti
            obj.utente = request.user
        super().save_model(request, obj, form, change)


@admin.register(MaterialeIngresso)
class MaterialeIngressoAdmin(ImportExportModelAdmin):
    list_display = ["ddt", "codice", "variante", "descrizione", "quantita", "unita_misura", "data_ingresso", "verificato","note"]
    list_filter = ["verificato", "data_ingresso", "unita_misura"]
    search_fields = ["codice", "variante", "descrizione", "ddt__numero_ddt", "ddt__fornitore"]
    list_editable = ("verificato", "note")
    date_hierarchy = "data_ingresso"


class ComponenteDistintaInline(admin.TabularInline):
    model = ComponenteDistinta
    extra = 1
    fields = ('codice_componente', 'variante', 'quantita', 'um', 'posizione', 'note')
    ordering = ['posizione', 'codice_componente']


@admin.register(DistintaBase)
class DistintaBaseAdmin(ImportExportModelAdmin):
    list_display = ["codice_completo", "descrizione", "data_creazione", "data_modifica", "utente_creazione", "attiva"]
    list_filter = ["attiva", "data_creazione", "data_modifica", "utente_creazione"]
    search_fields = ["codice_padre", "variante", "descrizione", "componenti__codice_componente"]
    list_editable = ("attiva",)
    readonly_fields = ("data_creazione", "data_modifica")
    date_hierarchy = "data_creazione"
    inlines = [ComponenteDistintaInline]
    
    def codice_completo(self, obj):
        """Visualizza il codice padre come codice.variante"""
        if obj.variante:
            return f"{obj.codice_padre}.{obj.variante}"
        return obj.codice_padre
    codice_completo.short_description = "Codice Prodotto"
    codice_completo.admin_order_field = "codice_padre"
    
    fieldsets = (
        ('Informazioni Prodotto', {
            'fields': ('codice_padre', 'variante', 'descrizione', 'attiva')
        }),
        ('Tracciamento', {
            'fields': ('utente_creazione', 'utente_modifica', 'data_creazione', 'data_modifica'),
            'classes': ('collapse',)
        }),
        ('Note', {
            'fields': ('note',),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        if not change:  # Solo per nuovi oggetti
            obj.utente_creazione = request.user
        obj.utente_modifica = request.user
        super().save_model(request, obj, form, change)


@admin.register(StoricoScadenza)
class StoricoScadenzaAdmin(ImportExportModelAdmin):
    list_display = ["ordine", "linea", "data_scadenza_precedente", "data_scadenza_nuova", "data_modifica", "utente", "motivo"]
    list_filter = ["data_modifica", "utente"]
    search_fields = ["ordine__rif_ordine", "linea__rif_ordine", "motivo"]
    readonly_fields = ("data_modifica",)
    date_hierarchy = "data_modifica"


@admin.register(DisplayTest)
class DisplayTestAdmin(ImportExportModelAdmin):
    list_display = ["prodotto", "sito", "articolo", "esito", "fw", "lotto", "data", "utente", "data_inserimento"]
    list_filter = ["prodotto", "esito", "data", "utente"]
    search_fields = ["sito", "articolo", "fw", "lotto", "note"]
    readonly_fields = ("data_inserimento", "utente")
    date_hierarchy = "data"
    list_editable = ("esito",)
    
    fieldsets = (
        ('Informazioni Test', {
            'fields': ('prodotto', 'sito', 'articolo', 'esito')
        }),
        ('Dettagli Tecnici', {
            'fields': ('fw', 'lotto', 'data')
        }),
        ('Note e Tracciamento', {
            'fields': ('note', 'utente', 'data_inserimento'),
        }),
    )
    
    def save_model(self, request, obj, form, change):
        if not change:  # Solo per nuovi oggetti
            obj.utente = request.user
        super().save_model(request, obj, form, change)



@admin.register(ComponenteDistinta)
class ComponenteDistintaAdmin(ImportExportModelAdmin):
    list_display = ["distinta", "componente", "codice_legacy", "variante_legacy", "quantita", "um", "posizione"]
    list_filter = ["um", "distinta__codice_padre"]
    search_fields = ["componente__codice", "componente__variante", "codice_componente", "variante", "distinta__codice_padre"]
    list_editable = ("quantita", "um", "posizione")
    ordering = ["distinta", "posizione", "codice_componente"]
    
    def codice_legacy(self, obj):
        """Mostra codice legacy se presente"""
        return obj.codice_componente or "-"
    codice_legacy.short_description = "Codice (legacy)"
    
    def variante_legacy(self, obj):
        """Mostra variante legacy se presente"""
        return obj.variante or "-"
    variante_legacy.short_description = "Variante (legacy)"

