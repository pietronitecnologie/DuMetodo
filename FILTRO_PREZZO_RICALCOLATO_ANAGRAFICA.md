# Filtro Prezzo Ricalcolato - Sezione Anagrafica

## Funzionalità Aggiunta

È stato aggiunto un filtro per visualizzare solo gli articoli con **prezzo ricalcolato non vuoto** nella sezione:
- **Report → Produzione → Anagrafica** (`vwAnagrafica`)

## Come Utilizzare il Nuovo Filtro

### 1. Accesso alla Funzione
Naviga su Report → Produzione → Anagrafica

### 2. Opzioni di Filtro Disponibili
Ora hai due checkbox nella parte superiore:
- **"Mostra solo codici nuovi"** (filtro esistente)
- **"Mostra solo con prezzo ricalcolato"** (nuovo filtro)

### 3. Comportamento del Filtro "Prezzo Ricalcolato"
- **Se NON selezionato**: mostra tutti gli articoli (comportamento standard)
- **Se selezionato**: mostra solo gli articoli che hanno:
  - `prezzo_ricalcolato` non nullo (`__isnull=False`)
  - `prezzo_ricalcolato` maggiore di zero (`__gt=0`)

### 4. Filtri Combinabili
I due filtri possono essere utilizzati insieme:
- **Solo "Codici nuovi"**: mostra articoli marcati come nuovi
- **Solo "Con prezzo ricalcolato"**: mostra articoli con prezzo ricalcolato
- **Entrambi attivi**: mostra articoli nuovi CHE hanno anche prezzo ricalcolato

### 5. Indicatori Visivi

#### Badge Informativi
- 📊 **Contatore risultati**: mostra quanti articoli sono visualizzati
- 🏷️ **Badge blu "Solo codici nuovi"**: quando filtro codici nuovi attivo
- 🏷️ **Badge verde "Solo con prezzo ricalcolato"**: quando filtro prezzo attivo

#### Evidenziazione Righe
- **Righe verdi chiare** (`table-success`): articoli con prezzo ricalcolato compilato
- **Campi input con sfondo chiaro**: campi già compilati (prezzo ricalcolato e data)

### 6. Export Excel
Il filtro si applica anche all'esportazione Excel:
- Il file scaricato conterrà solo gli articoli filtrati
- URL di export aggiornato automaticamente con i parametri corretti

## Esempi d'Uso

### Controllo Articoli con Prezzi Aggiornati
1. Seleziona **"Mostra solo con prezzo ricalcolato"**
2. Visualizzi solo articoli che hanno prezzi già ricalcolati
3. Puoi verificare/modificare i prezzi esistenti

### Individuare Nuovi Articoli Già Processati
1. Seleziona entrambe le checkbox
2. Vedi solo i nuovi articoli che hanno già un prezzo ricalcolato
3. Utile per il controllo qualità del processo

### Reset Filtri
- Deseleziona entrambe le checkbox per tornare alla vista completa
- La pagina si ricarica automaticamente applicando i nuovi filtri

## Note Tecniche
- **Filtraggio backend**: la query Django filtra i record prima di inviarli al frontend
- **Performance**: migliore rispetto al filtraggio solo lato JavaScript
- **Persistenza**: i filtri vengono mantenuti nei parametri URL
- **Compatibilità**: funziona insieme ai filtri di ricerca per colonna esistenti