from django.db import models
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils.translation import gettext_lazy as _
import json


ACTION_CHOICES = (
    ('create', 'Create'),
    ('update', 'Update'),
    ('delete', 'Delete'),
)


class AuditLog(models.Model):
    """
    Modello per tracciare le modifiche agli oggetti Ordine e Linea.
    Utilizza GenericForeignKey per supportare diversi tipi di modelli.
    """
    # Riferimento generico all'oggetto modificato
    content_type = models.ForeignKey(
        ContentType, 
        on_delete=models.CASCADE,
        verbose_name=_("Tipo di Modello")
    )
    object_id = models.PositiveIntegerField(_("ID Oggetto"))
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Dettagli dell'azione
    action = models.CharField(
        _("Azione"), 
        max_length=10, 
        choices=ACTION_CHOICES
    )
    timestamp = models.DateTimeField(
        _("Data e Ora"), 
        auto_now_add=True,
        db_index=True
    )
    user = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        verbose_name=_("Utente"),
        related_name='audit_logs'
    )
    
    # Dati dell'oggetto
    object_repr = models.CharField(
        _("Rappresentazione Oggetto"), 
        max_length=200,
        help_text=_("Rappresentazione testuale dell'oggetto al momento della modifica")
    )
    
    # Dati prima e dopo la modifica (JSON)
    changes = models.JSONField(
        _("Modifiche"),
        null=True,
        blank=True,
        help_text=_("Dati prima e dopo la modifica in formato JSON")
    )
    
    # Metadati aggiuntivi
    ip_address = models.GenericIPAddressField(
        _("Indirizzo IP"),
        null=True,
        blank=True
    )
    user_agent = models.TextField(
        _("User Agent"),
        null=True,
        blank=True
    )
    
    class Meta:
        verbose_name = _("Audit Log")
        verbose_name_plural = _("Audit Logs")
        ordering = ['-timestamp']
        db_table = 'AuditTrail_auditlog'  # Con maiuscole se la tabella esiste così
        indexes = [
            models.Index(fields=['content_type', 'object_id']),
            models.Index(fields=['timestamp']),
            models.Index(fields=['user']),
            models.Index(fields=['action']),
        ]
    
    def __str__(self):
        return f"{self.get_action_display()} - {self.content_type} #{self.object_id} - {self.timestamp}"
    
    def get_changes_display(self):
        """Ritorna una rappresentazione leggibile delle modifiche"""
        if not self.changes:
            return "Nessuna modifica registrata"
        
        try:
            changes = self.changes if isinstance(self.changes, dict) else json.loads(self.changes)
            output = []
            
            if 'old' in changes and 'new' in changes:
                old_data = changes['old']
                new_data = changes['new']
                
                # Trova i campi modificati
                all_fields = set(list(old_data.keys()) + list(new_data.keys()))
                
                for field in sorted(all_fields):
                    old_value = old_data.get(field, '')
                    new_value = new_data.get(field, '')
                    
                    if old_value != new_value:
                        output.append(f"{field}: '{old_value}' → '{new_value}'")
            
            return '\n'.join(output) if output else "Nessuna modifica nei campi tracciati"
        except (json.JSONDecodeError, KeyError, TypeError):
            return "Errore nel parsing delle modifiche"
