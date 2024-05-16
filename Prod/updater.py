from apscheduler.schedulers.background import BackgroundScheduler
from .traccia import scCreateWorkOrders
from .orders import scFetchOrderByMail, scImporthOrderByMail, scSyncOrders
from .migrateDb import scLoadOrderFromGeko
from .maintenance import scMaintenance


def scheduleShift():
    schedulerTC = BackgroundScheduler()
    schedulerTC.add_job(scCreateWorkOrders, 'interval', hours=1)
    schedulerTC.start()

def scheduleReadEmail():
    schedulerRM = BackgroundScheduler()
    schedulerRM.add_job(scFetchOrderByMail, 'interval', minutes=5)
    schedulerRM.start()
    pass

def scheduleImportOrderByMail():
    schedulerIO = BackgroundScheduler()
    schedulerIO.add_job(scImporthOrderByMail, 'interval', hours=4)
    schedulerIO.start()
    pass

def scheduleSyncOrders():
    schedulerSO = BackgroundScheduler()
    schedulerSO.add_job(scSyncOrders, 'interval', minutes=10)
    schedulerSO.start()
    pass


def scheduleMaintenance():
    schedulerMA = BackgroundScheduler()
    schedulerMA.add_job(scMaintenance, 'interval', minutes=10)
    schedulerMA.start()
    pass