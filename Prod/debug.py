from django.shortcuts import render
from .migrateDb import scLoadOrderFromGeko, createOrderFromGeko
from Prod.models import Anagrafica, Test
import logging

logger = logging.getLogger(__name__)

def debug(request):
    
    data = []

    if request.GET.get('fetch', None):
        till =  int(request.GET.get('loop', 10))
        for i in range(till):
            data = scLoadOrderFromGeko()
    if request.GET.get('load', None):
        createOrderFromGeko()

    if request.GET.get('assignTest'):
        articoloContains = request.GET.get('articolo')
        testID = request.GET.get('assignTest')

        arts = Anagrafica.objects.filter(articolo__contains = articoloContains)
        tst = Test.objects.get(id=testID)

        for a in arts:
            a.test=tst
            a.save()

    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Lista Ordini',
        'action': 'migration',
        'debug': data,
    }

    return render(request, template_name='tplDebug.html', context=context)