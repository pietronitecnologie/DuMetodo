from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render, redirect
from .forms import TracciabilitaForm
from .models import Tracciabilita, Stored_Item, Ordine, Linea, Configuration, WorkOrderTraccia
from Plan.models import Location, Asset, Coding
import uuid 
import xlsxwriter
import datetime
from django.db.models import Max
from Plan.views import index
from django.contrib.auth.decorators import login_required, user_passes_test

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

def vwProductionHome(request):
    context = {
        'site': 'METODO',
        'app': 'Production',
        'pageTitle':'Production Home'
    }

    return render(request, template_name='tplProductionHome.html', context=context)
