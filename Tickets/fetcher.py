"""Mail fetcher for the Tickets app.

Connects via IMAP to the mailbox defined in Prod.Configuration:
    - MAIL_TICKET      -> username / email address
    - MAIL_TICKET_PSW  -> password
    - EMAIL_SERVER     -> IMAP host (shared with the other mailing modules)

For every new (unprocessed) message it creates a Ticket; if the subject already
references an existing ticket (e.g. "Re: [Ticket #12] ...") the email is
attached as a TicketReply instead.
"""
from __future__ import annotations

import logging
import re
from email import message_from_bytes
from email.header import decode_header, make_header
from email.utils import getaddresses

import imapclient

from Prod.models import Configuration
from .models import Ticket, TicketReply


logger = logging.getLogger('metodo')

TICKET_REF_RE = re.compile(r"\[\s*ticket\s*#\s*(\d+)\s*\]", re.IGNORECASE)


def _decode(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return value


def _extract_body(email_message) -> str:
    """Return the textual body of the email (plain text preferred, HTML fallback)."""
    plain_parts: list[str] = []
    html_parts: list[str] = []
    for part in email_message.walk():
        if part.get_content_maintype() == "multipart":
            continue
        if part.get("Content-Disposition", "").lower().startswith("attachment"):
            continue
        ctype = part.get_content_type()
        charset = part.get_content_charset() or "utf-8"
        try:
            payload = part.get_payload(decode=True)
            if payload is None:
                continue
            text = payload.decode(charset, errors="ignore")
        except Exception:
            continue
        if ctype == "text/plain":
            plain_parts.append(text)
        elif ctype == "text/html":
            html_parts.append(text)

    if plain_parts:
        return "\n".join(plain_parts).strip()
    if html_parts:
        # very small html-strip fallback
        return re.sub(r"<[^>]+>", "", "\n".join(html_parts)).strip()
    return ""


def _format_addresses(raw: str | None) -> str:
    if not raw:
        return ""
    try:
        addrs = getaddresses([raw])
        return ", ".join(a for _, a in addrs if a)
    except Exception:
        return raw


def _get_config(key: str) -> str | None:
    try:
        return Configuration.objects.get(chiave=key).valore
    except Configuration.DoesNotExist:
        return None


def fetch_tickets_from_mail() -> int:
    """Fetch new tickets from the configured mailbox. Returns count of new items."""
    user = _get_config("MAIL_TICKET")
    password = _get_config("MAIL_TICKET_PSW")
    server = _get_config("EMAIL_SERVER")

    if not (user and password and server):
        logger.warning("Tickets: configurazione MAIL_TICKET / MAIL_TICKET_PSW / EMAIL_SERVER mancante.")
        return 0

    created = 0
    try:
        client = imapclient.IMAPClient(server, use_uid=True, ssl=True)
    except Exception:
        # Fallback to non-SSL connection mirroring the existing orders fetcher
        client = imapclient.IMAPClient(server, use_uid=True)

    try:
        client.login(user, password)
        client.select_folder("INBOX")
        messages = client.search(["NOT", "DELETED", "UNSEEN"])
        if not messages:
            return 0

        for msgid, data in client.fetch(messages, ["RFC822"]).items():
            try:
                email_message = message_from_bytes(data[b"RFC822"])
                rfc_message_id = (email_message.get("Message-ID") or "").strip()
                # Skip if already imported
                if rfc_message_id and Ticket.objects.filter(message_id=rfc_message_id).exists():
                    continue

                subject = _decode(email_message.get("Subject", "")).strip() or "(senza oggetto)"
                from_addr = _format_addresses(email_message.get("From"))
                to_addr = _format_addresses(email_message.get("To"))
                cc_addr = _format_addresses(email_message.get("Cc"))
                body = _extract_body(email_message)

                # Check if it's a reply to an existing ticket
                ref_match = TICKET_REF_RE.search(subject)
                if ref_match:
                    ticket = Ticket.objects.filter(pk=int(ref_match.group(1))).first()
                    if ticket:
                        TicketReply.objects.create(
                            ticket=ticket,
                            from_email=from_addr,
                            body=body or subject,
                            is_email=True,
                        )
                        created += 1
                        continue

                titolo = f"{from_addr} - {subject}" if from_addr else subject
                Ticket.objects.create(
                    titolo=titolo[:255],
                    corpo=body,
                    mittente=from_addr,
                    destinatari=to_addr,
                    cc=cc_addr,
                    oggetto_mail=subject[:500],
                    message_id=rfc_message_id or None,
                )
                created += 1
            except Exception as e:
                logger.exception(f"Tickets: errore parsing email {msgid}: {e}")
                continue
    finally:
        try:
            client.logout()
        except Exception:
            pass

    if created:
        logger.info(f"Tickets: importati {created} nuovi messaggi.")
    return created


def scFetchTickets():
    """Scheduler entry point."""
    try:
        fetch_tickets_from_mail()
    except Exception as e:
        logger.exception(f"Tickets: errore scheduler fetch: {e}")
