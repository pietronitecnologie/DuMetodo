from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from email import message_from_bytes
import imapclient
import logging
from .models import *

loggerScheduler = logging.getLogger('schedule')
loggerError = logging.getLogger('metodo')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

def vwMailOrdini(request):
    # Connect to IMAP server
    user = Configuration.objects.get(chiave="EMAIL_USER")
    password = Configuration.objects.get(chiave="EMAIL_PASSWORD")
    server = Configuration.objects.get(chiave="EMAIL_SERVER")
 
    client = imapclient.IMAPClient(server.valore, use_uid=True)
    client.login(user.valore, password.valore)
    client.select_folder('INBOX')

    # Fetch emails
    messages = client.search(['NOT DELETED'])
    for msgid, data in client.fetch(messages, ['BODY[HEADER.FIELDS (SUBJECT)]', 'BODY[]']).items():
        email_message = message_from_bytes(data[b'BODY[]'])

        # Extract subject
        subject = email_message.get('subject', '')

        # Extract body text
        body_text = extract_body_text(email_message)

        # Create email object
        email, created = Email.objects.get_or_create(message_id=str(msgid), subject=subject, body=body_text)


    # Close connection
    client.logout()

    emails = Email.objects.all()

    context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'MailBox',
            'emails': emails
        }
    return render(request, template_name='Email/tplEmailList.html', context=context)


def vwMailOrdiniDetail(request, pk):
    email = get_object_or_404(Email, pk=pk)
    context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'MailBox',
            'email': email,
        }

    return render(request, 'Email/tplEmailDetail.html', context)


def extract_body_text(email_message):
    body_text = ""
    for part in email_message.walk():
        content_type = part.get_content_type()
        if content_type == 'text/plain':
            charset = part.get_content_charset()
            payload = part.get_payload(decode=True)
            if charset:
                body_text += payload.decode(charset, 'ignore')
            else:
                body_text += payload.decode('utf-8', 'ignore')
    return body_text