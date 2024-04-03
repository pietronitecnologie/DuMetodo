from apscheduler.schedulers.background import BackgroundScheduler
from .traccia import scItems
from .migrateDb import migrateFromGeko
import datetime


def scheduleShift():
    schedulerTC = BackgroundScheduler()
    schedulerTC.add_job(scItems, 'interval', minutes=5)
    schedulerTC.start()

def migration():
    #schedulerMG = BackgroundScheduler()
    #schedulerMG.add_job(migrateFromGeko, 'interval', minutes=2)
    #schedulerMG.start()
    pass