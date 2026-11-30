import logging

from celery import shared_task

from . import posta

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True)
def leggi_casella_ordini() -> str:
    """Pianificato con Celery beat (default ogni 30 minuti, come in Metodo)."""
    esito = posta.leggi_casella()
    if not esito.eseguita:
        msg = f"saltata: {esito.motivo}"
    elif esito.motivo:
        msg = esito.motivo
    elif esito.messaggi:
        msg = f"{esito.messaggi} messaggi nuovi, {esito.file} file d'ordine"
    else:
        msg = "nessun messaggio nuovo"
    logger.info("Lettura casella ordini: %s", msg)
    return msg
