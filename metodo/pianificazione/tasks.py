import logging

from celery import shared_task

from metodo.configurazione import servizi as config
from metodo.ordini.servizi import OperazioneNonConsentita

from . import servizi

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True)
def invia_report_pianificazione() -> str:
    """Celery beat: giorni lavorativi alle 6:00 (UN solo processo beat: niente invii doppi come in Metodo)."""
    if not config.leggi("pianificazione.report_automatico"):
        return "disattivato"
    from metodo.committenti.models import Committente

    clienti = list(Committente.objects.filter(attivo=True).order_by("-predefinito", "nome"))
    if len(clienti) <= 1:  # un solo cliente: il report di tutti gli ordini, come in Metodo v2
        try:
            servizi.invia_report()
        except OperazioneNonConsentita as exc:
            logger.warning("Report di pianificazione non inviato: %s", exc)
            return str(exc)
        return "accodato"
    # Metodo v3: un report per cliente, con i suoi ordini, a chi è indicato nelle sue impostazioni.
    inviati, saltati = [], []
    for c in clienti:
        if not config.leggi("email.report_produzione_to", c):
            saltati.append(c.codice)
            continue
        try:
            servizi.invia_report(committente=c)
            inviati.append(c.codice)
        except OperazioneNonConsentita as exc:
            logger.warning("Report di pianificazione di %s non inviato: %s", c.codice, exc)
            saltati.append(c.codice)
    return f"accodati: {', '.join(inviati) or 'nessuno'}" + (
        f"; senza destinatari: {', '.join(saltati)}" if saltati else ""
    )
