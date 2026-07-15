from apscheduler.schedulers.background import BackgroundScheduler
from django.utils import timezone
import datetime
from .wo import createPM
from .models import Annunci


def deactivateExpiredAnnunci():
    soglia = timezone.now() - datetime.timedelta(days=1)
    Annunci.objects.filter(active=True, permanente=False, activatedAt__lte=soglia).update(active=False, activatedAt=None)


def start():
    schedulerWO = BackgroundScheduler()
    schedulerWO.add_job(createPM, 'interval', minutes=20)
    schedulerWO.add_job(deactivateExpiredAnnunci, 'interval', minutes=10)
    schedulerWO.start()