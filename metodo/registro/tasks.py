from celery import shared_task

from .servizi import pulisci


@shared_task(ignore_result=True)
def pulisci_registro() -> str:
    """Ogni notte: toglie le righe del registro più vecchie di 90 giorni (gli errori dopo 180)."""
    return f"tolte {pulisci()} righe vecchie"
