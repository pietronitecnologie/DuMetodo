"""Accodamento e invio delle email (pattern outbox)."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Sequence
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone

from .models import AllegatoEmail, EmailInUscita, StatoEmail

logger = logging.getLogger(__name__)

MAX_TENTATIVI = 8


def firma_testo(html: str) -> str:
    """La firma HTML in solo testo (per i programmi di posta che non leggono l'HTML)."""
    import html as html_lib
    import re

    import nh3

    testo = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h[1-6])>", "\n", html)
    testo = html_lib.unescape(nh3.clean(testo, tags=set()))
    return "\n".join(r.strip() for r in testo.splitlines() if r.strip())


def con_firma(corpo_testo: str, corpo_html: str, firma: str | None = None) -> tuple[str, str]:
    """Aggiunge la firma di Configurazione → Email in fondo al testo e all'HTML (se è impostata).

    ``firma``: una firma diversa da quella salvata (es. quella scritta nella pagina, per la prova di invio)."""
    import html as html_lib

    from metodo.configurazione import servizi as config
    from metodo.configurazione.registro import pulisci_html

    firma = pulisci_html(firma) if firma is not None else (config.leggi("email.firma_html") or "")
    if not firma:
        return corpo_testo, corpo_html
    if not corpo_html:  # email solo testo: si crea anche la versione HTML, per mostrare la firma formattata
        corpo_html = f'<div style="white-space: pre-wrap">{html_lib.escape(corpo_testo)}</div>'
    testo = f"{corpo_testo.rstrip()}\n\n-- \n{firma_testo(firma)}\n"
    return testo, f'{corpo_html}<br><div class="firma">{firma}</div>'


def accoda(
    *,
    oggetto: str,
    corpo_testo: str,
    mittente: str,
    destinatari: Sequence[str],
    corpo_html: str = "",
    cc: Sequence[str] = (),
    rispondi_a: Sequence[str] = (),
    riferimento: str = "",
    allegati: Sequence[tuple[str, bytes, str]] = (),
    firma: bool = True,
) -> EmailInUscita | None:
    """Salva l'email nella coda. Va chiamata DENTRO la transazione dell'operazione che la genera:
    se l'operazione fallisce, l'email non parte; se riesce, l'email partirà di sicuro."""
    destinatari = [d for d in destinatari if d]
    if not destinatari:
        logger.warning("Email '%s' non accodata: nessun destinatario configurato", oggetto)
        return None
    if firma:
        corpo_testo, corpo_html = con_firma(corpo_testo, corpo_html)
    email = EmailInUscita.objects.create(
        oggetto=oggetto[:255],
        corpo_testo=corpo_testo,
        corpo_html=corpo_html,
        mittente=mittente,
        destinatari=list(destinatari),
        cc=list(cc),
        rispondi_a=list(rispondi_a),
        riferimento=riferimento[:100],
    )
    for nome, contenuto, tipo_mime in allegati:
        AllegatoEmail.objects.create(email=email, nome=nome[:255], contenuto=contenuto, tipo_mime=tipo_mime)

    def _avvia() -> None:
        from .tasks import invia_email

        try:
            invia_email.delay(email.pk)
        except Exception:  # broker non raggiungibile: ci penserà il giro periodico
            logger.exception("Impossibile avviare l'invio dell'email %s; verrà ritentato", email.pk)

    transaction.on_commit(_avvia)
    return email


def parametri_smtp(modulo: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Server di posta da Configurazione → Email (``modulo``: valori scritti nella pagina, non ancora salvati).

    None = nessun server configurato: si usano le impostazioni del file .env (EMAIL_HOST…)."""
    from metodo.configurazione import servizi as config

    m = modulo or {}

    def valore(chiave: str) -> Any:
        if chiave in m and str(m[chiave]).strip() != "":
            return m[chiave]
        return config.leggi(chiave)

    server = str(valore("email.smtp_server") or "").strip()
    if not server:
        return None
    sicurezza = str(valore("email.smtp_sicurezza") or "starttls")
    return {
        "host": server,
        "port": int(valore("email.smtp_porta") or 587),
        "username": str(valore("email.smtp_utente") or "").strip(),
        "password": (m.get("email.smtp_password") or "") or config.leggi("email.smtp_password") or "",
        "use_tls": sicurezza == "starttls",
        "use_ssl": sicurezza == "ssl",
        "timeout": getattr(settings, "EMAIL_TIMEOUT", 30),
    }


def connessione(modulo: dict[str, Any] | None = None) -> Any:
    """Connessione per spedire: il server di Configurazione se c'è, altrimenti quello del .env.

    Con un backend diverso da SMTP (test, console) si usa sempre quello di settings."""
    from django.core.mail import get_connection

    p = parametri_smtp(modulo) if settings.EMAIL_BACKEND.endswith("smtp.EmailBackend") else None
    if p is None:
        return get_connection()
    return get_connection("django.core.mail.backends.smtp.EmailBackend", fail_silently=False, **p)


def prova_invio(destinatario: str, modulo: dict[str, Any] | None = None) -> tuple[bool, str]:
    """Spedisce subito un'email di prova con i valori scritti nella pagina (senza la coda). Non salva nulla."""
    from django.core.exceptions import ValidationError
    from django.core.mail import EmailMultiAlternatives
    from django.core.validators import validate_email

    from metodo.configurazione import servizi as config

    try:
        validate_email(destinatario)
    except ValidationError:
        return False, "Indica un indirizzo valido a cui spedire la prova."
    m = modulo or {}
    mittente = (m.get("email.mittente") or "").strip() or config.leggi("email.mittente") or settings.DEFAULT_FROM_EMAIL
    # La firma: quella scritta nella pagina (anche se non ancora salvata), altrimenti quella salvata.
    firma = m.get("email.firma_html") if "email.firma_html" in m else None
    testo, html = con_firma(
        "Se leggi questo messaggio, Metodo riesce a spedire email con il server di posta configurato.", "", firma
    )
    try:
        messaggio = EmailMultiAlternatives(
            subject="Metodo: email di prova",
            body=testo,
            from_email=mittente,
            to=[destinatario],
            connection=connessione(m),
        )
        if html:
            messaggio.attach_alternative(html, "text/html")
        messaggio.send(fail_silently=False)
    except Exception as exc:  # qualsiasi errore del server di posta va mostrato, non deve dare un 500
        return False, f"Invio non riuscito: {type(exc).__name__}: {exc}"[:500]
    p = parametri_smtp(m)
    dove = f"{p['host']}:{p['port']}" if p else "server del file .env"
    return True, f"Email di prova spedita a {destinatario} ({dove}, mittente {mittente})."


def _ritardo(tentativi: int) -> dt.timedelta:
    return dt.timedelta(minutes=min(2**tentativi, 240))


def invia(email_id: int) -> bool:
    """Invia un'email della coda. Idempotente: un'email già inviata non riparte."""
    with transaction.atomic():
        email = EmailInUscita.objects.select_for_update(skip_locked=True).filter(pk=email_id).first()
        if email is None or email.stato in (StatoEmail.INVIATA, StatoEmail.FALLITA):
            return False
        messaggio = EmailMultiAlternatives(
            subject=email.oggetto,
            body=email.corpo_testo,
            from_email=email.mittente,
            to=email.destinatari,
            cc=email.cc,
            reply_to=email.rispondi_a,
            connection=connessione(),
        )
        if email.corpo_html:
            messaggio.attach_alternative(email.corpo_html, "text/html")
        for allegato in email.allegati.all():
            messaggio.attach(allegato.nome, bytes(allegato.contenuto), allegato.tipo_mime)
        email.tentativi += 1
        try:
            messaggio.send(fail_silently=False)
        except Exception as exc:
            email.ultimo_errore = f"{type(exc).__name__}: {exc}"[:2000]
            if email.tentativi >= MAX_TENTATIVI:
                email.stato = StatoEmail.FALLITA
                logger.error("Email %s fallita definitivamente: %s", email.pk, email.ultimo_errore)
            else:
                email.stato = StatoEmail.ERRORE
                email.prossimo_tentativo_il = timezone.now() + _ritardo(email.tentativi)
            email.save()
            from metodo.registro.servizi import Area, Livello, registra

            definitiva = email.stato == StatoEmail.FALLITA
            registra(
                Area.EMAIL,
                Livello.ERRORE if definitiva else Livello.AVVISO,
                f"Email non inviata{' (definitivamente)' if definitiva else ', si riprova'}: {email.oggetto}",
                f"Destinatari: {', '.join(email.destinatari)}\nTentativo {email.tentativi}\n{email.ultimo_errore}",
            )
            return False
        email.stato = StatoEmail.INVIATA
        email.inviata_il = timezone.now()
        email.ultimo_errore = ""
        email.save()
        return True


def da_ritentare() -> list[int]:
    return list(
        EmailInUscita.objects.filter(
            stato__in=[StatoEmail.IN_CODA, StatoEmail.ERRORE], prossimo_tentativo_il__lte=timezone.now()
        ).values_list("pk", flat=True)[:100]
    )
