from django.shortcuts import render
from .orders import scSyncOrders
import logging

logger = logging.getLogger(__name__)

def debug(request):
    
    data = scSyncOrders()

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Ordini',
        'action': 'migration',
        'debug': data,
    }

    return render(request, template_name='tplDebug.html', context=context)