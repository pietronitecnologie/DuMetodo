import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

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