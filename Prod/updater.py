from apscheduler.schedulers.background import BackgroundScheduler
from .traccia import scItems

def scheduleShift():
    scheduler = BackgroundScheduler()
    scheduler.add_job(scItems, 'interval', hours=8)
    scheduler.start()
    