from apscheduler.schedulers.background import BackgroundScheduler
from .wo import createPM


def start():
    scheduler = BackgroundScheduler()
    scheduler.add_job(createPM, 'interval', minutes=20)
    scheduler.start()