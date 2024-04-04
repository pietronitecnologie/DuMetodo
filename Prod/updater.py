from apscheduler.schedulers.background import BackgroundScheduler
from .traccia import scItems
from .migrateDb import migrateFromGeko
from .orders import fetchOrderByMail, importhOrderByMail


def scheduleShift():
    schedulerTC = BackgroundScheduler()
    schedulerTC.add_job(scItems, 'interval', minutes=5)
    schedulerTC.start()

def readEmail():
    schedulerMG = BackgroundScheduler()
    schedulerMG.add_job(fetchOrderByMail, 'interval', minutes=5)
    schedulerMG.start()
    pass

def importOrder():
    schedulerMG = BackgroundScheduler()
    schedulerMG.add_job(importhOrderByMail, 'interval', minutes=5)
    schedulerMG.start()
    pass