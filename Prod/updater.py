from os import name
from apscheduler.schedulers.background import BackgroundScheduler
from .traccia import scCreateWorkOrders
from .orders import scFetchOrderByMail, scImporthOrderByMail, scSyncOrders
from .migrateDb import scLoadOrderFromGeko
from .maintenance import scMaintenance
from .console import scAddDescriptionFromOrders
from .pianificazione import scSendPianificazioneReportEmail

scheduler = BackgroundScheduler()

def StartScheduler():
    scheduler.remove_all_jobs()    
    #scheduler.add_job(scCreateWorkOrders, 'interval', hours=1, name='CreateWorkOrder')
    scheduler.add_job(scFetchOrderByMail, 'interval', minutes=30, name='FetchOrderByMail')
    scheduler.add_job(scImporthOrderByMail, 'interval', hours=1, name='ImporthOrderByMail')
   # scheduler.add_job(scAddDescriptionFromOrders, 'interval', hours=20, name='ImporthOrderByMail')
    scheduler.add_job(scMaintenance, 'interval', hours=10, name='Maintenance')
    scheduler.add_job(scSendPianificazioneReportEmail, 'cron', hour=6, minute=0, name='SendPianificazioneReportEmail')
    scheduler.start()

