import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from Prod.models import Configuration
from Prod.models import SentEmail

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

def sendEmail(subject, message, fromAddress, toAddress, replyAddress, attachment_path=None, filename=None, ccAddress=None):
    # Connect to SMTP server
    smtp_username = Configuration.objects.get(chiave="EMAIL_METODO_USER").valore
    smtp_password = Configuration.objects.get(chiave="EMAIL_METODO_PASSWORD").valore
    smtp_server = Configuration.objects.get(chiave="EMAIL_SERVER").valore
    smtp_port = 587

    sender_email = fromAddress
    reply_to_email = replyAddress
    recipient_email = toAddress
    cc_email = ccAddress

    msg = MIMEMultipart()
    msg['From'] = sender_email
    msg['To'] = recipient_email
    if cc_email:
        msg['Cc'] = cc_email
    msg['Subject'] = subject
    msg.add_header('reply-to', reply_to_email)
    msg.attach(MIMEText(message, 'html'))

    # Attach a file, if provided
    if attachment_path:
        with open(attachment_path, 'rb') as attachment:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(attachment.read())
            encoders.encode_base64(part)
            part.add_header('Content-Disposition', f'attachment; filename={filename}')
            msg.attach(part)

    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        server.login(smtp_username, smtp_password)
        server.send_message(msg, to_addrs=[addr.strip() for addr in f"{recipient_email},{cc_email or ''}".split(',') if addr.strip()])
        server.quit()
    

    email_record = SentEmail(
        subject=subject,
        body=message,
        from_address=fromAddress,
        to_address=toAddress,
        cc_address=ccAddress,
        reply_address=replyAddress,
        attachment_path=attachment_path,
        attachment_name=filename,
        success=True,
    )
    email_record.save()
    
    return