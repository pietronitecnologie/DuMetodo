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
