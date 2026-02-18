from django.core.management.base import BaseCommand
from django.db.models import Count, Max, Sum
from Prod.models import RichiesteMateriali


class Command(BaseCommand):
    help = 'Elimina i duplicati nelle richieste materiali (stesso codice, variante e reparto)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Mostra cosa verrà fatto senza applicare modifiche',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING('MODALITÀ DRY-RUN: nessuna modifica verrà applicata\n'))
        else:
            self.stdout.write(self.style.WARNING('Inizio eliminazione duplicati nelle richieste NON RICEVUTE...\n'))
        
        # Prima normalizziamo i codici in maiuscolo solo per richieste non ricevute
        self.stdout.write('1. Normalizzazione codici in maiuscolo (solo richieste non ricevute)...')
        richieste = RichiesteMateriali.objects.filter(materiale_ricevuto=False)
        normalized = 0
        
        for richiesta in richieste:
            updated = False
            if richiesta.codice and richiesta.codice != richiesta.codice.upper():
                richiesta.codice = richiesta.codice.upper()
                updated = True
            if richiesta.variante and richiesta.variante != richiesta.variante.upper():
                richiesta.variante = richiesta.variante.upper()
                updated = True
            
            if updated and not dry_run:
                richiesta.save()
                normalized += 1
        
        self.stdout.write(self.style.SUCCESS(f'   Normalizzati {normalized} record\n'))
        
        # Trova duplicati (stesso codice, variante, reparto per richieste attive)
        self.stdout.write('2. Ricerca duplicati (materiale_ricevuto=False)...')
        
        richieste_attive = RichiesteMateriali.objects.filter(materiale_ricevuto=False)
        
        # Raggruppa per codice, variante, reparto
        duplicati_groups = {}
        
        for richiesta in richieste_attive:
            key = (
                richiesta.codice,
                richiesta.variante or '',
                richiesta.reparto.id
            )
            
            if key not in duplicati_groups:
                duplicati_groups[key] = []
            duplicati_groups[key].append(richiesta)
        
        # Filtra solo i gruppi con duplicati
        duplicati_groups = {k: v for k, v in duplicati_groups.items() if len(v) > 1}
        
        self.stdout.write(self.style.WARNING(f'   Trovati {len(duplicati_groups)} gruppi di duplicati\n'))
        
        if not duplicati_groups:
            self.stdout.write(self.style.SUCCESS('Nessun duplicato trovato!'))
            return
        
        # Processa ogni gruppo di duplicati
        self.stdout.write('3. Consolidamento duplicati...\n')
        total_removed = 0
        
        for (codice, variante, reparto_id), richieste_dup in duplicati_groups.items():
            self.stdout.write(f'\n   Codice: {codice}, Variante: {variante or "N/A"}, Reparto ID: {reparto_id}')
            self.stdout.write(f'   Trovati {len(richieste_dup)} duplicati:')
            
            # Mostra i duplicati
            for r in richieste_dup:
                self.stdout.write(
                    f'      ID {r.id}: Data {r.data_richiesta}, '
                    f'N.Richieste: {r.numero_richieste or 0}, '
                    f'Urgente: {r.materiale_urgente}, '
                    f'Mail 1/2/3: {r.mail_inviata_1}/{r.mail_inviata_2}/{r.mail_inviata_3}'
                )
            
            # Ordina per priorità: 1) mail_inviata_3, 2) mail_inviata_2, 3) mail_inviata_1, 4) data più recente, 5) numero richieste
            richieste_dup.sort(
                key=lambda x: (
                    x.mail_inviata_3,
                    x.mail_inviata_2,
                    x.mail_inviata_1,
                    x.data_richiesta,
                    x.numero_richieste or 0
                ),
                reverse=True
            )
            
            # Mantieni il primo (più recente/con più richieste)
            richiesta_da_mantenere = richieste_dup[0]
            richieste_da_eliminare = richieste_dup[1:]
            
            # Consolida le informazioni
            numero_richieste_totale = sum(r.numero_richieste or 1 for r in richieste_dup)
            materiale_urgente = any(r.materiale_urgente for r in richieste_dup)
            mail_1 = any(r.mail_inviata_1 for r in richieste_dup)
            mail_2 = any(r.mail_inviata_2 for r in richieste_dup)
            mail_3 = any(r.mail_inviata_3 for r in richieste_dup)
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'   → Mantengo ID {richiesta_da_mantenere.id} e consolido informazioni'
                )
            )
            
            if not dry_run:
                richiesta_da_mantenere.numero_richieste = numero_richieste_totale
                richiesta_da_mantenere.materiale_urgente = materiale_urgente
                richiesta_da_mantenere.mail_inviata_1 = mail_1
                richiesta_da_mantenere.mail_inviata_2 = mail_2
                richiesta_da_mantenere.mail_inviata_3 = mail_3
                richiesta_da_mantenere.save()
            
            # Elimina i duplicati
            for r in richieste_da_eliminare:
                self.stdout.write(self.style.ERROR(f'   → Elimino ID {r.id}'))
                if not dry_run:
                    r.delete()
                total_removed += 1
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'\n\n[DRY-RUN] Sarebbero stati eliminati {total_removed} record duplicati.'
                )
            )
            self.stdout.write(
                self.style.WARNING('Esegui senza --dry-run per applicare le modifiche.')
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\n\nCompletato! Eliminati {total_removed} record duplicati.'
                )
            )
