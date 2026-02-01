"""
Script di test per verificare il calcolo del tempo di produzione
Eseguire con: python manage.py shell < Prod/test_tempo_produzione.py
"""

from Prod.models import Configuration, Ordine, Linea
from django.db.models import Q

print("\n=== TEST TEMPO PRODUZIONE ===\n")

# 1. Verifica PREZZO_RESA_ORARIA
print("1. Verifica PREZZO_RESA_ORARIA:")
try:
    resa = Configuration.objects.get(chiave="PREZZO_RESA_ORARIA")
    print(f"   Valore trovato: {resa.valore}")
    prezzo_resa = float(resa.valore.replace(",", "."))
    print(f"   Valore numerico: {prezzo_resa}")
except Configuration.DoesNotExist:
    print("   ERRORE: PREZZO_RESA_ORARIA non trovato!")
except Exception as e:
    print(f"   ERRORE: {e}")

print("\n2. Test su un ordine di esempio:")
# Prendi il primo ordine disponibile
ordine = Ordine.objects.first()
if ordine:
    print(f"   Ordine: {ordine}")
    print(f"   Rif: {ordine.rif_ordine}, Anno: {ordine.anno}, Serie: {ordine.serie}, Appendice: {ordine.appendice}")
    
    # Verifica le linee
    linee = Linea.objects.filter(
        rif_ordine=ordine.rif_ordine,
        anno=ordine.anno,
        serie=ordine.serie,
        appendice=ordine.appendice
    ).filter(
        Q(annullata=False) | Q(annullata__isnull=True)
    ).filter(
        Q(duplicata=False) | Q(duplicata__isnull=True)
    )
    
    print(f"   Numero di linee trovate: {linee.count()}")
    
    totale = 0
    for i, linea in enumerate(linee[:5]):  # Prime 5 linee
        print(f"\n   Linea {i+1}:")
        print(f"      Articolo: {linea.articolo}")
        print(f"      Quantità: {linea.qta}")
        print(f"      Prezzo EA (raw): '{linea.prezzo_ea}'")
        
        if linea.prezzo_ea and linea.prezzo_ea.strip():
            try:
                prezzo_str = str(linea.prezzo_ea).replace(",", ".").strip()
                prezzo = float(prezzo_str)
                subtotale = linea.qta * prezzo
                totale += subtotale
                print(f"      Prezzo EA (parsed): {prezzo}")
                print(f"      Subtotale: {subtotale}")
            except Exception as e:
                print(f"      ERRORE nel parsing: {e}")
        else:
            print(f"      Prezzo EA: VUOTO o NONE")
    
    print(f"\n   Totale prezzi (prime 5 linee): {totale}")
    
    if linee.count() > 5:
        print(f"   (Ci sono altre {linee.count() - 5} linee non mostrate)")
    
    # Test del metodo
    print(f"\n3. Risultato tempo_produzione_teorico():")
    tempo = ordine.tempo_produzione_teorico()
    print(f"   Tempo calcolato: {tempo} ore")
else:
    print("   Nessun ordine trovato nel database")

print("\n=== FINE TEST ===\n")
