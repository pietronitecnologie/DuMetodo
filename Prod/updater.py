from apscheduler.schedulers.background import BackgroundScheduler
from .traccia import scCreateWorkOrders
from .orders import scFetchOrderByMail, scImporthOrderByMail, scSyncOrders


def scheduleShift():
    schedulerTC = BackgroundScheduler()
    schedulerTC.add_job(scCreateWorkOrders, 'interval', minutes=5)
    schedulerTC.start()

def scheduleReadEmail():
    schedulerMG = BackgroundScheduler()
    schedulerMG.add_job(scFetchOrderByMail, 'interval', minutes=5)
    schedulerMG.start()
    pass

def scheduleImportOrderByMail():
    schedulerMG = BackgroundScheduler()
    schedulerMG.add_job(scImporthOrderByMail, 'interval', minutes=5)
    schedulerMG.start()
    pass

def scheduleSyncOrders():
    schedulerMG = BackgroundScheduler()
    schedulerMG.add_job(scSyncOrders, 'interval', minutes=5)
    schedulerMG.start()
    pass