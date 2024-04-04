import os
import zipfile
from email import message_from_bytes
from django.core.management.base import BaseCommand
import imapclient
import logging
from Prod.models import ProcessedEmail

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Fetch emails from IMAP server and download attachments'

    def handle(self, *args, **options):
         # Create 'attachments' directory if it doesn't exist
        attachments_dir = 'Metodo/media/mailAttachments'
        extract_dir = 'Metodo/media/attachmentExtract'
        if not os.path.exists(attachments_dir):
            os.makedirs(attachments_dir)

        # Connect to IMAP server
        client = imapclient.IMAPClient('mail.gekotecnologie.com', use_uid=True)
        client.login('ordini@gekotecnologie.com', 'Geko!Ordini')
        client.select_folder('INBOX')

        # Retrieve the list of message IDs already processed
        processed_message_ids = set(ProcessedEmail.objects.values_list('message_id', flat=True))

        # Search for emails with attachments
        messages = client.search(['NOT DELETED', 'HAS ATTACHMENT'])
      

        for msgid, data in client.fetch(messages, ['RFC822', 'INTERNALDATE']).items():
            email_message = message_from_bytes(data[b'RFC822'])
            internal_date = data[b'INTERNALDATE']
            
            # Check if the email is new (not previously processed)
            if msgid not in processed_message_ids:
                subject = email_message.get('subject', '')

                for part in email_message.walk():
                    if part.get_content_maintype() == 'multipart':
                        continue
                    if part.get('Content-Disposition') is None:
                        continue
                    filename = part.get_filename()
                    if filename and filename.lower().endswith('.zip'):
                        attachment_path = os.path.join(attachments_dir, filename)
                        try:
                            with open(attachment_path, 'wb') as f:
                                f.write(part.get_payload(decode=True))
                            # Check if the attachment is a zip file
                            if filename.lower().endswith('.zip'):
                                # Extract the contents into a directory named 'extracts'
                                with zipfile.ZipFile(attachment_path, 'r') as zip_ref:
                                    zip_ref.extractall(extract_dir)


                            # Remove all PDF files from the 'extracts' directory
                            for file in os.listdir(extract_dir):
                                if file.lower().endswith('.pdf'):
                                    os.remove(os.path.join(extract_dir, file))
                                    
                            logger.info(f"Downloaded attachment '{filename}' for email '{subject}'")
                            # Save the processed message ID to the database
                            ProcessedEmail.objects.create(message_id=msgid,subject= subject)

                        except Exception as e:
                            logger.error(f"Error saving attachment '{filename}': {e}")

        # Logout and close connection
        client.logout()
