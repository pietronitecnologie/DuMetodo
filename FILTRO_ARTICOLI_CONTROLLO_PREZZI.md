# Filtro Lista Codici Articolo - Controllo Prezzi

## Funzionalità Aggiunta

È stato aggiunto un filtro per lista di codici articolo nelle sezioni:
- **Report → Produzione → Controllo prezzi su bolle** (`vwControlloPrezzi`)
- **Report → Produzione → Controllo prezzi in lavorazione** (`vwControlloPrezziOrdiniInseriti`)

## Come Utilizzare il Filtro

### 1. Accesso alla Funzione
Naviga su Report → Produzione → Controllo prezzi su bolle

### 2. Inserimento Codici Articolo
Nel campo **"Lista Codici Articolo (opzionale)"** puoi inserire:
- **Singolo codice**: `18140070BR`
- **Più codici separati da virgole**: `18140070BR, 18150080, 18160090`
- **Più codici su righe separate**:
  ```
  18140070BR
  18150080
  18160090
  ```

### 3. Funzionamento
- **Se il campo è vuoto**: mostra tutti gli articoli (comportamento precedente)
- **Se inserisci codici**: mostra solo le differenze di prezzo per quegli articoli specifici
- I codici vengono automaticamente convertiti in maiuscolo
- Spazi extra vengono rimossi automaticamente

### 4. Esportazione Excel
Il filtro articoli viene applicato anche all'esportazione Excel - solo gli articoli filtrati verranno inclusi nel file esportato.

### 5. Indicatore Visivo
Quando il filtro è attivo, viene mostrato un badge verde con i primi codici del filtro per conferma.

## Esempi d'Uso

### Controllo Singolo Articolo
```
18140070BR
```
Mostra solo le differenze di prezzo per l'articolo `18140070BR`.

### Controllo Famiglia di Articoli
```
18140070BR, 18150080, 18160090, 18170100BR
```
Mostra le differenze per tutti e 4 gli articoli specificati.

### Lista Lunga (usando righe separate)
```
18140070BR
18150080
18160090
18170100BR
18180110
```

## Note Tecniche
- Il filtro funziona su entrambe le viste (bolle emesse e ordini in lavorazione)
- La ricerca è case-insensitive (maiuscole/minuscole indifferenti)
- Il sistema converte automaticamente tutti i codici in maiuscolo per uniformità
- I risultati vengono conteggiati e mostrati nel riquadro informativo blu