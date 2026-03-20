from django.db.models.signals import post_save, pre_save, post_delete
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from django.core.serializers.json import DjangoJSONEncoder
from Prod.models import Ordine, Linea
from .models import AuditLog
import json
import threading


# Thread-local storage per salvare lo stato precedente degli oggetti
_thread_locals = threading.local()


def get_object_data(instance, exclude_fields=None):
    """
    Estrae i dati dall'istanza del modello e li converte in un dizionario serializzabile.
    
    Args:
        instance: Istanza del modello Django
        exclude_fields: Lista di campi da escludere (es. campi ManyToMany)
    
    Returns:
        dict: Dizionario con i dati dell'oggetto
    """
    if exclude_fields is None:
        exclude_fields = ['_state']
    
    data = {}
    opts = instance._meta
    
    for field in opts.fields:
        if field.name in exclude_fields:
            continue
        
        try:
            value = getattr(instance, field.name)
            
            # Gestisce i vari tipi di campo
            if hasattr(value, 'pk'):
                # ForeignKey - salva l'ID
                data[field.name] = value.pk
            elif hasattr(value, 'isoformat'):
                # Date/DateTime - converte in stringa ISO
                data[field.name] = value.isoformat()
            else:
                # Altri tipi - converte in stringa se necessario
                data[field.name] = value
        except Exception:
            # Se c'è un errore, salta il campo
            continue
    
    return data


def get_request_meta(instance):
    """
    Tenta di recuperare informazioni sulla richiesta HTTP corrente.
    Questo funziona solo se il middleware appropriato è configurato.
    """
    meta = {
        'ip_address': None,
        'user_agent': None,
        'user': None
    }
    
    # Cerca di ottenere l'utente dalla request se disponibile
    if hasattr(_thread_locals, 'request') and _thread_locals.request:
        request = _thread_locals.request
        meta['ip_address'] = request.META.get('REMOTE_ADDR')
        meta['user_agent'] = request.META.get('HTTP_USER_AGENT', '')[:500]  # Limita la lunghezza
        if hasattr(request, 'user') and request.user.is_authenticated:
            meta['user'] = request.user
    
    return meta


@receiver(pre_save, sender=Ordine)
@receiver(pre_save, sender=Linea)
def save_previous_state(sender, instance, **kwargs):
    """
    Signal pre_save: Salva lo stato precedente dell'oggetto prima della modifica.
    Questo permette di confrontare i valori vecchi e nuovi.
    """
    if instance.pk:
        try:
            # Recupera l'oggetto dal database prima della modifica
            previous = sender.objects.get(pk=instance.pk)
            # Salva lo stato precedente in thread-local storage
            _thread_locals.previous_state = get_object_data(previous)
        except sender.DoesNotExist:
            _thread_locals.previous_state = None
    else:
        _thread_locals.previous_state = None


@receiver(post_save, sender=Ordine)
@receiver(post_save, sender=Linea)
def log_save_action(sender, instance, created, **kwargs):
    """
    Signal post_save: Logga la creazione o modifica dell'oggetto.
    """
    try:
        content_type = ContentType.objects.get_for_model(sender)
        action = 'create' if created else 'update'
        
        # Ottiene i dati attuali
        current_data = get_object_data(instance)
        
        # Prepara il dizionario delle modifiche
        changes = {}
        
        if created:
            # Per le creazioni, salva solo i nuovi dati
            changes = {
                'new': current_data,
                'old': {}
            }
        else:
            # Per le modifiche, confronta con lo stato precedente
            previous_data = getattr(_thread_locals, 'previous_state', {})
            changes = {
                'old': previous_data,
                'new': current_data
            }
        
        # Ottiene informazioni sulla richiesta
        meta = get_request_meta(instance)
        
        # Crea il log
        AuditLog.objects.create(
            content_type=content_type,
            object_id=instance.pk,
            action=action,
            object_repr=str(instance),
            changes=changes,
            user=meta['user'],
            ip_address=meta['ip_address'],
            user_agent=meta['user_agent']
        )
        
        # Pulisce lo stato precedente
        if hasattr(_thread_locals, 'previous_state'):
            delattr(_thread_locals, 'previous_state')
            
    except Exception as e:
        # In caso di errore, non bloccare l'operazione principale
        # Puoi loggare l'errore se necessario
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Errore nel salvataggio dell'audit log: {e}")


@receiver(post_delete, sender=Ordine)
@receiver(post_delete, sender=Linea)
def log_delete_action(sender, instance, **kwargs):
    """
    Signal post_delete: Logga l'eliminazione dell'oggetto.
    """
    try:
        content_type = ContentType.objects.get_for_model(sender)
        
        # Ottiene i dati dell'oggetto eliminato
        deleted_data = get_object_data(instance)
        
        changes = {
            'old': deleted_data,
            'new': {}
        }
        
        # Ottiene informazioni sulla richiesta
        meta = get_request_meta(instance)
        
        # Crea il log
        AuditLog.objects.create(
            content_type=content_type,
            object_id=instance.pk,
            action='delete',
            object_repr=str(instance),
            changes=changes,
            user=meta['user'],
            ip_address=meta['ip_address'],
            user_agent=meta['user_agent']
        )
        
    except Exception as e:
        # In caso di errore, non bloccare l'operazione principale
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Errore nel salvataggio dell'audit log per eliminazione: {e}")


# Funzioni helper per impostare la request nel thread-local storage
# Queste possono essere chiamate da un middleware personalizzato se necessario

def set_current_request(request):
    """Imposta la request corrente nel thread-local storage"""
    _thread_locals.request = request


def clear_current_request():
    """Pulisce la request dal thread-local storage"""
    if hasattr(_thread_locals, 'request'):
        delattr(_thread_locals, 'request')
