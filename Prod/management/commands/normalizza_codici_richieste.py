from django.core.management.base import BaseCommand
from Prod.models import RichiesteMateriali


class Command(BaseCommand):
    help = 'Normalizza tutti i codici e varianti in maiuscolo nella tabella RichiesteMateriali'

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING('Inizio normalizzazione codici e varianti...'))
        
        # Recupera tutte le richieste materiali
        richieste = RichiesteMateriali.objects.all()
        total = richieste.count()
        updated = 0
        
        for richiesta in richieste:
            updated_fields = []
            
            # Converti codice in maiuscolo se necessario
            if richiesta.codice and richiesta.codice != richiesta.codice.upper():
                richiesta.codice = richiesta.codice.upper()
                updated_fields.append('codice')
            
            # Converti variante in maiuscolo se necessario
            if richiesta.variante and richiesta.variante != richiesta.variante.upper():
                richiesta.variante = richiesta.variante.upper()
                updated_fields.append('variante')
            
            # Salva solo se ci sono modifiche
            if updated_fields:
                richiesta.save(update_fields=updated_fields)
                updated += 1
                self.stdout.write(
                    f'Aggiornato: {richiesta.codice} - {richiesta.variante or "N/A"} (campi: {", ".join(updated_fields)})'
                )
        
        self.stdout.write(
            self.style.SUCCESS(
                f'\nCompletato! Aggiornati {updated} record su {total} totali.'
            )
        )
