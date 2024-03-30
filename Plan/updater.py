from apscheduler.schedulers.background import BackgroundScheduler
from .wo import createPM


def start():
    schedulerWO = BackgroundScheduler()
    schedulerWO.add_job(createPM, 'interval', minutes=20)
    schedulerWO.start()