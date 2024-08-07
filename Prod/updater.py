from os import name
from apscheduler.schedulers.background import BackgroundScheduler
from .traccia import scCreateWorkOrders
from .orders import scFetchOrderByMail, scImporthOrderByMail, scSyncOrders
from .migrateDb import scLoadOrderFromGeko
from .maintenance import scMaintenance

scheduler = BackgroundScheduler()

def StartScheduler():
    scheduler.remove_all_jobs()    
    scheduler.add_job(scCreateWorkOrders, 'interval', hours=1, name='CreateWorkOrder')
    scheduler.add_job(scFetchOrderByMail, 'interval', minutes=30, name='FetchOrderByMail')
    #scheduler.add_job(scImporthOrderByMail, 'interval', hours=5, name='ImporthOrderByMail')
    #scheduler.add_job(scSyncOrders, 'interval', minutes=10, name='SyncOrders')
    #scheduler.add_job(scMaintenance, 'interval', minutes=10, name='Maintenance')
    scheduler.start()

