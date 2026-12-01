# Metodo

Gestione della **produzione** del **Fornitore** (l'azienda che usa Metodo) per uno o più **clienti
committenti**: ordini (commesse) importati da file o email, pianificazione dei reparti, spedizioni con bolla e
DDT, magazzino, tracciature, timbrature, report e comunicazione con i clienti tramite note. Django 5.2 LTS,
PostgreSQL, Celery, client desktop in Rust.

## Versioni e rami

| Ramo | Versione | Stato |
|---|---|---|
| `main` | **Metodo v3**: più clienti committenti, ognuno con ordini, impostazioni, funzioni, aree e timbrature propri | in sviluppo, in produzione |
| `v2` | Metodo v2: riscrittura completa del vecchio Metodo, un solo cliente | bloccato |
| `v1` | il vecchio Metodo (Django, app `Prod`, `Plan`, `Reports`, `Tickets`, `Timbratura`…) | archivio |
| `v1-main`, `v1-LanxessOre` | altri rami del vecchio Metodo | archivio |

Una base dati v2 passa a v3 con un normale aggiornamento (`sudo metodoconsole aggiorna`): i dati esistenti vanno
al cliente committente **predefinito**, creato da solo. L'analisi funzionale del vecchio Metodo, usata come
specifica della riscrittura, è in [`docs/analisi-metodo/`](docs/analisi-metodo/).

> **Messa in produzione** accanto al vecchio Metodo (dominio di prova, prelievo dei dati, allineamento,
> passaggio): [docs/messa-in-produzione.md](docs/messa-in-produzione.md). Script in [`produzione/`](produzione/),
> controllo del server con [MetodoConsole](MetodoConsole/README.md).

## Cosa fa

| Area | Contenuto |
|---|---|
| **Clienti committenti** (v3) | selettore del cliente in alto, utenti con i propri clienti, menu diviso per cliente, funzioni accese o spente per cliente, impostazioni per cliente |
| **Ordini** | chiave univoca per cliente, macchina a stati, azioni sulle righe, divisione, scadenze, agenda ordini e pulsanti |
| **Importazione ordini** | file TXT, casella email (una generale e una per cliente, o smistamento per mittente), anteprima del caricamento manuale, problemi da gestire |
| **Note** | comunicazione con il cliente, con notifica email |
| **Pianificazione e tabulati** | carico dei reparti sulla capacità, report email per cliente |
| **Spedizioni** | consegna con bolla, DDT del gestionale esterno con file tecnico, etichette; tracciati dei file configurabili |
| **Magazzino** | componenti, inventario, distinte base; richieste materiali e DDT in ingresso per cliente |
| **Tracciature** | controlli qualità, lotti, operazioni, foto e documenti (modelli configurabili, obbligatori per cliente) |
| **Timbrature** | postazioni (anche rapide per la fila di ingresso), lettori di badge, cartellino con giustificativi, presenti per area, costi per reparto; lavoratori e aree per cliente |
| **Ticket** | segnalazioni di produzione con tempi e cronologia |
| **Report** | dashboard, produttività (pezzi/ora, resa, efficienza anche per cliente), materiale per reparto, puntualità, efficienza per reparto, controllo prezzi |
| **Utilità** | importa ordini da file, errori di importazione, registro attività, ristampa etichette, annunci, scorporazione, cambia ordine, reparto degli articoli |
| **Amministrazione** | configurazione, lavori e report programmati, utenti e permessi, reparti, clienti committenti, aggiornamenti del client |
| **Allineamento con il vecchio Metodo** | prelievo e coesistenza: ordini, righe, consegne, note, tracce, timbrature, ticket |
| **MetodoConsole** | controllo del server: diagnostica, backup e ripristino, aggiornamento, allineamento automatico |
| **Client desktop** | browser dedicato (Windows e Debian/Ubuntu): schede, menu del tasto destro, scorciatoie, chat, aggiornamento automatico |

La sezione *Gestionale* di v2 (DDT di legge, fatture elettroniche) è stata eliminata: i DDT si emettono con il
gestionale esterno e Metodo ne invia il file tecnico.

## Clienti committenti (v3)

* **Ogni dato di un cliente porta il suo committente**: ordini e righe, consegne e DDT, richieste materiali e
  DDT in ingresso, lavoratori, postazioni e timbrature, correzioni delle ore. Lo stesso numero d'ordine può
  esistere per clienti diversi.
* **Chi vede cosa**: ogni utente ha i suoi clienti (*Utenti e permessi → Clienti con cui lavora*; un utente interno
  senza clienti li vede tutti). Il selettore in alto restringe tutte le pagine; un oggetto di un cliente non
  visibile risponde 404.
* **Impostazioni per cliente** (*Clienti committenti → Impostazioni*): produzione (resa oraria), ordini (serie
  Fast/Express), importazione e casella, note, indirizzi email, tracciati di bolla e file tecnico, flusso
  produttivo, magazzino. Il predefinito ha i valori generali; per gli altri un campo vuoto vale come il
  predefinito, salvo i dati che appartengono a un solo cliente (indirizzi, casella, serie).
* **Funzioni e clienti** (*Amministrazione → Funzioni e clienti*): a ogni voce di Produzione, Spedizioni,
  Magazzino, Report e Utilità si assegnano i clienti che la usano (`metodo/committenti/funzioni.py`). Le funzioni
  costruite sul processo di DMG (consegna, DDT, magazzino, alcune utilità) sono *specifiche di DMG*: di base accese
  solo per il predefinito. Chi lavora con più
  clienti trova le tendine del menu divise in una colonna per cliente.
* **Aree**: i reparti possono essere di uno o più clienti (vuoto = di tutti). Le ore timbrate nelle aree di un
  cliente sono sue; quelle di un'area condivisa si dividono in proporzione alle ore prodotte.
* **Schede**: il cliente scelto vale per tutta la sessione. Una scheda rimasta su un altro cliente avvisa e
  blocca le azioni finché non si ricarica.

## Regole di progetto

1. **Un ordine è identificato in modo univoco da `serie.numero.appendice.anno`.**
   Il vincolo è nel database (`ordine_chiave_unica`). L'appendice "nessuna" (`0`, vuota o
   NULL in Metodo) è sempre memorizzata come stringa vuota.
2. **Tutti i dati legati a un ordine lo referenziano con una ForeignKey** verso `Ordine`,
   mai ripetendo i quattro campi. Esempi: righe, note, storico scadenze, problemi di importazione.
   Lo stesso varrà per DDT, tracciabilità, controlli qualità, file e ticket.
   In Metodo questi dati si collegavano per stringhe, a volte con regex o `contains` sul solo
   numero, e mescolavano ordini di anni o serie diversi. La chiave in chiaro compare solo dove
   l'ordine non esiste ancora, ad esempio in un problema di importazione di un ordine scartato.
3. **Nessun segreto nel codice né nel database.** Le credenziali stanno nelle variabili
   d'ambiente (`.env`, vedi `.env.example`).
4. **La logica di business sta nei moduli `servizi.py`.** Le viste li chiamano soltanto.
   Ogni operazione è transazionale, blocca le righe che modifica e verifica i permessi lato server.
5. **Nessuna modifica di dati con GET.** Tutte le azioni sono POST con protezione CSRF.
6. **Ogni modifica a ordini, righe e parametri è storicizzata** con l'utente che l'ha fatta
   (django-simple-history).
7. **Ogni dato di un cliente porta il suo committente** e ogni elenco, servizio e accesso lo rispetta
   (`metodo/committenti/servizi.py`: `filtra`, `ids`, `oggetto_o_404`).

## Configurazione

La tabella chiave/valore `Configuration` del vecchio Metodo è stata divisa così.

| Cosa | Dove sta ora | Esempi |
|---|---|---|
| Infrastruttura | variabili d'ambiente (`.env`) | database, chiave segreta, server di posta di riserva |
| Impostazioni comuni | **Amministrazione → Configurazione** (registro tipizzato `configurazione/registro.py`, validazione e storico) | azienda e logo, server di posta (SMTP) con *Prova invio* e firma HTML, pianificazione, ticket, client desktop |
| Impostazioni per cliente | **Clienti committenti → Impostazioni** | resa oraria, serie Fast/Express, casella ordini (password **cifrata**, *Prova connessione*), indirizzi email, tracciati, flusso produttivo, magazzino |
| Funzioni per cliente | **Clienti committenti → Funzioni** | voci di menu accese o spente |
| Capacità dei reparti | campo `Reparto.soglia_ore_settimanali` | ex `SOGLIA_<AREA>` |
| Cursori tecnici | tabelle dedicate | ex `ID_EMAIL` → `StatoCasella` |

Le password (casella ordini, SMTP) sono salvate cifrate, mai mostrate né storicizzate.

Per importare la vecchia tabella: esportala dall'admin di Metodo in CSV o JSON, poi lancia

```bash
python manage.py importa_configurazione_metodo configuration.csv            # prova a secco
python manage.py importa_configurazione_metodo configuration.csv --applica
```

Le password non vengono importate: il comando dice in quale variabile d'ambiente metterle.

## Importazione ordini

* **Origini:** la casella IMAP (ogni 30 minuti, con un solo lettore alla volta: la casella generale, che
  smista per mittente, e quelle proprie dei clienti) oppure il caricamento manuale di file `.txt`, con anteprima
  e conferma (**Utilità → Importa ordini da file**). Ogni ordine è del cliente della casella o di quello scelto.
* **Ogni file viene conservato** con il suo esito. Un file identico a uno già importato viene saltato.
* **Ogni ordine del file è una fotografia completa** ed è applicato in una transazione propria.
  Il confronto avviene per numero di riga:
  * una riga nuova viene creata;
  * se cambiano solo quantità, prezzo o scadenza, la riga viene aggiornata;
  * se cambia l'articolo, la vecchia riga diventa "sostituita" e ne nasce una nuova;
  * una riga sparita dal file viene annullata.
* **Righe già in bolla:** non vengono mai toccate. Le differenze sono segnalate.
* **Ordini consegnati:** la reimportazione viene rifiutata, come in Metodo.
* **Righe illeggibili:** se un ordine ne ha anche una sola, non viene applicato, così nessuna riga
  viene annullata per errore. L'errore va tra i "problemi da gestire" e, se configurato, parte un'email.
* **Variazioni di scadenza:** finiscono tutte nello storico scadenze.
* **Allegati zip:** sono letti in memoria con limiti di dimensione. Non vengono più estratti in
  cartelle condivise, che esponevano al path traversal e allo zip-slip.

## Note e comunicazione con il cliente

* Una nota **condivisa** avvisa la controparte via email:
  * se la scrive il Fornitore, l'email va al Cliente;
  * se la scrive il Cliente, va al Fornitore.
* Una nota **interna** è visibile solo al Fornitore.
* Le email passano da una coda (`EmailInUscita`), salvata nella stessa transazione della nota e
  inviata in background con tentativi ripetuti. Se l'SMTP non risponde, la nota non si perde e
  l'utente non vede errori.
* Elenco ordini: un badge mostra le note non lette.
* Eliminazione: logica, ammessa solo all'autore o a un amministratore.

## Tracciati (file per il gestionale)

Il formato dei file esportati non è più scritto nel codice: si definisce in **Configurazione**
con un piccolo linguaggio, controllato al salvataggio, con anteprima e guida integrata.

```
nome: ReadyPro
codifica: cp1252
fine_riga: CRLF
nome_file: consegna{documento.selezione}-{documento.oggi|data:AAAAMMGG}

[ordine]
Riferimento |ordine {ordine.serie}.{ordine.numero}

[riga]
{riga.articolo}{riga.variante|senza:_|prefisso:.}||{riga.qta|intero}|PZ|{riga.prezzo|compatto|virgola}
```

Il linguaggio si usa oggi per:

* il **file bolla** della consegna (predefinito: ReadyPro, identico a Metodo);
* il **file tecnico DDT** (predefinito: formato di Metodo con codice Fornitore 3649, quantità
  decimali corrette).

## Consegna e DDT

* **Consegna:** è un'operazione POST, in una transazione con le righe bloccate durante
  l'operazione, quindi un doppio clic non consegna due volte.
  * Il file bolla è conservato e riscaricabile dallo storico.
  * Se il file non si può generare (es. un carattere non rappresentabile), non viene consegnato nulla.
* **Righe consegnate:** sono collegate alla riga d'ordine e quindi all'ordine. Restano in attesa di DDT.
* **DDT** (emesso dal gestionale esterno: in Metodo si registra numero e data):
  * numero + anno sono univoci; un DDT è di un solo cliente;
  * il file tecnico è generato con il tracciato, conservato e inviato tramite la coda email
    con allegato;
  * l'amministratore può reinviarlo.
* **Etichette:** stesso xlsx di Metodo. Il codice Fornitore della colonna I si configura e le date
  sono vere date.

## Magazzino

Metodo, come il vecchio Metodo, **non gestisce i movimenti di magazzino**: la giacenza è l'ultimo conteggio
d'inventario. Componenti, distinte e inventario sono comuni a tutti i clienti; richieste materiali e DDT in
ingresso sono di un cliente. Quando un materiale arriva con un DDT in ingresso (inserito a mano o importato), le
richieste aperte **dello stesso cliente** per lo stesso codice e variante, di qualsiasi reparto, vengono
**chiuse automaticamente**; sulla richiesta resta la riga del DDT che l'ha chiusa. La giacenza non cambia.

## Tracciature

Tutto ciò che si registra (controlli qualità, lotti, operazioni, foto e documenti) passa dal modulo
**Tracciatura** (`metodo.tracciatura`): modelli configurabili con campi tipizzati ed esito automatico.

* **Conversione delle vecchie funzioni** (migrazione `tracciatura 0002`, poi eliminazione in
  `tracciabilita 0005`):
  * i test qualità diventano modelli di categoria *Controllo qualità*;
  * i controlli a campione diventano i campi «campione» e «KO» (KO > 0 = non conforme), quelli di presenza
    campi Sì/No;
  * i controlli registrati diventano tracciature;
  * i file degli ordini diventano tracciature del modello *Foto e file dell'ordine*, senza spostare i file;
  * se lotto/busta era in uso, viene creato il modello *Lotto e busta*.

  La logica è in `metodo/tracciatura/da_qualita.py`, usata anche dall'importazione da Metodo.
* **Tracce**: anche le tracce (dell'archivio e quelle importate da Metodo, anche milioni) diventano
  tracciature del modello *Tracce (da Metodo)*, create a blocchi (migrazione `tracciatura 0003`, prelievo
  e importatore); l'archivio `metodo.tracciabilita` non ha più modelli né pagine.
* **Utente `metodo-sistema`**: autore dei dati storici senza operatore; disattivato, senza password
  utilizzabile e nascosto dall'elenco utenti.
* Non riportati da Metodo perché non più usati: reclami, test display, batterie (con i work order di
  ricarica), cavi e postazioni dei banchi di prova (API `insertTracciaCavi`), *Attiva produzione*.

## Permessi

Ogni funzione del sito è un permesso assegnabile al singolo utente dalla pagina **Amministrazione → Utenti e
permessi**, raggruppato per sezione (Produzione, Spedizioni, Magazzino, Tracciature, Timbrature, Report, Utilità,
Amministrazione). I permessi valgono insieme alle funzioni accese per il cliente: una voce compare solo se
l'utente ha il permesso e la funzione è accesa. I **profili** (Operatore, Caporeparto, Amministratore, Cliente) sono punti di partenza:
applicati a un utente, gli assegnano un insieme di permessi che poi si personalizza funzione per funzione.
Il catalogo delle funzioni è in `metodo/core/permessi.py`; un test controlla che ogni pagina richieda
login e permesso.

**Utenti e permessi** ha quattro permessi propri: *vedere*, *creare e modificare utenti*, *reimpostare le
password*, *assegnare permessi e profili*. Regole: si possono dare solo i permessi che si hanno; un utente
con più permessi di chi lo gestisce (o un superuser) si può solo vedere; non ci si può disattivare né togliersi
i permessi dell'area; il ruolo superuser lo cambia solo un superuser. Le password temporanee (generate,
mostrate una volta) e quelle dei nuovi utenti vanno cambiate al primo accesso; ognuno cambia la propria da
*Cambia password* nel menu utente. Ogni modifica finisce nello storico dell'utente.

Tutto si gestisce da Metodo: utenti, clienti committenti, reparti, modelli di tracciatura, articoli. L'admin di Django
(menu *Admin tecnico*, solo superuser) serve solo per interventi tecnici.

Da riga di comando: `python manage.py assegna_profilo <utente> Amministratore`.

Il gruppo **Cliente** indica solo l'identità: chi ne fa parte scrive le note come Cliente e non vede quelle
interne. Nella migrazione da Metodo i gruppi `Geko`, `GekoCapRep`, `Geko Admin` e `Customer` diventano i
profili Operatore, Caporeparto, Amministratore e Cliente (unione dei permessi se l'utente era in più gruppi).

## Migrazione dal vecchio Metodo

```bash
python manage.py migrate && python manage.py crea_ruoli
python manage.py importa_da_metodo --db postgres://utente:password@host/metodo            # prova a secco + report
python manage.py importa_da_metodo --db postgres://utente:password@host/metodo --applica
python manage.py importa_configurazione_metodo configuration.csv --applica
```

* **Lettura di Metodo:** in sola lettura, controllando prima che lo schema contenga le colonne necessarie.
* **Dati importati:**
  * utenti, con le stesse password e i gruppi convertiti nei nuovi ruoli;
  * reparti, ordini e righe;
  * note, segnate come già lette;
  * storico scadenze;
  * righe consegnate con i relativi DDT.
  * tracce, controlli qualità e file per ordine (come tracciature); reclami e test display
    non vengono importati. I file non vengono copiati: copia la cartella `file/` della cartella media di
    Metodo in `MEDIA_ROOT`.
* **Ordini duplicati in Metodo:** quelli con la stessa chiave vengono fusi in uno solo e segnalati nel report.

### Prelievo dal Metodo in produzione (grandi volumi)

`importa_da_metodo` lavora in un'unica transazione ed è adatto a database piccoli o copie locali.
Per leggere direttamente dal server di Metodo anni di produzione (milioni di righe) usa invece
`preleva_da_metodo`. Applica le stesse regole di conversione e produce lo stesso risultato, ma legge e salva
a blocchi:

```bash
export METODO_DB_URL='postgres://utente-sola-lettura:password@host:5432/metodo'   # niente password nella cronologia
python manage.py preleva_da_metodo --verifica        # connessione, schema e numero di record stimati
python manage.py preleva_da_metodo                   # avvia o riprende
python manage.py preleva_da_metodo --stato           # a che punto è
```

* **Rete:** ogni query legge al massimo `--blocco` record (default 2000) usando la chiave primaria, quindi
  resta breve e non va in timeout. Non resta aperta nessuna transazione lunga su Metodo. La banda è
  limitata a `--max-kb` KB/s (default 1024; `0` = nessun limite) e tra due query c'è una pausa di
  `--pausa` secondi. Per non disturbare Metodo in orario di lavoro: `--max-kb 256 --pausa 1`.
* **Interruzioni:**
  * ogni blocco viene salvato insieme al punto raggiunto, quindi si può interrompere in qualsiasi momento
    (Ctrl+C, caduta di rete, riavvio) e rilanciando lo stesso comando riparte da lì;
  * se Metodo non risponde, il comando ritenta da solo con attese crescenti (`--tentativi`, default 10);
  * due prelievi contemporanei non sono possibili.
* **Aggiornamenti (incrementale):**
  * rilanciato dopo giorni, legge solo i record nuovi. Il giorno del passaggio basta un ultimo lancio a
    Metodo fermo;
  * per ricaricare anche le modifiche ai record già presi (cambi di stato, DDT emessi dopo) usa
    `--ricomincia ordini righe consegne`;
  * gli ordini che esistono già in Metodo e non vengono dal vecchio Metodo non vengono modificati.
* **Allineamento (coesistenza):** finché il vecchio Metodo resta in uso, `preleva_da_metodo` (o
  `metodoconsole allinea`, anche in automatico ogni giorno con `--automatico HH:MM`) prende i record nuovi e
  rilegge gli ordini vivi dell'anno in corso (`--dal-anno` per quelli precedenti), con lavoratori, timbrature
  e ticket. I dati del vecchio Metodo vanno al cliente predefinito. I **reparti non si allineano**: si creano solo
  alla prima migrazione; dopo si gestiscono in Metodo, e un luogo del vecchio Metodo si collega al reparto con lo
  stesso codice o nome (altrimenti resta senza reparto).
* **Avvisi:** tutti gli avvisi vanno in un file con `--log prelievo.log`; a video ne compaiono solo i primi.
* **Volumi:**
  * in prova sono stati elaborati circa 6000 record al secondo, a circa 220 byte per riga d'ordine;
  * 6 milioni di righe sono circa 1,3 GB, cioè poco più di 20 minuti a 1 MB/s.
* **Da un computer con Metodo in Docker:**
  * `./preleva-da-metodo.sh` chiede i dati del server e del database di Metodo, apre il tunnel SSH, verifica e
    avvia il prelievo; alla fine chiude il tunnel;
  * le opzioni vengono passate al comando, es. `./preleva-da-metodo.sh --max-kb 256 --pausa 1`;
  * le risposte vengono ricordate per la volta successiva, le password no;
  * su Windows: `powershell -ExecutionPolicy Bypass -File .\preleva-da-metodo.ps1` (stesse domande; il tunnel si
    apre in una finestra di ssh in cui scrivere la password SSH, da lasciare aperta durante il prelievo).
* **Sul server (Docker):** usa MetodoConsole: `metodoconsole prelievo verifica`, poi `prelievo avvia`, e segui
  l'avanzamento con `prelievo log -f`. Il prelievo gira in un container dedicato e prima fa un backup.
  Dettagli e tunnel SSH sono nel README di MetodoConsole.

## Sviluppo

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env          # imposta DATABASE_URL verso un PostgreSQL locale
python manage.py migrate && python manage.py crea_ruoli && python manage.py configura_pianificazioni
python manage.py runserver
pytest                        # test (richiede PostgreSQL)
ruff check . && ruff format --check .
```

## Avvio rapido su un PC senza Docker (Windows)

Serve solo Python 3.12 o più recente (`winget install Python.Python.3.12`).

```powershell
git clone https://github.com/pietronitecnologie/metodo.git
cd metodo
powershell -ExecutionPolicy Bypass -File .\avvia-metodo-semplice.ps1
```

Lo script crea l'ambiente Python, genera `.env` con segreti casuali, usa un database **SQLite** in `dati\`,
crea l'utente `admin` (password stampata una sola volta) e avvia il server (waitress) su
`http://localhost:8000`: la finestra resta aperta finché Metodo è attivo. Per riavviarlo, rilancia lo script.

Per provarlo con **dati di prova realistici** (48 ordini importati da un file del Cliente, consegne,
DDT, note, tracce, controlli qualità, magazzino, annunci, ore lavorate e utenti `operatore`,
`caporeparto`, `cliente`) aggiungi `-DatiDiProva` (`--dati-di-prova` con lo script .sh), oppure
`python manage.py carica_dati_demo`. Funziona solo su un database senza ordini.

Limiti rispetto all'installazione Docker: niente lavori periodici (lettura automatica della casella
ordini e nuovi tentativi automatici delle email non riuscite; la casella si legge col pulsante in Importazione),
e un solo PC fa da server.
Per l'uso in produzione con più utenti preferisci Docker/PostgreSQL. Per fare il backup basta copiare `dati\`.

## Avvio rapido su un PC (Docker)

Serve solo [Docker Desktop](https://www.docker.com/products/docker-desktop/) avviato.

```powershell
git clone https://github.com/pietronitecnologie/metodo.git
cd metodo
powershell -ExecutionPolicy Bypass -File .\avvia-metodo.ps1
```

Su Linux/macOS: `./avvia-metodo.sh`. Lo script:

1. crea `.env` con chiavi e password casuali (solo la prima volta; uso in rete locale via http);
2. avvia database, Redis, web, worker e beat (`docker compose up -d --build`) e applica le migrazioni;
3. crea l'utente `admin` con una password casuale e la stampa **una sola volta**;
4. collega il client desktop a `http://localhost:8000` e lo apre (o apre il browser).

Gli altri PC della rete raggiungono Metodo su `http://<nome-del-pc>:8000`.
Fermare: `docker compose down` (i dati restano nei volumi). Riavviare: rilanciare lo script.

## Produzione (Docker)

```bash
cp .env.example .env          # compila tutti i valori
docker compose up -d --build  # web (gunicorn), worker Celery, beat, PostgreSQL, Redis
docker compose exec web python manage.py crea_amministratore
```

Sul server di produzione l'installazione, gli aggiornamenti (`sudo metodoconsole aggiorna`, che segue il ramo
`main`), i backup e l'allineamento si gestiscono con [MetodoConsole](MetodoConsole/README.md).
