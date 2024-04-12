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