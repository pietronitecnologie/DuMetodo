# Metodo

Sistema gestionale integrato per la gestione completa della produzione, qualità e manutenzione per piccole e medie imprese.

## 🎯 Panoramica

**Metodo** è una piattaforma web sviluppata in Django che integra quattro moduli principali per digitalizzare e ottimizzare i processi aziendali:

- **PLAN** - Pianificazione, Qualità e Manutenzione
- **PRODUZIONE** - Gestione Ordini e Tracciabilità
- **REPORTS** - Business Intelligence e Analytics
- **TIMBRATURA** - Rilevazione Presenze e KPI

---

## 📦 Moduli e Funzionalità

### 🔵 PLAN - Pianificazione e Manutenzione

Modulo dedicato alla gestione della qualità e manutenzione aziendale.

#### Funzionalità Principali:
- **Gestione Work Orders**: Creazione, schedulazione e monitoraggio ordini di lavoro
- **CMMS (Computerized Maintenance Management System)**: Sistema di manutenzione computerizzato
- **Asset Management**: Gestione completa delle risorse aziendali (macchinari, attrezzature)
- **Dashboard KPI**: Visualizzazione real-time di indicatori di performance
- **Schedulazione Attività**: Pianificazione temporale dei work orders
- **Gestione Task**: Assegnazione e tracciamento task operativi

#### Percorsi Disponibili:
- `/PLAN/` - Dashboard principale
- `/PLAN/wo/list` - Lista work orders
- `/PLAN/wo/schedule` - Schedulazione work orders
- `/PLAN/asset` - Gestione asset aziendali
- `/PLAN/table` - Visualizzazione tabellare dati
- `/PLAN/task` - Operazioni su task

---

### 🟢 PRODUZIONE - Gestione Produzione

Modulo core per la gestione completa del ciclo produttivo e degli ordini.

#### 📋 Gestione Ordini
- **Importazione Ordini**: Caricamento automatico ordini da file
- **Lista Ordini**: Visualizzazione e filtro ordini (Fast, Express, Standard)
- **Lista Articoli**: Gestione articoli prodotti
- **Inserimento Manuale**: Creazione ordini manuale
- **Gestione Consegne**: Workflow di consegna prodotti
- **Emissione DDT**: Generazione documenti di trasporto
- **Tabulati**: Report settimanali, scorte e anagrafica

#### 🔍 Tracciabilità e Qualità
- **Tracciatura Batterie**: Sistema completo di tracciatura batterie con generazione codici QR
- **Tracciatura Cavi**: Tracciabilità componenti cavi
- **Tracciatura Generale**: Sistema generico di tracciabilità prodotti
- **Controllo Qualità**: Gestione controlli qualità su campioni e produzione
- **Lista Tracce**: Storico e ricerca tracce
- **Gestione Reclami**: Sistema di gestione non conformità e reclami

#### 📦 Magazzino
- **Inventario**: Gestione inventario materiali con storico
- **Distinte Base**: Gestione BOM (Bill of Materials) prodotti finiti
- **Richiesta Materiali**: Sistema richiesta materiali per reparti (Pulsanti/Elettronica)
- **DDT Ingresso**: Caricamento DDT fornitori con OCR
- **Ricerca Materiali**: Ricerca avanzata materiali in ingresso
- **Debug OCR**: Validazione riconoscimento testo DDT

#### 🏷️ Gestione File e Documenti
- **Carica Foto**: Upload e gestione immagini prodotti
- **Lista Foto**: Galleria fotografica organizzata
- **Generazione Etichette**: Stampa etichette prodotti e barcode
- **Generazione Codici**: Sistema di generazione codici prodotto

#### 🛠️ Strumenti
- **Console**: Interfaccia amministrativa avanzata
- **Log**: Visualizzazione log di sistema
- **Stampa**: Sistema di stampa documenti e report

---

### 📊 REPORTS - Business Intelligence

Portale di analisi dati e reportistica avanzata.

#### Dashboard e Analytics:
- **Dashboard Principale**: Overview KPI aziendali
- **Suddivisione Dati**: Analisi dati per categorie
- **Statistiche**: Report statistici personalizzabili
- **Produzione**: Analytics su produzione
- **Ricerca**: Ricerca avanzata dati storici
- **Timbrature**: Report presenze e produttività

#### Report Produzione:
- **Controllo Prezzi**: Analisi prezzi articoli e marginalità
- **Controllo Prezzi Ordini Inseriti**: Verifica prezzi ordini in lavorazione
- **Anagrafica**: Report anagrafica articoli
- **Storico Prezzi Articolo**: Analisi storica prezzi
- **Analisi DDT**: Report DDT e spedizioni
- **Linee Ordine**: Dettaglio righe ordine

#### Strumenti Report:
- **Tools Consegne**: Report consegne
- **Totalizzatori**: Dashboard totalizzatori
- **Aree**: Analisi per aree aziendali

#### Export Dati:
- Export Excel di tutti i report
- Grafici interattivi
- Filtri avanzati personalizzabili

---

### ⏱️ TIMBRATURA - Rilevazione Presenze

Sistema di rilevazione presenze e monitoraggio attività.

#### Funzionalità:
- **Timbratura Presenze**: Interfaccia per timbratura entrata/uscita
- **Gestione Timbrature**: CRUD timbrature dipendenti
- **Upload File**: Import timbrature da file esterni
- **Report Presenze**: Report ore lavorate per dipendente
- **Integrazione KPI**: Collegamento con dashboard KPI

---

## 🔐 Gestione Permessi

Sistema di permessi basato su gruppi utenti:

- **Geko Admin**: Accesso completo a tutte le funzionalità
- **Geko**: Accesso standard produzione e magazzino
- **Customer**: Accesso limitato per clienti esterni

---

## 🗄️ Modelli Database Principali

### Produzione
- `Ordine` - Ordini clienti
- `Linea` - Righe ordine
- `Anagrafica` - Anagrafica articoli
- `DistintaBase` - Distinte base prodotti finiti
- `ComponenteDistinta` - Componenti distinte base
- `Inventario` - Giacenze magazzino
- `RichiesteMateriali` - Richieste materiali reparti
- `Tracciabilita` - Tracce prodotti
- `ControlloQlta` - Controlli qualità
- `Reclami` - Non conformità
- `DocumentiTrasporto` - DDT
- `DDTIngresso` - DDT fornitori
- `MaterialeIngresso` - Materiali da DDT fornitori

### Plan
- `WorkOrder` - Ordini di lavoro manutenzione
- `Asset` - Asset aziendali
- `Location` - Postazioni/reparti
- `Resource` - Risorse umane

### Timbratura
- `Timbratura` - Rilevazioni presenze

---

## 🚀 Caratteristiche Tecniche

### Stack Tecnologico:
- **Backend**: Django (Python)
- **Frontend**: Bootstrap 5, HTMX, jQuery
- **Database**: PostgreSQL/MySQL/SQLite
- **Chart**: Chart.js per grafici
- **Barcode**: JsBarcode per generazione barcode
- **OCR**: Tesseract OCR per riconoscimento testo DDT
- **Export**: openpyxl/xlsxwriter per Excel

### Funzionalità Avanzate:
- **HTMX**: Aggiornamenti dinamici senza reload pagina
- **OCR**: Riconoscimento automatico DDT
- **API REST**: Export dati via API
- **Email Automation**: Invio automatico email per richieste materiali
- **QR Code**: Generazione QR code per tracciabilità
- **Import/Export Excel**: Gestione massiva dati
- **Soft Delete**: Eliminazione logica dati
- **Audit Trail**: Tracciamento modifiche con utente e timestamp

---

## 📝 Note di Installazione

### Prerequisiti:
```bash
Python 3.8+
Django 4.0+
PostgreSQL (consigliato) o MySQL
```

### Setup:
```bash
# Clona repository
git clone <repository-url>

# Installa dipendenze
pip install -r requirements.txt

# Migrazioni database
python manage.py migrate

# Crea superuser
python manage.py createsuperuser

# Avvia server
python manage.py runserver
```

### Configurazione OCR (opzionale):
```bash
# Windows
Installa Tesseract da: https://github.com/UB-Mannheim/tesseract/wiki

# Linux
sudo apt-get install tesseract-ocr tesseract-ocr-ita
```

---

## 👥 Contributi

Per contribuire al progetto:
1. Fork del repository
2. Crea un branch per la feature (`git checkout -b feature/NuovaFeature`)
3. Commit delle modifiche (`git commit -am 'Aggiunta NuovaFeature'`)
4. Push del branch (`git push origin feature/NuovaFeature`)
5. Apri una Pull Request

---

## 📄 Licenza

Proprietario: Geko SRL

*"Se non si può misurare, non si può migliorare"*

---

## 📞 Supporto

Per supporto o informazioni contattare il team di sviluppo Geko SRL.