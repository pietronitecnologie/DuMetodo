from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from AuditTrail.models import AuditLog


class Command(BaseCommand):
    help = 'Elimina i log di audit più vecchi del numero di giorni specificato'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=365,
            help='Numero di giorni da mantenere (default: 365)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Mostra cosa verrebbe eliminato senza eliminare realmente'
        )

    def handle(self, *args, **options):
        days = options['days']
        dry_run = options['dry_run']
        
        # Calcola la data limite
        cutoff_date = timezone.now() - timedelta(days=days)
        
        # Trova i log da eliminare
        old_logs = AuditLog.objects.filter(timestamp__lt=cutoff_date)
        count = old_logs.count()
        
        if count == 0:
            self.stdout.write(
                self.style.SUCCESS(
                    f'Nessun log da eliminare più vecchio di {days} giorni.'
                )
            )
            return
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'DRY RUN: Verrebbero eliminati {count} log più vecchi del {cutoff_date.strftime("%d/%m/%Y %H:%M:%S")}'
                )
            )
            
            # Mostra alcuni esempi
            examples = old_logs[:5]
            self.stdout.write('\nEsempi di log che verrebbero eliminati:')
            for log in examples:
                self.stdout.write(f'  - {log}')
            
            if count > 5:
                self.stdout.write(f'  ... e altri {count - 5} log')
        else:
            self.stdout.write(
                self.style.WARNING(
                    f'Eliminazione di {count} log più vecchi del {cutoff_date.strftime("%d/%m/%Y %H:%M:%S")}...'
                )
            )
            
            deleted_count, _ = old_logs.delete()
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'Eliminati con successo {deleted_count} log di audit.'
                )
            )
