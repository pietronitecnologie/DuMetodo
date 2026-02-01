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
    """Calcola il tempo di produzione teorico per un ordine"""
    from Prod.models import Configuration, Linea
    from django.db.models import Q
    
    try:
        # Recupera PREZZO_RESA_ORARIA
        resa = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
        prezzo_resa = float(resa.valore.replace(",", "."))
        
        if prezzo_resa == 0:
            return "0.00"
        
        # Recupera le linee dell'ordine
        linee = Linea.objects.filter(
            rif_ordine=ordine.rif_ordine,
            anno=ordine.anno,
            serie=ordine.serie,
            appendice=ordine.appendice
        ).exclude(annullata=True).exclude(duplicata=True)
        
        totale_prezzo = 0
        for linea in linee:
            if linea.prezzo_ea:
                try:
                    prezzo_str = str(linea.prezzo_ea).replace(",", ".").strip()
                    if prezzo_str:
                        prezzo = float(prezzo_str)
                        totale_prezzo += linea.qta * prezzo
                except (ValueError, AttributeError):
                    pass
        
        if totale_prezzo > 0:
            tempo_ore = totale_prezzo / prezzo_resa
            return f"{tempo_ore:.2f}"
        return "0.00"
        
    except Exception as e:
        return f"ERR: {str(e)[:20]}"
