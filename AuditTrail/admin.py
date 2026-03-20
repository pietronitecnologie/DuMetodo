from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from .models import AuditLog
import json


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = [
        'id',
        'timestamp',
        'colored_action',
        'content_type',
        'object_id',
        'object_repr',
        'user',
        'ip_address'
    ]
    list_filter = [
        'action',
        'content_type',
        'timestamp',
        'user'
    ]
    search_fields = [
        'object_repr',
        'user__username',
        'ip_address'
    ]
    readonly_fields = [
        'content_type',
        'object_id',
        'action',
        'timestamp',
        'user',
        'object_repr',
        'formatted_changes',
        'ip_address',
        'user_agent'
    ]
    date_hierarchy = 'timestamp'
    
    fieldsets = (
        ('Informazioni Oggetto', {
            'fields': ('content_type', 'object_id', 'object_repr', 'action')
        }),
        ('Informazioni Temporali', {
            'fields': ('timestamp',)
        }),
        ('Informazioni Utente', {
            'fields': ('user', 'ip_address', 'user_agent')
        }),
        ('Modifiche', {
            'fields': ('formatted_changes',),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        """Disabilita la creazione manuale di log"""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Disabilita la modifica dei log"""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Permette solo agli admin di eliminare i log"""
        return request.user.is_superuser
    
    def colored_action(self, obj):
        """Mostra l'azione con un colore"""
        colors = {
            'create': '#28a745',  # Verde
            'update': '#ffc107',  # Giallo
            'delete': '#dc3545',  # Rosso
        }
        color = colors.get(obj.action, '#6c757d')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_action_display()
        )
    colored_action.short_description = 'Azione'
    colored_action.admin_order_field = 'action'
    
    def formatted_changes(self, obj):
        """Formatta le modifiche in HTML per una visualizzazione migliore"""
        if not obj.changes:
            return "Nessuna modifica registrata"
        
        try:
            changes = obj.changes if isinstance(obj.changes, dict) else json.loads(obj.changes)
            
            html = ['<table style="width: 100%; border-collapse: collapse;">']
            html.append('<tr style="background-color: #f8f9fa;">')
            html.append('<th style="padding: 8px; border: 1px solid #dee2e6; text-align: left;">Campo</th>')
            html.append('<th style="padding: 8px; border: 1px solid #dee2e6; text-align: left;">Valore Precedente</th>')
            html.append('<th style="padding: 8px; border: 1px solid #dee2e6; text-align: left;">Nuovo Valore</th>')
            html.append('</tr>')
            
            old_data = changes.get('old', {})
            new_data = changes.get('new', {})
            
            # Trova tutti i campi modificati
            all_fields = sorted(set(list(old_data.keys()) + list(new_data.keys())))
            
            for field in all_fields:
                old_value = old_data.get(field, '')
                new_value = new_data.get(field, '')
                
                # Evidenzia solo i campi modificati
                if old_value != new_value:
                    html.append('<tr style="background-color: #fff3cd;">')
                else:
                    html.append('<tr>')
                
                html.append(f'<td style="padding: 8px; border: 1px solid #dee2e6;"><strong>{field}</strong></td>')
                html.append(f'<td style="padding: 8px; border: 1px solid #dee2e6;">{old_value}</td>')
                html.append(f'<td style="padding: 8px; border: 1px solid #dee2e6;">{new_value}</td>')
                html.append('</tr>')
            
            html.append('</table>')
            
            return mark_safe(''.join(html))
        
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            return f"Errore nel parsing delle modifiche: {str(e)}"
    
    formatted_changes.short_description = 'Dettaglio Modifiche'
