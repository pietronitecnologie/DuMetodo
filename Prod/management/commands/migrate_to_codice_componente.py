"""
Script di migrazione per convertire i dati esistenti al nuovo modello CodiceComponente
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from Prod.models import CodiceComponente, Inventario, ComponenteDistinta


class Command(BaseCommand):
    help = 'Migra i dati esistenti di Inventario e ComponenteDistinta al nuovo modello CodiceComponente'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Esegue una simulazione senza salvare i dati',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING('Modalità DRY RUN - Nessun dato verrà salvato'))
        
        with transaction.atomic():
            # Crea un savepoint per rollback se dry_run
            if dry_run:
                sid = transaction.savepoint()
            
            # STEP 1: Raccoglie tutti i codici unici da Inventario e ComponenteDistinta
            self.stdout.write(self.style.SUCCESS('STEP 1: Raccolta codici unici...'))
            
            codici_set = set()
            
            # Da Inventario
            inventari = Inventario.objects.exclude(articolo__isnull=True).exclude(articolo='')
            for inv in inventari:
                codici_set.add((inv.articolo, inv.variante or ''))
            
            # Da ComponenteDistinta
            componenti = ComponenteDistinta.objects.exclude(codice_componente__isnull=True).exclude(codice_componente='')
            for comp in componenti:
                codici_set.add((comp.codice_componente, comp.variante or ''))
            
            self.stdout.write(f'Trovati {len(codici_set)} codici unici')
            
            # STEP 2: Crea i record CodiceComponente
            self.stdout.write(self.style.SUCCESS('STEP 2: Creazione anagrafica codici componente...'))
            
            codici_creati = 0
            codici_map = {}  # Mappa (codice, variante) -> CodiceComponente
            
            for codice, variante in sorted(codici_set):
                variante_val = variante if variante else None
                
                # Verifica se esiste già
                existing = CodiceComponente.objects.filter(
                    codice=codice,
                    variante=variante_val
                ).first()
                
                if existing:
                    codici_map[(codice, variante)] = existing
                    self.stdout.write(f'  Esistente: {existing}')
                else:
                    # Crea nuovo
                    nuovo_codice = CodiceComponente(
                        codice=codice,
                        variante=variante_val,
                        descrizione=f'Migrato automaticamente',
                    )
                    
                    if not dry_run:
                        nuovo_codice.save()
                    
                    codici_map[(codice, variante)] = nuovo_codice
                    codici_creati += 1
                    self.stdout.write(f'  Creato: {nuovo_codice}')
            
            self.stdout.write(self.style.SUCCESS(f'Creati {codici_creati} nuovi codici componente'))
            
            # STEP 3: Aggiorna Inventario
            self.stdout.write(self.style.SUCCESS('STEP 3: Aggiornamento Inventario...'))
            
            inventari_aggiornati = 0
            for inv in inventari:
                key = (inv.articolo, inv.variante or '')
                if key in codici_map:
                    inv.componente = codici_map[key]
                    if not dry_run:
                        inv.save()
                    inventari_aggiornati += 1
                else:
                    self.stdout.write(self.style.WARNING(f'  Codice non trovato per inventario: {inv.articolo} var: {inv.variante}'))
            
            self.stdout.write(self.style.SUCCESS(f'Aggiornati {inventari_aggiornati} record Inventario'))
            
            # STEP 4: Aggiorna ComponenteDistinta
            self.stdout.write(self.style.SUCCESS('STEP 4: Aggiornamento ComponenteDistinta...'))
            
            componenti_aggiornati = 0
            for comp in componenti:
                key = (comp.codice_componente, comp.variante or '')
                if key in codici_map:
                    comp.componente = codici_map[key]
                    if not dry_run:
                        comp.save()
                    componenti_aggiornati += 1
                else:
                    self.stdout.write(self.style.WARNING(f'  Codice non trovato per componente: {comp.codice_componente} var: {comp.variante}'))
            
            self.stdout.write(self.style.SUCCESS(f'Aggiornati {componenti_aggiornati} record ComponenteDistinta'))
            
            # Rollback se dry_run
            if dry_run:
                transaction.savepoint_rollback(sid)
                self.stdout.write(self.style.WARNING('DRY RUN completato - Nessuna modifica salvata'))
            else:
                self.stdout.write(self.style.SUCCESS('✓ MIGRAZIONE COMPLETATA CON SUCCESSO!'))
            
            # Riepilogo
            self.stdout.write('\n' + '='*70)
            self.stdout.write('RIEPILOGO MIGRAZIONE:')
            self.stdout.write(f'  - Codici componente creati: {codici_creati}')
            self.stdout.write(f'  - Record Inventario aggiornati: {inventari_aggiornati}')
            self.stdout.write(f'  - Record ComponenteDistinta aggiornati: {componenti_aggiornati}')
            self.stdout.write('='*70)
