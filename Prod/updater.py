from apscheduler.schedulers.background import BackgroundScheduler
from .traccia import scItems

def scheduleShift():
    scheduler = BackgroundScheduler()
    scheduler.add_job(scItems, 'interval', seconds=5)
    scheduler.start()
    