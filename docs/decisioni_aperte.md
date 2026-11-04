# Decisioni aperte e scelte da motivare

Registro delle questioni da risolvere più avanti, con il contesto per decidere.
Quando una decisione viene presa, si sposta nella sezione "Decise" con la motivazione.

## Aperte

### 1. Stazioni Waterbase senza coordinate (20/10/2026)
- **Problema:** 7.874 stazioni (9,3 milioni di misure di pesticidi, ~25%) non hanno coordinate
  pubbliche; 7.200 sono classificate come riservate. Concentrate in Francia (31% delle sue misure),
  Slovacchia (94%), Belgio (41%).
- **Elemento utile:** 7.597 di queste indicano il corpo idrico di appartenenza (`corpo_idrico`).
- **Idea (Salvatore):** non collocarle in un punto, ma fare valutazioni più generiche
  "lungo il fiume di riferimento", cioè attribuire la misura al corpo idrico (tratto di fiume,
  lago, falda) e da lì alle celle che quel corpo idrico attraversa.
- **Da verificare:** disponibilità delle geometrie dei corpi idrici (WISE WFD spatial data dell'EEA),
  e come pesare una misura distribuita su più celle (es. quota di lunghezza del fiume nella cella).
- **Alternativa minima:** escluderle dall'aggregazione spaziale e dichiararne il peso.

### 2. Acque costiere e di transizione (Waterbase)
- ~770.000 misure in acque costiere (CW), di transizione (TW) e territoriali (TeW).
- Proposta: escluderle dall'aggregazione per cella (lontane dagli habitat delle lucciole),
  tenendo fiumi (RW), laghi (LW) e falde (GW).

### 3. Sovrapposizione tra misure singole e medie annuali (Waterbase)
- 393.521 combinazioni stazione–sostanza–anno presenti in entrambe le tabelle, quasi tutte
  prima del 2013 (FR, IT soprattutto), nonostante l'EEA dichiari che non si sovrappongono.
- Proposta (come la metodologia EEA): prevalgono le misure singole, la media annuale si scarta.

### 4. Indicatore principale per i pesticidi misurati
- Il 94% delle misure è sotto il limite di quantificazione.
- Proposta: usare come indicatore principale la **frequenza di rilevamento** (quota di campioni
  sopra il LOQ) e i **superamenti delle soglie EQS**, con la concentrazione media (LOQ/2 per i
  valori sotto soglia) come indicatore secondario.

### 5. Stime USGS per contea: quale stima e quali anni (20/10/2026)
- Due stime per ogni composto, contea e anno: bassa (EPEST_LOW_KG) e alta (EPEST_HIGH_KG).
  Circa un terzo delle righe ha la stima bassa vuota (nessun dato d'indagine per quella zona):
  vuoto non equivale a zero.
- Il 2019 preliminare contiene solo 69 composti (contro ~400 degli anni precedenti) e un totale
  di 305 milioni di kg contro 492 del 2018: non è confrontabile con la serie.
- Dal 2015 le stime escludono i semi conciati: discontinuità da dichiarare.
- Proposta: serie principale 1992–2018 con la stima alta (sempre presente), stima bassa come
  verifica; 2019 escluso dalle serie o limitato ai 69 composti presenti in tutti gli anni;
  integrare le stime definitive 2018–2022 se pubblicate (previste per dicembre 2026).

### 6. Water Quality Portal: dati USGS dopo marzo 2024 (21/10/2026)
- Scaricato dal servizio legacy (WQX 2.2), che non contiene le misure USGS (NWIS) aggiunte dopo
  l'11/03/2024; le misure di EPA e agenzie statali (STORET) arrivano al 2025.
- Il servizio WQX 3.0 (beta) non ha restituito conteggi nella ricognizione.
- Opzioni: dichiarare il buco (meno di 2 anni su 36, solo USGS) oppure integrare con un download
  WQX 3.0 limitato a USGS, aprile 2024 – dicembre 2025.
- Nota tecnica: per Oregon e Virginia il servizio "Station" del portale interrompe sempre la
  connessione; le stazioni sono state richieste per identificativo (ricavato dalle misure), a lotti.

### 7. Water Quality Portal: sostanze, coordinate, categorie (21/10/2026)
- 815 sostanze nel gruppo "Organics, Pesticide"; 188 abbinate all'elenco EEA (per nome o sinonimo),
  pari a 10,0 M misure su 19,7 M. Per i confronti tra continenti si usano solo le abbinate;
  per le analisi sugli USA tutte. L'abbinamento è in processed/wqp/sostanze_wqp.csv e si può
  migliorare (es. carbaryl, phorate, methyl parathion non sono nell'elenco EEA: vietati o non
  considerati in UE).
- 8.506 stazioni (10%) hanno datum delle coordinate sconosciuto: errore di posizione tipicamente
  di decine di metri, trascurabile rispetto a celle di ~250 km²; da dichiarare.
- 550.521 misure da stazioni di tipo "altro" (es. deflusso superficiale, sorgenti non classificate):
  da decidere se includerle; zone umide (WE, 36.768 misure) tenute separate.
- Circa 1.500 misure con unità di massa ("ug", "ng") invece di concentrazione: da escludere
  nell'aggregazione.
- **Codifiche di "non rilevato" (04/11/2026, risolto):** la prima pulizia contava come rilevate 1,16 milioni di
  misure che non lo erano. Erano scritte con un valore zero o negativo, oppure con il codice U nel qualificatore
  (stato di Washington) o nei commenti (Florida). Lo script 09 ora le riconosce; per entrambi i continenti
  "rilevata" significa "quantificata almeno al limite del laboratorio". Dettagli in `docs/diario_mongodb.md`.

### 9. Allineare il lavoro sulla luce e sul suolo (script 20–22) con le celle H3 (22/10/2026)
- Gli script 20–22 misurano luce (NASA Black Marble VNP46A4) e suolo (ESA WorldCover 2021, Hansen
  Global Forest Change) nel pixel di circa 500 m di ogni osservazione di lucciola.
- **Limite:** misurano solo dove una lucciola è stata vista. Per confrontare zone con e senza
  osservazioni (e per la correzione dello sforzo) servono i valori su tutta l'area di studio.
- **Proposta:** due livelli spaziali.
  - Celle H3 risoluzione 5 come unità di analisi, con luce e suolo calcolati su tutto il territorio
    (tessere Black Marble complete, aggregate per cella).
  - Pixel da 500 m come dettaglio della singola osservazione.
  - In MongoDB e Neo4j le due scale sono collegate (osservazione → cella).
- **Da fare:**
  - manifest (fonte, data, versione, sha256) per Black Marble, WorldCover e Hansen, come per le altre fonti
    (requisito 15);
  - anni allineati al periodo D1 (gli script usano ancora 2012–2024 come predefinito).
- **WorldCover è disponibile solo per il 2021:** per il cambiamento nel tempo servono Hansen (annuale) e,
  se necessario, MODIS (annuale, account NASA Earthdata già disponibile).

## Decise

### D1. Periodo principale: valutazione A, 2012–2023, solo dati reali (21/10/2026)
- **Scelta:** analisi principale 2012–2023 in due sottoperiodi di sei anni, 2012–2017 e 2018–2023.
- **Motivazione:** è il periodo in cui tutte le variabili principali sono presenti sia negli USA sia in Europa.
  La luce notturna viene da un'unica serie satellitare (VIIRS / NASA Black Marble, dal 2012). Le lucciole negli
  USA sono 3.704 record nel 2012–2017 e 19.030 nel 2018–2023 (dopo l'esclusione del Canada, D3):
  bastano per i sottoperiodi, non per un'analisi anno per anno prima del 2018. Il confine al 2018 coincide con CORINE 2018 e con l'interruzione di Firefly Watch
  nel 2017. Il 2024 e il 2025 sono esclusi perché incompleti in più fonti.
- **Dettagli:** docs/Nota_periodo_di_studio.pdf (v3), sezioni 2–4.
- **Stato:** da sottoporre alla docente insieme alla proposta.

### D2. Estensione: valutazione B, 2001–2023, dati reali con integrazione dichiarata (21/10/2026)
- **Scelta:** valutazione di sensibilità 2001–2023 in quattro sottoperiodi: 2001–2006, 2007–2011,
  2012–2017, 2018–2023, allineati a CORINE 2000/2006/2012/2018. Si lavora prima su A; B si aggiunge come estensione.
- **Motivazione:** verificare se le differenze tra i due sottoperiodi di A fanno parte di una tendenza più lunga.
  Il requisito 9 ammette dati sintetici solo a integrazione di quelli reali, con giustificazione.
- **Regole:**
  - **Lucciole mai stimate:** solo osservazioni reali. Una cella senza osservazioni è "non osservata", non "senza lucciole".
  - **Celle più grandi negli USA:** per B le lucciole statunitensi si aggregano a H3 risoluzione 3
    (circa 12.400 km²), perché prima del 2012 ci sono 1.457 (2001–2006) e 1.066 (2007–2011) record. L'Europa resta a risoluzione 5.
  - **Fonti reali alternative, dove esistono:**
    - luce: serie armonizzata NPP-VIIRS-like 2000–2023 (Chen et al., ESSD 2021, CC0);
    - uso del suolo: MODIS dal 2001 e CORINE 2000 e 2006.
  - **Stime solo per le pressioni e solo per coppia cella–sottoperiodo:**
    - pesticidi applicati USA 2019–2023: valori 2018 scalati con l'andamento FAOSTAT degli USA, oppure le stime
      definitive USGS se pubblicate;
    - pesticidi misurati in Europa: interpolazione lineare solo tra due sottoperiodi con dati reali, senza estrapolazione.
  - **Limite:** se per una variabile, in un continente, più del 30% delle coppie cella–sottoperiodo sarebbe stimato,
    quella variabile esce da B per quel continente.
  - **Provenienza:** ogni valore di pressione ha i campi `origine` (misurato / fonte_alternativa / imputato),
    `metodo` e `basato_su`. Sono attributi dei sotto-documenti in MongoDB e proprietà delle relazioni in Neo4j.
  - **Riproducibilità:** le stime sono generate da uno script dedicato, salvate in file separati in processed/,
    e raw/ non viene toccato.
- **Risultati presentati:**
  - A;
  - B-reali (escluse le coppie con valori imputati);
  - B-integrata;
  - controllo VIIRS contro serie armonizzata sul 2012–2023.
  
  Una conclusione è solida solo se ha lo stesso segno in A e in entrambe le versioni di B.
- **Scartato:** 1990–2023, perché prima del 2001 mancano MODIS e la serie di luce armonizzata e le pressioni sarebbero in gran parte stimate.
- **Dettagli:** docs/Nota_periodo_di_studio.pdf (v3), sezione 5.

### D3. Perimetro: USA ed Europa; il Canada è escluso (22/10/2026)
- **Scelta:** l'analisi confronta USA ed Europa. Il Canada esce dal progetto.
- **Motivazione:** mancano dati per il Canada.
  - **Pesticidi misurati:** solo il programma CWMPP, 2022–2024, con dati provvisori.
  - **Pesticidi applicati:** nessuna stima per unità amministrativa paragonabile alle contee USA.
  - **Lucciole GBIF:** 7.585 record nel 2012–2023, contro 22.734 negli USA.

  Tenerlo avrebbe reso il "Nord America" un insieme disomogeneo.
- **Cosa resta:**
  - **Dati e script del Canada:** spostati in `archivio/canada/`, non cancellati: la provenienza resta documentata.
    I problemi rilevati (siti con posizione protetta da riquadri di 5×5 km, dati provvisori, valori "T",
    codifiche diverse tra i file) sono in `archivio/canada/LEGGIMI.md`.
  - **Download GBIF:** sia quello delle lucciole sia il cubo dello sforzo includono il Canada (richieste già fatte,
    da non modificare per la riproducibilità). Il Canada viene scartato nella pulizia e nell'aggregazione sulle celle.
- **Effetti:**
  - nessuna fonte da scaricare in meno: PEST-CHEMGRIDS e FAOSTAT servono comunque per USA ed Europa;
  - i numeri delle note sono aggiornati agli USA soli.

### D4. USA = 48 stati contigui; Alaska e Hawaii escluse (04/11/2026)
- **Scelta:** il perimetro USA comprende i 48 stati contigui e il Distretto di Columbia. Alaska e Hawaii sono escluse.
- **Motivazione:**
  - **le lucciole sono quasi assenti:** in GBIF l'Alaska ha 100 record su circa 57.000 per gli USA, le Hawaii nessuno
    (non hanno lucciole native);
  - **ambienti non confrontabili** con l'Europa temperata: tundra e foreste boreali, isole tropicali;
  - **costo:** la luce notturna richiederebbe 18 tessere Black Marble in più.
- **Effetti:**
  - in MongoDB le 370 stazioni in Alaska e le 259 alle Hawaii restano caricate con `nel_perimetro: false`; lo stesso
    varrà per osservazioni e celle;
  - nessun dato viene cancellato, e la decisione è reversibile cambiando il filtro;
  - territori come Porto Rico sono già esclusi, perché in GBIF hanno un codice paese proprio.

### D5. Water Quality Portal: copie identiche rimosse, frequenze contate per campione (04/11/2026)
- **Problema (era la questione aperta 10):** il portale non dà un identificativo al singolo risultato. La chiave
  naturale (campione `ActivityIdentifier`, sostanza) si ripete in 259.894 casi, per 840.883 righe (4,3%), quasi
  tutte STORET. Composizione dei casi:
  - 41.052 con frazioni diverse (disciolta, totale…);
  - 156.220 con la stessa frazione ma valori o limiti diversi (repliche, metodi);
  - 62.622 identici in tutto, per 279.363 righe (circa 216.700 in eccesso);
  - 12.453 con unità diverse.
- **Scelta:**
  1. **pulizia (script 09):** delle copie identiche della stessa analisi (stessa stazione, campione, sostanza,
     frazione, esito, valore e limite) se ne tiene una sola; il report conta le righe rimosse;
  2. **caricamento (script 32):** per gli USA si conta per **campione**, non per riga. Un campione vale uno solo
     anche se ha più analisi della stessa sostanza, ed è "rilevato" se almeno una analisi ha quantificato la
     sostanza. La sua concentrazione è il massimo quantificato, altrimenti metà del limite più basso.
- **Effetto:** nel 2012–2023 le righe WQP considerate passano da 9.638.951 a 9.558.348 campioni (−0,8%). Le
  classifiche cambiano di pochissimo (atrazina 43,0% → 43,2%), ma ora un campione pesa una volta sola.
- **Europa:** nessun cambiamento. Le misure Waterbase hanno un identificativo EEA univoco, e le ripetizioni della
  combinazione (stazione, sostanza, data) sono campioni diversi.
- **Nota:** le medie annuali Waterbase hanno 2.919 righe ripetute sulla chiave (stazione, schema, sostanza, anno),
  ma non sono usate nei caricamenti.

### D6. "Rilevata" = valore strettamente sopra il limite di quantificazione (04/11/2026)
- **Problema:** il 57% delle misure europee contate come rilevate (971.361 su 1.704.524, 2012–2023) aveva valore
  esattamente uguale al limite di quantificazione, senza il codice "sotto il limite"; 870.454 sono italiane (86% dei
  rilevamenti italiani), seguono Francia (84.529) e Croazia (5.857). Le sostanze vietate da decenni (aldrin, dieldrin,
  endrin) risultavano "rilevate" quasi solo così: 52.028 dei 53.277 rilevamenti italiani di sei di queste sostanze.
  Sono non rilevati scritti con il valore del limite, come i casi della Florida nel WQP.
- **Decisione:** in entrambe le fonti una misura è rilevata solo se il valore è strettamente sopra il limite (quando il
  limite è noto). Una regola sola per i due continenti, invece di eccezioni per paese da giustificare.
- **Effetto stimato** (Europa 2018–2023, frequenza per misura): aldrin da 2,1% a 0,1%; clothianidin da 4,1% a 0,5%;
  atrazina da 18,6% a 12,2%; imidacloprid da 11,2% a 7,4%; AMPA da 39,6% a 36,1%; glifosato da 23,5% a 21,0%.
  Nel WQP i valori uguali al limite sono 7.182 su 505.886 quantificati (1,4%). Nel WQP una misura segnalata come
  rilevata ma uguale al limite finisce nel campo `tracce`.
- **Dove:** `scripts/32_mongo_misure_annuali.py` (condizione `valore > limite`). I file puliti non cambiano: la regola
  si applica al calcolo delle misure annuali.
- **Limite da dichiarare:** si perde anche qualche misura vera che cadeva proprio sul limite. È un errore piccolo e
  prudente (sottostima), contro una sovrastima del doppio per le sostanze vietate.
