from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test

from email import message_from_bytes
import imapclient
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import logging
from .models import *

loggerScheduler = logging.getLogger('schedule')
loggerError = logging.getLogger('metodo')

def isGeko(user):
    return user.groups.filter(name='Geko').exists()

def isCustomer(user):
    return user.groups.filter(name='Customer').exists()

@user_passes_test(isGeko)
@login_required
def vwMailOrdini(request):
    # Connect to IMAP server
    user = Configuration.objects.get(chiave="EMAIL_ORDINI_USER")
    password = Configuration.objects.get(chiave="EMAIL_ORDINI_PASSWORD")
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
        body_text = extractBodyText(email_message)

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

@user_passes_test(isGeko)
@login_required
def vwMailOrdiniDetail(request, pk):
    email = get_object_or_404(Email, pk=pk)
    context = {
            'site': 'METODO',
            'app': 'Production',
            'pageTitle':'MailBox',
            'email': email,
        }

    return render(request, 'Email/tplEmailDetail.html', context)


def extractBodyText(email_message):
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

def sendEmail(subject, message, fromAddress, toAddress, replyAddress):
    # Connect to SMTP server
    smtp_username = Configuration.objects.get(chiave="EMAIL_METODO_USER").valore
    smtp_password = Configuration.objects.get(chiave="EMAIL_METODO_PASSWORD").valore
    smtp_server = Configuration.objects.get(chiave="EMAIL_SERVER").valore
    smtp_port = 587

    sender_email = fromAddress
    reply_to_email = replyAddress
    recipient_email = toAddress

    msg = MIMEMultipart()
    msg['From'] = sender_email
    msg['To'] = recipient_email
    msg['Subject'] = subject
    msg.add_header('reply-to', reply_to_email)
    msg.attach(MIMEText(message, 'plain'))

    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        server.login(smtp_username, smtp_password)
        server.send_message(msg)
        server.quit()
    
    return