import datetime
import logging

from apscheduler.schedulers.background import BackgroundScheduler

from .fetcher import scFetchTickets

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()


def StartScheduler():
    if scheduler.running:
        logger.info("Tickets scheduler già attivo, skip")
        return
    try:
        scheduler.remove_all_jobs()
        scheduler.add_job(
            scFetchTickets,
            "interval",
            minutes=5,
            name="FetchTickets",
            next_run_time=datetime.datetime.now(),
        )
        scheduler.start()
        logger.warning("Tickets scheduler AVVIATO (FetchTickets ogni 5 min)")
    except Exception as e:
        logger.exception("Tickets scheduler NON avviato: %s", e)
