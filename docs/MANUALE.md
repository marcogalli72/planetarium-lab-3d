# Planetarium Lab 3D (PL3D) · Manuale utente

Versione 1.0.0, 2026. Marco Galli ([ORCID 0009-0000-2569-1168](https://orcid.org/0009-0000-2569-1168)), Hit It Off.

*English version: [MANUAL.md](MANUAL.md).*

![Il Sistema Solare in Planetarium Lab 3D](immagini/01-sistema-solare.jpg)

Planetarium Lab 3D è un banco di esperimenti astronomici in tre dimensioni. Il programma gira sul computer dell'utente e si usa dal browser: un motore di calcolo scritto in Python, con le librerie scientifiche di riferimento (REBOUND, REBOUNDx, galpy, Astropy, Skyfield), calcola posizioni, orbite ed evoluzione delle stelle; l'interfaccia le mostra in una scena tridimensionale. Ogni grandezza nei pannelli riporta la sua fonte. Il programma è gratuito e contiene soltanto dati la cui licenza ne consente la ridistribuzione; i dati protetti si aggiungono come descritto al paragrafo 12.

Il manuale descrive l'installazione con Docker, la costruzione dai sorgenti, il cambio della porta e infine l'uso del programma. Le immagini mostrano l'interfaccia in inglese; nel testo i comandi sono indicati con il nome italiano, seguito da quello inglese fra parentesi quando serve a riconoscerli nelle figure.

## Indice

1. [Requisiti](#1-requisiti)
2. [Installazione](#2-installazione)
3. [Costruire l'immagine dai sorgenti](#3-costruire-limmagine-dai-sorgenti)
4. [Cambiare la porta](#4-cambiare-la-porta)
5. [L'interfaccia](#5-linterfaccia)
6. [Muoversi nella scena](#6-muoversi-nella-scena)
7. [Le viste: dal Sistema Solare all'Universo](#7-le-viste-dal-sistema-solare-alluniverso)
8. [Corpi celesti, ricerca e pannello dei dati](#8-corpi-celesti-ricerca-e-pannello-dei-dati)
9. [Tempo e simulazione](#9-tempo-e-simulazione)
10. [Esperimenti](#10-esperimenti)
11. [Misura, verifiche, lingua e informazioni](#11-misura-verifiche-lingua-e-informazioni)
12. [Dati inclusi, dati protetti e sostituti](#12-dati-inclusi-dati-protetti-e-sostituti)
13. [Licenza](#13-licenza)

## 1. Requisiti

| | |
|---|---|
| Sistema operativo | Windows 10 (22H2) o Windows 11 a 64 bit, macOS, Linux |
| Programmi da installare | Docker Desktop (Windows, macOS) o Docker Engine (Linux) |
| Spazio su disco | almeno 10 GB liberi |
| Memoria | 8 GB consigliati |
| Browser | Chrome, Edge, Firefox o Safari aggiornati, con WebGL 2 |
| Internet | per scaricare Docker Desktop e il programma; poi solo per aggiornare i cataloghi e per scaricare i dati protetti |

La scheda video deve supportare WebGL 2, presente in tutti i browser recenti. Il programma funziona senza rete, satelliti dei pianeti compresi; la rete serve soltanto per i pulsanti «Aggiorna i cataloghi» e «Scarica i dati dei satelliti» e per scaricare un dato protetto (paragrafo 12).

## 2. Installazione

Planetarium Lab 3D si distribuisce come immagine Docker già pronta: Docker lo esegue in un contenitore isolato, con le stesse librerie su ogni computer, e tutti i dati ridistribuibili sono inclusi. Le istruzioni passo passo per Windows, con l'installazione di Docker Desktop e i problemi frequenti, sono nel file **ISTRUZIONI.html** della cartella del programma; qui ne è riportata la sintesi.

### 2.1 Installare Docker Desktop (una sola volta)

1. Aprire [docs.docker.com/get-docker](https://docs.docker.com/get-docker/) e scaricare **Docker Desktop** per il proprio sistema.
2. Eseguire l'installazione accettando le impostazioni proposte. Su Windows l'installatore attiva WSL 2 se manca e può chiedere di riavviare il computer.
3. Avviare Docker Desktop e attendere che, in basso a sinistra nella sua finestra, compaia l'indicazione che il motore è in funzione («Engine running»).

Su Linux si installa Docker Engine con il plugin Compose seguendo la stessa pagina.

### 2.2 Scaricare Planetarium Lab 3D

1. Aprire la pagina del progetto su GitHub e la sezione **Releases** (https://github.com/marcogalli72/planetarium-lab-3d/releases).
2. Scaricare il file `planetarium-pro-1.0.0.zip` dall'ultima versione pubblicata.
3. Fare clic con il tasto destro sul file, scegliere **Estrai tutto** e indicare una cartella, per esempio `Documenti`. Si ottiene la cartella **Planetarium Lab 3D**, che si può spostare dove si preferisce.

La cartella contiene i file **1 - Installa Planetarium.bat**, **2 - Avvia Planetarium.bat**, **3 - Arresta Planetarium.bat** e **4 - Disinstalla Planetarium.bat**, le istruzioni **ISTRUZIONI.html**, l'archivio dell'immagine `planetarium-pro-1.0.0.tar.gz`, i file di impostazione `docker-compose.yml` e `.env`, la cartella `dati_aggiuntivi` (paragrafo 12), la licenza e i termini aggiuntivi.

### 2.3 Installare (una volta sola)

1. Con Docker Desktop in funzione, fare doppio clic su **1 - Installa Planetarium.bat**. Se Windows mostra l'avviso «Windows ha protetto il PC», scegliere **Ulteriori informazioni** e poi **Esegui comunque**.
2. La finestra nera carica in Docker l'immagine `planetarium-pro:1.0.0`; al termine, in uno-cinque minuti, mostra «Installazione completata».

### 2.4 Avviare e arrestare

- **Avviare:** doppio clic su **2 - Avvia Planetarium.bat**. Il browser si apre da solo all'indirizzo **http://localhost:1250**. Al primo avvio il programma prepara i dati in un volume di Docker, copiandoli dalla copia di riferimento contenuta nell'immagine dopo averne controllato le impronte SHA-256: effemeridi JPL DE440 e dei satelliti, cataloghi Gaia, GCNS e HYG, esopianeti, asteroidi e comete, nebulose. Non scarica nulla, ma richiede alcuni minuti; un messaggio in basso mostra l'avanzamento, e le viste che dipendono da un file ancora in preparazione lo segnalano e si attivano da sole quando è pronto.
- **Caricamento delle stelle:** a ogni apertura della pagina il browser riceve e disegna le stelle del vicinato solare e, nella vista della Galassia, quasi tre milioni di stelle di Gaia. Secondo il computer e la scheda video, il caricamento richiede da alcuni secondi ad alcuni minuti; nel frattempo la scena è già utilizzabile e le stelle compaiono man mano.
- **Arrestare:** doppio clic su **3 - Arresta Planetarium.bat**. I dati restano nel volume di Docker e gli avvii successivi richiedono pochi secondi.
- Il contenitore si riavvia da solo all'apertura di Docker Desktop, finché non viene arrestato.

Su macOS e Linux, da un terminale aperto nella cartella del programma:

```
docker load -i planetarium-pro-1.0.0.tar.gz
docker compose up -d
```

poi aprire **http://localhost:1250** nel browser; il primo comando si esegue una sola volta, e `docker compose stop` arresta il programma.

### 2.5 Disinstallare

1. Fare doppio clic su **4 - Disinstalla Planetarium.bat** e confermare con il tasto **S**: il programma e i suoi dati vengono tolti da Docker.
2. Cancellare la cartella **Planetarium Lab 3D**.

## 3. Costruire l'immagine dai sorgenti

Chi preferisce costruire l'immagine dal codice scarica il repository dalla pagina del progetto (pulsante **Code**, **Download ZIP**, oppure con Git) e, nella sua cartella, esegue:

```
docker compose up -d --build
```

Su Windows basta un doppio clic su **Avvia Planetarium.bat** della cartella del repository. La prima costruzione richiede alcuni minuti, perché scarica le librerie e compila REBOUND e REBOUNDx. I file grandi della copia di riferimento dei dati non sono nel repository: al primo avvio il programma li prende dal record Zenodo indicato in `dati_base/elenco.json` oppure, in sua assenza, dalle fonti originali, e li controlla in entrambi i casi (`strumenti/ZENODO.md`).

## 4. Cambiare la porta

Il programma risponde sulla porta **1250** del computer. Se un altro programma la occupa già, l'avvio non riesce e la finestra nera lo segnala citando la porta. In questo caso si sceglie un'altra porta:

1. Arrestare il programma, se è in funzione.
2. Nella cartella del programma aprire il file **`.env`** con il Blocco note (tasto destro, **Apri con**, **Blocco note**).
3. Sostituire il numero nella riga `PORTA=1250` con una porta libera, per esempio:

   ```
   PORTA=1260
   ```

4. Salvare il file e fare di nuovo doppio clic su **2 - Avvia Planetarium.bat**. Il browser si apre al nuovo indirizzo, in questo esempio **http://localhost:1260**.

Per sapere se una porta è già occupata, in PowerShell:

```
Get-NetTCPConnection -LocalPort 1250 -ErrorAction SilentlyContinue
```

Se il comando non stampa nulla, la porta è libera. Conviene scegliere un numero fra 1024 e 49151 non usato da altri programmi.

Su macOS e Linux si modifica lo stesso file `.env` (nel Finder di macOS i file che iniziano con un punto si mostrano con Comando, Maiuscole e punto), poi si esegue `docker compose up -d`. All'interno del contenitore la porta resta 1240: cambia soltanto quella del computer.

## 5. L'interfaccia

![Saturno con il pannello dei dati](immagini/02-saturno.jpg)

L'interfaccia ha tre parti.

**La barra in alto**, da sinistra a destra:

| Comando | A cosa serve |
|---|---|
| Campo di ricerca | trova pianeti, satelliti, asteroidi, comete, stelle, nebulose e galassie per nome (paragrafo 8) |
| Esperimenti (Experiments) | apre il riquadro degli esperimenti (paragrafo 10) |
| Misura (Measure) | misura la distanza fra due corpi (paragrafo 11) |
| Sistema Solare, Galassia, Gruppo Locale, Universo | portano la vista alle quattro scale (paragrafo 7) |
| Dimensioni (Size) | ingrandisce pianeti e satelliti di 10 o di 100 volte per renderli visibili; «Reali» li mostra in scala |
| Verifiche (Checks) | apre i confronti con i riferimenti esterni e l'elenco dei dati (paragrafo 11) |
| IT, EN | lingua dell'interfaccia |
| Info | nome, versione, autore, licenza, dati inclusi e dati protetti (paragrafo 12) |

**La scena**, al centro, con il pulsante **Solo navigazione** in alto a sinistra e il pannello dei dati a destra quando un corpo è selezionato. Quando le dimensioni sono ingrandite, un avviso giallo ricorda che il disegno non è in scala, mentre misure e dati restano veri.

**La barra in basso**: verso del tempo e avvio della simulazione, velocità, caselle per satelliti, scie, zona abitabile, bracci e barra della Via Lattea, filtro delle nebulose, riquadro di asteroidi e comete, magnitudine limite delle stelle, data e ora in UTC con i pulsanti **Vai** e **Adesso**.

## 6. Muoversi nella scena

### Mouse e touchpad

| Azione | Effetto |
|---|---|
| Trascinare con il tasto sinistro | ruotare la vista attorno al centro |
| Trascinare con il tasto destro (o con entrambi) | spostarsi di lato |
| Rotella | avvicinarsi e allontanarsi |
| Clic fermo su un corpo | aprire il pannello dei suoi dati |
| Doppio clic su un corpo | volare fino al corpo e seguirlo |

Un clic seleziona soltanto se il puntatore resta fermo: se si sposta di più di 8 pixel fra pressione e rilascio, il gesto conta come trascinamento e non seleziona nulla. Sulla scena non compare il menu del browser.

### Tastiera

| Tasti | Effetto |
|---|---|
| Frecce | ruotare |
| Maiuscole e frecce | spostarsi di lato |
| + e −, oppure Pag su e Pag giù | avvicinarsi e allontanarsi |
| Barra spaziatrice | avviare o fermare la simulazione |

Il movimento continua finché il tasto resta premuto. I tasti non agiscono mentre si scrive in un campo o quando è aperta una finestra.

### Solo navigazione

Il pulsante **Solo navigazione**, in alto a sinistra, rende la scena insensibile ai clic: si può ruotare, spostarsi e ingrandire senza selezionare per errore stelle o pianeti, cosa utile soprattutto con il touchpad. In questa modalità si sceglie un corpo con la ricerca. Il browser ricorda la scelta per le volte successive; un secondo clic sul pulsante la disattiva. Fermando il puntatore sul pulsante compaiono lo stato della modalità e i comandi di mouse e tastiera.

## 7. Le viste: dal Sistema Solare all'Universo

I quattro pulsanti della barra in alto portano la vista a scale diverse, ciascuna con il suo modello fisico, indicato nel pannello che si apre.

**Sistema Solare.** Sole, pianeti, satelliti, pianeti nani, asteroidi e comete alle posizioni delle effemeridi JPL DE440 per la data indicata. Le stelle del vicinato solare (catalogo Gaia delle stelle vicine e HYG) fanno da sfondo e si possono selezionare; il cursore «Stelle fino a magnitudine» decide quante se ne disegnano.

**Galassia.** La Via Lattea con quasi tre milioni di stelle di Gaia DR3, il modello di massa di McMillan (2017), la curva di rotazione e l'orbita del Sole. La casella **Bracci e barra** mostra i bracci a spirale (Reid e colleghi, 2019) e la barra centrale (Wegg e colleghi, 2015).

![La Via Lattea con bracci e barra](immagini/03-galassia.jpg)

**Gruppo Locale.** Via Lattea, Andromeda, la galassia del Triangolo e la Grande Nube di Magellano, con 2500 realizzazioni Monte Carlo dalle incertezze delle misure (metodo di Sawala e colleghi, 2025): il pannello mostra la probabilità di fusione con Andromeda nei prossimi 10 miliardi di anni e il suo andamento nel tempo.

![Il Gruppo Locale e la probabilità di fusione con Andromeda](immagini/04-gruppo-locale.jpg)

**Universo.** L'espansione cosmica con il modello ΛCDM di Planck 2018 o con l'energia oscura variabile di DESI DR2: fattore di scala nel tempo, età dell'universo, costante di Hubble e parametro di decelerazione.

![L'espansione dell'Universo](immagini/05-universo.jpg)

Le **nebulose** si mostrano tutte o per tipo con il menu **Nebulose** della barra in basso; «nessuna» le nasconde. Il programma include 707 nebulose della Via Lattea dal catalogo OpenNGC e dai resti di supernova di Ranasinghe e Leahy (2023): regioni a emissione, nebulose a riflessione, oscure, planetarie, resti di supernova e nebulose diffuse, cioè quelle che OpenNGC non distingue fra emissione e riflessione. Le 287 nebulose con una distanza misurata occupano il loro posto nello spazio; le altre sono disegnate come direzioni sul cielo visto dal Sole. Con i cataloghi protetti installati (paragrafo 12) le nebulose sono circa 7300.

## 8. Corpi celesti, ricerca e pannello dei dati

Per aprire i dati di un corpo:

1. scrivere il nome nel campo di ricerca in alto (per esempio «Saturno», «Sirio», «Nebulosa di Orione», «Andromeda») e scegliere il risultato; le stelle più note si trovano sia con il nome italiano sia con il nome internazionale dei cataloghi («Sirio» e «Sirius»); oppure
2. fare clic sul corpo nella scena (con «Solo navigazione» spento).

Il pannello a destra raccoglie proprietà fisiche, orbita, posizione all'istante indicato e, per i pianeti, la mappa della superficie. Ogni valore ha accanto la sua fonte. Le etichette colorate dicono di che dato si tratta: **dato misurato** per i valori delle osservazioni, **modello** per i valori calcolati da un modello fisico, **indicativa** per le parti soltanto illustrative, come l'aspetto di alcune superfici. Il pulsante × chiude il pannello.

Il riquadro **Asteroidi e comete** sceglie quali piccoli corpi mostrare: maggiori, fascia principale, comete principali, tutte le comete, numerati, non numerati, con le loro orbite note.

## 9. Tempo e simulazione

- **Data:** si scrive data e ora (UTC) nella barra in basso e si preme **Vai**; **Adesso** torna all'istante presente. Le effemeridi coprono gli anni dal 1849 al 2150.
- **Simulazione:** il pulsante ▶ (o la barra spaziatrice) avvia il motore a N corpi REBOUND; il pulsante accanto inverte il verso del tempo.
- **Velocità:** il menu imposta quanto tempo simulato scorre in un secondo reale, dal tempo reale a 100 anni al secondo; negli esperimenti di evoluzione stellare si arriva a un miliardo di anni al secondo, con il cambio di metodo dichiarato a schermo.
- **Scie** disegna la traccia dei corpi; **Satelliti** aggiunge i 18 satelliti maggiori, con gli stati iniziali dalle effemeridi dei satelliti del JPL (JUP365, SAT441, URA184, NEP098, PLU060, dal 1849 al 2150), già incluse nel programma; **Zona abitabile** mostra la fascia attorno al Sole in cui l'acqua può essere liquida (Kopparapu e colleghi, 2014).

## 10. Esperimenti

![Il riquadro degli esperimenti](immagini/06-esperimenti.jpg)

Il pulsante **Esperimenti** apre il riquadro a sinistra. Ogni esperimento parte dalle posizioni reali alla data indicata; con il confronto attivo, il Sistema Solare reale resta disegnato a tratteggio.

**Fisica.** Relatività generale, schiacciamento dei corpi (J2 e J4) e maree della Terra si accendono e si spengono per vederne l'effetto.

**Corpi modificati.** Selezionato un corpo, la sezione «Esperimento» del suo pannello permette di cambiarne massa, raggio e orbita. **Avvia l'esperimento** applica le modifiche; **Torna alla fisica reale** le annulla.

**Evoluzione stellare.** Il Sole segue la sua traccia evolutiva fino alla nana bianca; si può scegliere una massa iniziale diversa. Le tracce si calcolano con le formule SSE di Hurley, Pols e Tout (2000), oppure si leggono dalle tracce MIST quando sono installate (paragrafo 12); il modello in uso è indicato nel pannello.

**Scenari.** Uno scenario si salva in un file, si riapre e si esporta in un notebook Python che lo ricalcola con REBOUND.

**Esperimenti guidati:**

| Esperimento | Che cosa mostra |
|---|---|
| Apophis nel 2029 | il passaggio ravvicinato dell'asteroide accanto alla Terra il 13 aprile 2029, con una spinta a scelta |
| Lacune di Kirkwood | i vuoti nella fascia degli asteroidi in corrispondenza delle risonanze con Giove |
| Gliese 710 nella nube di Oort | il passaggio della stella fra circa 1,29 milioni di anni e il suo effetto su 10.000 comete |
| Pianeta Nove | l'ipotesi di Batygin e Brown, l'obiezione di Napier e colleghi e la misura sui transnettuniani lontani |
| Dalla stella al buco nero | l'evoluzione di una stella massiccia e la massa del residuo |
| L'orizzonte degli eventi | l'immagine di un buco nero calcolata raggio per raggio |
| Dalla nebulosa alle stelle | la nascita di un ammasso da una nube di gas (versione illustrativa) |

**L'orizzonte degli eventi.** Ogni pixel è un raggio di luce seguito all'indietro nello spaziotempo di Schwarzschild, fino all'orizzonte, al disco di accrescimento o al cielo vero. Si scelgono buco nero, distanza dell'osservatore, inclinazione e disco; la tabella riporta le scale fisiche per la massa scelta.

![L'orizzonte degli eventi](immagini/07-orizzonte-eventi.jpg)

**Dalla stella al buco nero.** Si sceglie la massa iniziale e si preme **Avvia**: la stella segue la sua traccia evolutiva (SSE o MIST) nel diagramma di Hertzsprung e Russell fino al collasso, e la massa del residuo segue le prescrizioni di Fryer e colleghi (2012). Il cursore sotto i comandi permette di muoversi lungo l'evoluzione.

![Dalla stella al buco nero](immagini/08-stella-buco-nero.jpg)

**Dalla nebulosa alle stelle.** Si scelgono massa, temperatura e densità della nube ed efficienza di formazione. Se la nube supera la massa di Jeans si contrae nel tempo di caduta libera; le stelle nascono con la funzione di massa di Kroupa e ciascuna segue la sua traccia evolutiva (SSE o MIST). Sono calcolati la massa di Jeans, il tempo di caduta libera, le masse e l'evoluzione delle stelle; sono illustrativi, e dichiarati come tali, i tempi di nascita, le posizioni e la dispersione del gas.

![Dalla nebulosa alle stelle](immagini/09-nebulosa-stelle.jpg)

## 11. Misura, verifiche, lingua e informazioni

**Misura.** Il pulsante apre la misura della distanza fra due corpi: si scelgono dai menu oppure facendo clic sui nomi nella scena; il clic riempie il campo evidenziato. La distanza è quella geometrica fra i centri all'istante indicato.

**Verifiche.** La finestra confronta i risultati del programma con riferimenti esterni (JPL Horizons, NASA, IAU e letteratura), ciascuno con la soglia fissata prima del confronto, e li esegue a richiesta. La sezione «Dati e fonti» elenca i file in uso con origine, impronta SHA-256 e licenza; il pulsante **Aggiorna i cataloghi** li riscarica dalle fonti e sostituisce un file solo se il nuovo supera i controlli; il pulsante **Scarica i dati dei satelliti** riscarica dal JPL le effemeridi dei satelliti (circa 575 MB) con la stessa regola.

**Lingua.** I pulsanti **IT** ed **EN** cambiano la lingua dell'interfaccia; il browser la ricorda.

**Info.** La finestra riporta nome, versione, anno, autore con ORCID, gruppo di ricerca e licenza, l'elenco dei dati inclusi con le loro licenze e la sezione dei dati protetti, descritta al paragrafo 12.

![La finestra Info](immagini/10-info.jpg)

## 12. Dati inclusi, dati protetti e sostituti

Planetarium Lab 3D è gratuito e contiene soltanto dati la cui licenza ne consente la ridistribuzione: effemeridi e piccoli corpi del JPL, cataloghi Gaia dell'ESA, HYG, NASA Exoplanet Archive, nebulose di OpenNGC e resti di supernova di Ranasinghe e Leahy (2023). L'elenco, con le licenze e le citazioni, è nella finestra Info e nel file `dati_base/LICENZE_DATI.md`.

Tre insiemi di dati non hanno una licenza che ne consenta la ridistribuzione e non sono inclusi. Il programma li sostituisce con modelli e cataloghi aperti, e ogni funzione resta disponibile:

| Dato protetto | Titolare | Sostituto in uso quando il dato manca |
|---|---|---|
| Tracce evolutive MIST v1.2 | MIST (J. Choi, A. Dotter e colleghi), mist.science | formule SSE di Hurley, Pols e Tout (2000) nel codice di COSMIC (licenza MIT), fino a 150 masse solari |
| Sequenza delle nane di Pecaut e Mamajek | E. E. Mamajek | temperatura dal colore Gaia con la relazione di Casagrande e colleghi (2021), raccordata alle mediane delle temperature GSP-Phot di Gaia DR3 per le stelle più calde e più fredde; formula di Ballesteros (2012) per il colore B − V delle stelle solo Hipparcos |
| Cataloghi delle nebulose (WISE, Magakian, Lynds, HASH, Chornay e Walton, Gonzalez-Santamaria e colleghi, Green, Kuhn e colleghi) | autori dei cataloghi, distribuiti dal servizio VizieR del CDS | OpenNGC (CC BY-SA 4.0) e resti di supernova di Ranasinghe e Leahy (2023, CC BY 4.0): 707 nebulose, 287 con distanza, invece di circa 7300 |

Quando un dato protetto è installato, il programma lo usa al posto del sostituto; i pannelli, gli esperimenti e le verifiche indicano il modello o il catalogo in uso. La verifica delle distanze delle nebulose planetarie confronta due cataloghi protetti e si esegue soltanto quando sono installati.

### 12.1 Installare un dato protetto

Chi ottiene l'autorizzazione del titolare dei diritti installa il dato in uno dei due modi seguenti. In entrambi il programma riconosce gli originali dal formato e dall'impronta SHA-256 della versione pubblicata, li controlla e li integra senza altri passaggi.

1. **Con il pulsante.** Nella finestra Info, sezione «Dati protetti», premere **Ho l'autorizzazione: scarica e installa** accanto al dato. La finestra che si apre riporta la dichiarazione legale; il pulsante **Scarica e installa** si attiva dopo aver spuntato la casella «Dichiaro di disporre dell'autorizzazione del titolare dei diritti per acquisire e usare questo dato». Il programma scarica gli originali dalla fonte del titolare nella cartella dei dati aggiuntivi e li integra; l'avanzamento compare nella stessa sezione.
2. **Con la cartella.** Copiare gli originali ricevuti dal titolare nella cartella `dati_aggiuntivi`, accanto ai file di avvio. Il programma li cerca a ogni avvio; per integrarli subito si preme **Cerca nella cartella** nella finestra Info. Se di un insieme mancano alcuni file, la finestra indica quali; un file diverso dalla versione attesa è segnalato come non riconosciuto e non blocca nulla.

### 12.2 Dichiarazione legale

> Planetarium Lab 3D è distribuito gratuitamente con licenza GPL-3.0 e include esclusivamente dati la cui licenza ne consente la ridistribuzione. I dati della missione Gaia dell'Agenzia Spaziale Europea sono inclusi nel rispetto della licenza CC BY-NC 3.0 IGO, che ne consente l'uso per finalità non commerciali; ogni uso commerciale, anche indiretto, richiede l'autorizzazione preventiva dell'ESA.
>
> I dati indicati come «protetti» non sono inclusi nel programma né forniti dai suoi autori, che si limitano a indicare la fonte presso la quale il titolare li rende disponibili. L'acquisizione, lo scaricamento e l'utilizzo di tali dati sono subordinati all'autorizzazione dei rispettivi titolari dei diritti, che l'utente è tenuto a ottenere preventivamente, a propria cura e sotto la propria esclusiva responsabilità. Avviando lo scaricamento o depositando un dato protetto nella cartella dei dati aggiuntivi, l'utente dichiara di disporre di tale autorizzazione.
>
> Gli autori del programma declinano ogni responsabilità per acquisizioni, scaricamenti o utilizzi di dati protetti effettuati in assenza dell'autorizzazione dei titolari o in violazione delle condizioni da essi stabilite.

## 13. Licenza

Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off. Planetarium Lab 3D è distribuito con la GNU General Public License 3.0 (file `LICENSE`), la licenza di REBOUND e REBOUNDx, con i termini aggiuntivi della sezione 7 (file `TERMINI_AGGIUNTIVI.md`): l'attribuzione va conservata, le versioni modificate vanno dichiarate e portano un nome diverso, e i nomi «Planetarium Lab 3D», «PL3D», «Hit It Off» e il logo restano riservati. La versione ufficiale è soltanto quella pubblicata dall'autore. Il codice SSE di COSMIC e i coefficienti della relazione di Casagrande dal codice colte sono distribuiti con licenza MIT. Le licenze dei dati sono in `dati_base/LICENZE_DATI.md`.
