from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import *
from .orders import *
from .migrateDb import *
from django.db.models import Q,F, Count
import os
import logging

loggerScheduler = logging.getLogger('schedule')
loggerError = logging.getLogger('metodo')


def scMaintenance():
    pass
   
