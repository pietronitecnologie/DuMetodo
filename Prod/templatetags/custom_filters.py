from django import template
from django.contrib.auth.models import Group
import datetime

#--------------------
register = template.Library() 

@register.filter(name='has_group') 
def has_group(user, group_name):
    return user.groups.filter(name=group_name).exists() 

#--------------------

@register.filter
def percentage(value):
    return '{0:.2%}'.format(value)

#--------------------

@register.filter
def toHours(td):
    if td:
        try:

            time = (td.days * 24) + (td.seconds / 3600)
        except:
            time = td.seconds / 3600
        
        return '{:.2f}'.format( time )
    else:
        return 0
    
@register.filter
def div(value, arg):
    try:
        val = float(value) / float(arg)
        return '{:.2f}'.format( val )
    except (ValueError, ZeroDivisionError):
        return None
    
@register.filter  
def mul(value, arg):
    try:
        val = float(value) * float(arg)
        return '{:.2f}'.format( val )
    except (ValueError):
        return None

@register.filter
def sub(value, arg):
    try:
        val = float(value) - float(arg)
        return '{:.2f}'.format( val )
    except (ValueError):
        return None

@register.filter
def get(mapping, key):
    return mapping.get(key, [])


@register.filter
def lstrip(value):
    return value.strip('0')

@register.filter()
def toInt(value):
    return int(value)

@register.filter(name='calcola_tempo_produzione')
def calcola_tempo_produzione(ordine):
    """
    Calcola il tempo di produzione teorico per un ordine.
    Usa il metodo del modello Ordine.
    """
    try:
        tempo = ordine.tempo_produzione_teorico()
        return f"{tempo:.2f}"
    except Exception as e:
        return f"ERR: {str(e)[:20]}"


@register.filter(name='hours_to_hhmm')
def hours_to_hhmm(hours):
    """
    Converte ore decimali in formato sessagesimale HH:MM
    Esempi:
        1.5 -> "01:30"
        8.75 -> "08:45"
        1.98 -> "01:59" (1 ora e 58.8 minuti, arrotondati a 59)
    """
    if hours is None or hours == 0:
        return "00:00"
    
    try:
        hours_float = float(hours)
        total_minutes = int(round(hours_float * 60))
        h = total_minutes // 60
        m = total_minutes % 60
        return f"{h:02d}:{m:02d}"
    except (ValueError, TypeError):
        return "00:00"


@register.filter(name='timedelta_to_hhmm')
def timedelta_to_hhmm(td):
    """
    Converte un timedelta in formato sessagesimale HH:MM
    """
    if not td:
        return "00:00"
    
    try:
        total_seconds = td.total_seconds()
        total_minutes = int(round(total_seconds / 60))
        hours = total_minutes // 60
        minutes = total_minutes % 60
        return f"{hours:02d}:{minutes:02d}"
    except (AttributeError, TypeError):
        return "00:00"
