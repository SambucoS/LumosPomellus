# Decisioni aperte e scelte da motivare

Registro delle questioni da risolvere più avanti, con il contesto per decidere.
Quando una decisione viene presa, si sposta nella sezione "Decise" con la motivazione.

## Aperte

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

### 11. Aggregazioni con DuckDB o con MongoDB (04/11/2026; da chiedere alla docente)

- **Dubbio:** gli script di pulizia (05, 09, 11) e il caricamento delle misure annuali (32) usano DuckDB, cioè SQL,
  per lavorare sui file grezzi. Il corso riguarda i database non relazionali: si può contestare soprattutto lo
  script 32, che costruisce il pattern _bucket_ fuori da MongoDB e lo carica già pronto.
- **Argomenti per la scelta attuale:** DuckDB è uno strumento di preparazione dei dati (file piatti da decine di GB),
  non il database del progetto; modello, validazione, indici e tutte le query di analisi sono in MongoDB (e poi in
  Neo4j). La query del cubo GBIF è il linguaggio richiesto dal servizio di download, non una nostra scelta.
- **Alternativa proposta:** un esperimento nella fase F6. Caricare le misure singole di un anno in una collezione
  `misure`, costruire `misure_annuali` di quell'anno con l'aggregation pipeline (`$group`, poi `$merge`) e
  confrontare risultato e tempi con DuckDB. La scelta diventa una conclusione motivata con i numeri.
- **Da fare:** chiedere alla docente (settimana dell'11/11/2026) se l'uso di DuckDB nella preparazione è accettabile
  e se vuole l'esperimento; in ogni caso dichiarare nella relazione quali strumenti preparano i dati e quali sono i
  database del progetto.

### 12. Specie diurne e notturne (04/11/2026)

- **Problema:** non tutte le lucciole usano la luce. Tra le specie più osservate negli USA ci sono _Lucidota atra_ e
  _Photinus corruscus_ (3.618 e 4.655 eventi nel 2012–2023), adulti diurni che comunicano con i feromoni. Per loro
  l'ipotesi "la luce artificiale disturba la comunicazione" non vale allo stesso modo.
- **Proposta:** una classificazione delle specie (notturna luminosa, diurna, non nota) da fonti bibliografiche, usata
  per stimare l'effetto della luce anche sulle sole specie notturne. In Europa il problema è minore: prevale
  _Lampyris noctiluca_, notturna (femmine luminose).
- **Da decidere:** fonte della classificazione e trattamento dei record non identificati a specie.

### 14. Esagoni raggiunti solo dai corpi idrici (12/11/2026; dopo D25)

- **Problema:** D25 dà celle anche alle stazioni senza coordinate, tramite il loro corpo idrico, e le collezioni
  `stazioni` e `misure_annuali` le contengono (campo `celle`). Ma l'elenco degli esagoni di D24, i pixel di controllo
  (script 26) e il campo `nel_perimetro` dei controlli (script 34, `celle_valide_stazioni`) usano ancora solo le
  stazioni **con posizione**.
- **Numeri (parquet dello script 14):** i corpi idrici raggiungono 6.185 esagoni; 4.577 hanno già i pixel di
  controllo (esagoni con lucciole o con stazioni con posizione), quindi lì le acque per cella usano già anche le
  stazioni senza coordinate. **1.594 esagoni** sono raggiunti solo dai corpi idrici e non hanno controlli: in tutto
  pesano come circa 925 stazioni. Non hanno lucciole, altrimenti avrebbero già i controlli.
- **Opzioni:**
  - lasciarli fuori dall'elenco degli esagoni: le loro acque restano nel database, ma senza luce e suolo;
  - includerli: gli script 26 e 34 prendono gli esagoni con stazioni da `celle.h3` invece che dalla posizione
    (poche righe); lo script 26 prepara circa 31.900 pixel di controllo; Gioia li misura (script 20 e 22, solo
    2012, 2017, 2023) e riesegue lo script 25; entrambi rieseguono lo script 34.
- **Da decidere:** insieme all'elenco definitivo degli esagoni della collezione `celle` (D24), quando ci saranno i
  confini e gli esagoni con solo sforzo sugli insetti (M2 = 0). Fino ad allora: elenco degli esagoni dalle sole
  posizioni, acque per cella anche dai corpi idrici.

Le questioni 1, 2, 3, 4, 6 e 7 sono diventate le decisioni D9–D12; la 8 non è mai stata usata; la 9 è D17; la 10 è D5; la 13 è D22.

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

### D7. Limite di quantificazione uguale a zero = limite non dichiarato (04/11/2026)

- **Problema:** 33.631 misure Waterbase hanno limite di quantificazione 0, di cui 31.417 dei Paesi Bassi (soprattutto
  2015–2020); nel WQP sono 8.087. Nei campioni olandesi che le contengono, le righe con limite 0 sono tutte rilevate
  (58.804 nel 2012–2023), quelle con limite positivo quasi mai (267 su 552.324): l'Olanda lascia il limite a 0 per i
  valori quantificati. È un limite non dichiarato, non un limite nullo. Trovato controllando gli HCH nei laghi europei.
- **Effetti senza correzione:** sui rilevamenti nessuno (un limite 0 si comporta come un limite assente), ma
  `loq_mediano_ug_l` scendeva a 0 in 5.685 sostanze-stazioni-anno, che risultavano "giudicabili" rispetto alla soglia
  (M8) anche senza esserlo; 120 medie annue valevano 0, contro la regola "mai zero".
- **Decisione:** un limite ≤ 0 si tratta come mancante, in entrambe le fonti.
- **Dove:** `scripts/32_mongo_misure_annuali.py`; i file puliti non cambiano.
- **Effetto (2012–2023, prima → dopo):** rilevamenti invariati (1.228.515); sostanze-stazioni-anno giudicabili e sopra
  la soglia di media annua da 21.622 a 20.976 (−3%); imidacloprid da 2.164 a 2.084. Sul PC (query 03 e 04): M5 Europa
  da 35.593 a 35.636 stazioni-anno con limite sopra la soglia dell'imidacloprid; M8 imidacloprid sopra soglia in Europa
  dal 4,7% al 4,3% delle stazioni-anno giudicabili; M7 e M9 invariati.

### D8. Soglia comune di rilevamento come analisi di sensibilità (04/11/2026)

- **Problema:** la frequenza di rilevamento dipende dalla sensibilità del laboratorio. Il lindano risultava al 20,9% nei
  laghi europei (2018–2023), contro lo 0–5% di fiumi e falde: quasi tutto dai Paesi Bassi (lindano 47,6%, beta-HCH
  43,8%, circa 70 stazioni). I valori olandesi sono reali (578 valori diversi) ma minuscoli: mediana 0,00014 µg/L,
  circa cento volte sotto la soglia di media annua, con un limite mediano di 0,00008 µg/L contro 0,001 della Francia e
  0,006 dell'Italia. Con una soglia di 0,001 µg/L il lindano nei laghi scende allo 0,9%. Non è un errore di codifica
  (come D6), ma lo stesso effetto già visto con M5, qui estremo.
- **Decisione:** M7 resta il confronto principale; si affianca **M7b**, con una soglia comune per sostanza uguale nelle
  due aree:
  - **soglia** = il più alto dei due limiti di quantificazione mediani (Europa, USA) nel periodo caricato; 179 sostanze
    misurate in entrambe le aree, nella collezione `soglie_comuni`;
  - **campioni confrontabili** (`n_sc`): limite non superiore alla soglia, o limite assente ma valore quantificato;
  - **rilevati** (`rilevate_sc`): quantificati sopra la soglia;
  - i campioni con limite sopra la soglia restano fuori, perché non possono dire se la sostanza è sopra la soglia.
- **Lettura:** una conclusione di M7 è solida se M7b ha lo stesso segno; se cambia, la differenza tra continenti dipende
  dai laboratori più che dalle acque.
- **Esito (04/11/2026):** solidi i fiumi più contaminati negli USA (insetticidi, erbicidi, metaboliti) e i neonicotinoidi
  molto più frequenti negli USA in ogni categoria; deboli le falde più contaminate in Europa (differenze di millesimi);
  non solidi i laghi europei più contaminati (era la sensibilità dei laboratori olandesi). Dettagli in
  `docs/diario_mongodb.md`.
- **Dove:** `scripts/32_mongo_misure_annuali.py` (campi `n_sc`, `rilevate_sc`, collezione `soglie_comuni`) e
  `mongodb/query/04_confronti_acque.mongodb.js` (M7b).

### D9. Misure usate e indicatori dei pesticidi misurati (04/11/2026; erano le questioni aperte 3 e 4)

- **Misure singole e medie annuali (Waterbase):** 393.521 combinazioni stazione–sostanza–anno sono in entrambe le
  tabelle, quasi tutte prima del 2013. Come nella metodologia EEA, si usano solo le misure singole; le medie annuali
  trasmesse a parte non entrano nei caricamenti.
- **Indicatori:**
  - principale: **frequenza di rilevamento** (quota di campioni quantificati sopra il limite, D6);
  - superamenti della soglia di media annua, contati **solo dove il laboratorio può giudicarli** (limite mediano non
    superiore alla soglia, M8);
  - secondaria: concentrazione media annua, con LOQ/2 per i valori sotto il limite.
- **Motivazione:** il 94% delle misure è sotto il limite di quantificazione, quindi le medie dipendono soprattutto dai
  limiti dei laboratori; i confronti si fanno con frequenze e quote, mai con conteggi assoluti, perché il numero di
  stazioni cambia molto da un anno all'altro.

### D10. Categorie d'acqua nei confronti (04/11/2026; erano la questione 2 e parte della 7)

- **Nei confronti** (M7–M9) e nell'aggregazione per cella entrano solo **fiumi (RW), laghi (LW) e falde (GW)**.
- **Restano nel database ma fuori dai confronti:**
  - acque costiere (CW), di transizione (TW) e territoriali (TeW) di Waterbase, circa 770.000 misure, lontane dagli
    habitat delle lucciole;
  - nel WQP, stazioni di tipo "altro" (85.157 misure nel 2012–2023) e zone umide (WE, 18.080), che non hanno un
    corrispondente in Waterbase.
- La scelta si cambia con un filtro su `categoria_acqua`, senza ricaricare.

### D11. Stazioni Waterbase senza coordinate (04/11/2026; era la questione aperta 1)

- **Dimensione (2012–2023):** 7,3 milioni di misure su 28,7 (25,4%), da 5.226 stazioni; quasi tutte riservate.
  Slovacchia 98,5% delle sue misure, Belgio 40,4%, Francia 32,5%, Italia 11,0%. Soprattutto falde: il 63,5% delle
  misure in falda, contro l'1,9% nei fiumi e il 6,6% nei laghi.
- **Decisione:**
  - **confronti tra continenti e per categoria d'acqua (M7–M9):** le stazioni restano, perché non serve la posizione
    (`nel_perimetro` è vero se il paese è nel perimetro);
  - **aggregazione per cella:** escluse, con il loro peso dichiarato per paese e categoria d'acqua.
- **Estensione, quando si costruiscono le celle:** l'idea di Salvatore, cioè attribuire la misura al corpo idrico
  (7.597 delle 7.874 stazioni lo indicano) e da lì alle celle che attraversa. Da verificare le geometrie WISE WFD
  dell'EEA e il peso di una misura distribuita su più celle. Per le falde i corpi idrici sotterranei sono poligoni,
  quindi l'estensione recupererebbe proprio la parte più colpita.

### D12. Water Quality Portal: periodo, sostanze, coordinate, unità (04/11/2026; erano le questioni 6 e 7)

- **Dati USGS dopo l'11/03/2024**, assenti dal servizio WQX 2.2: il buco cade fuori dal periodo 2012–2023 (D1) e dalla
  valutazione B, quindi non serve integrarli. Resta la nota tecnica: per Oregon e Virginia le stazioni sono state
  richieste per identificativo, a lotti.
- **Sostanze:** 815 nel gruppo "Organics, Pesticide", 188 abbinate all'elenco EEA. I confronti tra continenti usano le
  sostanze selezionate da M0 (`sostanze_confrontabili`), le analisi sui soli USA possono usarle tutte.
  L'abbinamento resta migliorabile (carbaryl, phorate, methyl parathion non sono nell'elenco EEA).
- **Coordinate con datum sconosciuto** (circa 8.500 stazioni): errore tipico di decine di metri, trascurabile per celle
  di circa 250 km²; si dichiara.
- **Unità di massa** ("ug", "ng"): le misure non hanno né valore né rilevamento, quindi non pesano su nessun indicatore.
- **Codifiche di "non rilevato":** risolte (pulizia 09 e D6, dettagli in `docs/diario_mongodb.md`).

### D13. "Europa" = continente GBIF, senza Russia, Ucraina, Bielorussia e Georgia; il Regno Unito resta (04/11/2026)

- **Scelta:** l'Europa del progetto è il continente EUROPE di GBIF meno Russia, Ucraina, Bielorussia e Georgia. Vale per
  lucciole, celle e pressioni.
- **Motivazione:**
  - i quattro paesi esclusi sono fuori dalla rete europea di monitoraggio delle acque e coperti solo in parte (418
    lucciole nel 2012–2023);
  - il Regno Unito non è in Waterbase ma ha 14.169 lucciole nel 2012–2023, il 31% di quelle europee. Escluderlo farebbe
    perdere quasi un terzo dei dati anche per luce e suolo, che ci sono.
- **Conseguenze:**
  - per le celle britanniche i pesticidi _misurati_ sono una variabile mancante, come per ogni cella senza stazioni;
    i pesticidi _applicati_ (PEST-CHEMGRIDS, griglia globale) restano disponibili;
  - campioni diversi per domanda: luce e suolo su tutta l'Europa; pesticidi misurati sulle celle con stazioni;
  - controllo di robustezza: modelli di luce e suolo con e senza il Regno Unito;
  - codici paese: la Grecia è `GR` in GBIF ed `EL` in Waterbase, serve una tabella di corrispondenza nelle celle.

### D14. Doppioni GBIF segnalati, non tolti; conteggi coerenti con il cubo dello sforzo (04/11/2026)

- **Problema:** stesso taxon, stesso giorno, stesso punto entro circa 1 km (coordinate arrotondate a 0,01°); solo
  date note al giorno, perché un intervallo ("giugno 2003") non identifica un evento. Nel 2012–2023, tra i record
  usabili nelle celle, le righe in eccesso sono 12.523 in Europa (28%) e 1.929 negli USA (10%). La parte più grande viene dalla
  Svizzera: InfoSpecies pubblica gli stessi dati in due dataset.
- **Scelta:**
  - ogni riga resta, con `gruppo_doppione` e `rappresentante` (la posizione più precisa del gruppo);
  - **presenza ed eventi di osservazione** si contano sui rappresentanti;
  - **quota di lucciole sugli insetti (M2)** si conta sulle righe che passano gli stessi filtri del cubo
    (`conta_come_cubo`), che conta le occorrenze senza togliere i doppioni. Togliere i doppioni solo dal numeratore
    abbasserebbe M2 proprio dove ci sono doppioni, creando differenze geografiche artificiali.
- **Limite da dichiarare:** non si può verificare che il cubo raddoppi anche gli altri insetti degli stessi editori; è
  l'ipotesi più ragionevole quando un editore pubblica due volte lo stesso archivio. Un punto vicino al bordo
  dell'arrotondamento può sfuggire al gruppo.

### D15. Incertezza delle coordinate: oltre 10 km, solo celle di risoluzione 3 (04/11/2026)

- **Problema:** iNaturalist porta l'incertezza a circa 27 km per le posizioni oscurate (2.184 record USA nel 2012–2023,
  il 10%); in Europa i casi oltre 10 km sono 702. La Svizzera pubblica tutto generalizzato su quadrati da 5 km.
- **Scelta:** `incertezza_alta` = oltre 10 km. Quei record non entrano nelle celle H3 di risoluzione 5 (circa 253 km²),
  ma entrano in quelle di risoluzione 3 (circa 12.400 km²). L'incertezza non dichiarata non è un motivo di esclusione,
  ma si conta (`incertezza_ignota`). `coordinate_generalizzate` segnala le posizioni oscurate dall'editore.
- **Anche per M2 (04/11/2026, disallineamento 3):** la quota di lucciole sugli insetti usa la stessa soglia di 10 km
  sia al numeratore (`uso.m2` = filtri del cubo e niente `incertezza_alta`) sia al denominatore (script 23: quadrati
  del cubo con incertezza minima fino a 10 km; prima 5 km). Nel 2012–2023, da 5 a 10 km gli insetti crescono
  dell'1,8% in Europa e dello 0,7% in Nord America, le lucciole del 2,7% e dell'1,1%: proporzioni simili.
  Righe per M2: Europa 45.196 (prima 45.894), USA 19.283 (prima 21.461).
- **Da dichiarare:**
  - il cubo conserva solo l'incertezza minima di ogni quadrato, anno e classe: un quadrato con almeno
    un'osservazione precisa entra intero, anche con eventuali osservazioni più incerte. Il denominatore è quindi
    leggermente più largo della regola applicata alle lucciole, una per una;
  - oltre i 10 km restano fuori soprattutto le posizioni oscurate di iNaturalist (circa 27 km): negli USA il 10%
    delle lucciole ma solo il 3,9% degli insetti. Le lucciole sono oscurate più spesso, quindi la loro quota
    negli USA è un po' sottostimata.

### D16. Firefly Watch nella collezione `osservazioni`, come rilievi (04/11/2026)

- **Scelta:** stessa tabella e stessa collezione di GBIF, con `fonte` e `tipo` = `rilievo`. I documenti sono
  eterogenei: conteggio, sito, habitat, sfalcio, diserbanti, pesticidi e luce del giardino solo per i rilievi.
- **Armonizzazione:** i due protocolli hanno conteggi diversi (2008–2016: codice da 0 a 5; 2018–2023: classi 1–5,
  6–10, 11–25, oltre 25). La misura comune è la **presenza**, compresi i rilievi senza lucciole (7.836): sono le uniche
  assenze vere del progetto. I conteggi originali restano nei loro campi.
- **Casi dubbi segnalati:** 71 righe 2018–2023 con le colonne spostate (presenza non nota), 13 date impossibili,
  16 longitudini fuori scala (riportate in [-180, 180]), 551 rilievi fuori perimetro (Canada e altri).
- **Correzione (04/11/2026):** nel protocollo 2018–2023 la risposta "None" (zero lucciole, nessuna luce) era letta
  da pandas come cella vuota. Ora conta come risposta: i rilievi 2018–2023 senza lucciole passano da 1.011 a 3.068.
- **Dove:** `scripts/11_lucciole_pulizia.py`, report in `processed/lucciole/report_pulizia.md`.

### D17. Luce e suolo: due livelli, pixel con osservazioni e pixel di controllo (04/11/2026; era la questione aperta 9)

- **Problema:** gli script 20–22 misurano luce e suolo solo nei pixel (circa 500 m) dove è stata vista una lucciola.
  Senza un termine di confronto non si può dire se le lucciole stiano in posti più bui della zona.
  Verifica sui dati: in un esagono H3 ci sono circa 1.640 pixel, ma ne erano misurati in media 2 (0,12% della
  superficie); il 64% degli esagoni con stazioni dell'acqua (14.446 su 22.680) non aveva nessun dato di luce.
- **Scelta:** invece di calcolare la luce su tutti i pixel di ogni esagono (tessere intere, 84 GB solo per la luce),
  si scelgono a caso **20 pixel per esagono** come **pixel di controllo**, misurati con gli stessi script 20 e 22.
  - Esagoni (H3 risoluzione 5): quelli con osservazioni nel perimetro e quelli con stazioni dell'acqua nel perimetro.
  - Risultato: 564.020 pixel in 28.201 esagoni (5.684 solo con lucciole, 15.276 solo con stazioni, 7.241 con entrambi).
  - I pixel con osservazioni sono esclusi dai controlli; ogni pixel appartiene a un solo esagono (conta il suo centro).
  - Seme casuale fisso (2026): rilanciando lo script 24 con lo stesso elenco di esagoni escono gli stessi pixel.
- **Con la definizione di Europa di D13:** i pixel di controllo sono stati estratti prima di escludere Russia, Ucraina,
  Bielorussia e Georgia. Non si riestraggono (con un elenco di esagoni diverso cambierebbero tutti i pixel casuali,
  già misurati): al caricamento si tengono solo quelli degli esagoni che contengono ancora pixel con osservazioni
  o stazioni dell'acqua nel perimetro.
- **Cosa permette:** confrontare, esagono per esagono, la luce e l'ambiente dei posti con lucciole con quelli della
  zona; dare una stima della luce anche agli esagoni con stazioni dell'acqua ma senza lucciole.
- **Cosa non permette:** dire che in un pixel senza osservazioni le lucciole non ci sono. Un pixel di controllo
  è "non osservato", non "senza lucciole" (stessa regola di D2).
- **Dove:** `scripts/24_pixel_controllo.py`; risultati in `processed/controllo/`.
- **Aggiunte (04/11/2026, disallineamenti 4 e 5, D23):** lo script 24 non si riesegue. Gli esagoni che dovrebbero avere
  controlli e non li hanno (soli rilievi Firefly Watch, stazioni dell'acqua mancanti) li ricevono dallo script 26,
  con lo stesso campionamento ma con un **seme per esagono** (seme 2026 e codice dell'esagono): ogni aggiunta è
  indipendente dalle altre e non cambia i pixel già estratti. Le stazioni si prendono dalla collezione `stazioni`
  (`nel_perimetro` e posizione, script 31), non più dai rettangoli dello script 24.

### D18. Osservazioni usate per luce e suolo (04/11/2026)

- **Scelta (script 21):** un pixel entra nell'analisi se contiene almeno un'osservazione:
  - con coordinate **affidabili**: incertezza fino a 1.000 m, perché una posizione incerta di chilometri
    non dice niente su un pixel da 500 m;
  - di **presenza** (le assenze non sono avvistamenti);
  - **nel perimetro**: USA 48 stati (D4) ed Europa come definita in D13;
  - senza gli errori di posizione più gravi segnalati da GBIF.
- **Effetto:** da 202.076 osservazioni a 100.905 (Europa 58.767, USA 42.138), in **53.063 pixel**
  (Europa 30.478, USA 22.585). L'esclusione dei quattro paesi di D13 toglie 637 osservazioni.
  Il filtro sull'incertezza è il più pesante: nel perimetro le osservazioni sarebbero 145.470 tenendo anche quelle
  incerte, quindi ne esclude 44.565 (30,6%), soprattutto in Europa (da 92.386 a 58.767), dove molte posizioni sono
  generalizzate su quadrati di alcuni chilometri (D15).
- **Diverso da D15:** qui la soglia è 1 km perché l'unità è il pixel da 500 m; per le celle H3 di risoluzione 5 vale
  la soglia di 10 km di D15. Le due regole convivono: una osservazione con 5 km di incertezza entra nella cella, ma
  non nel pixel.
- **Le tabelle già calcolate restano valide:** luce, uso del suolo e perdita di alberi erano state misurate su una
  lista più ampia che contiene già tutti questi pixel. Non si ricalcolano: al caricamento si filtrano.
- **Fonte unica (04/11/2026):** lo script 21 legge ora la tabella della pulizia unica delle lucciole
  (`processed/lucciole/osservazioni.parquet`, script 11) invece di `osservazioni.csv` dello script 20. Con le stesse
  regole l'insieme è identico: 100.905 osservazioni (Europa 58.767, USA 42.138) in 53.063 pixel (30.478 e 22.585).
  La chiave del pixel (`cella_id`) si calcola con la stessa formula negli script 20, 21 e 24 (verificata su 205.000
  punti, compresi quelli sui bordi), quindi le misure già fatte restano collegate. Il file prodotto ha le stesse
  colonne di prima più `n_osservazioni`, `n_eventi` (senza doppioni, D14), `primo_anno`, `ultimo_anno`.
  I rilievi Firefly Watch per ora non entrano (da decidere).

### D19. Anni misurati per luce e suolo (04/11/2026)

- **Pixel con osservazioni:** luce di tutti gli anni, al caricamento si tengono il 2012–2023 (D1);
  perdita di alberi (Hansen) 2012–2023.
- **Pixel di controllo:** luce solo per **2012, 2017 e 2023** (inizio, fine del primo sottoperiodo, fine del secondo).
  Bastano per la luce tipica della zona e per il suo cambiamento nei due sottoperiodi, e riducono il download
  da 686 file (84 GB) a 126 file (15 GB). Perdita di alberi 2012–2023.
- **Uso del suolo (WorldCover):** esiste solo per il 2021, per tutti i pixel. Per il cambiamento nel tempo si usa Hansen.

### D20. Provenienza dei dati satellitari (04/11/2026)

- Le tessere satellitari (Black Marble, WorldCover, Hansen) sono troppo grandi per tenerle: vengono cancellate
  subito dopo la lettura.
- Per non perdere la provenienza (requisito 15), ogni tessera letta viene registrata in un manifest con fonte,
  tessera, indirizzo di download, dimensione e data:
  `raw/blackmarble/manifest_blackmarble.csv` e `raw/copertura/manifest_copertura.csv`.
  Con questi file chiunque può riscaricare esattamente le stesse tessere.
- Gli script 20 e 22 usano ora come predefiniti il periodo 2012–2023 e le cartelle del progetto (`raw/`, `processed/`).

### D21. Pixel di controllo in acqua (04/11/2026)

- **Problema:** i pixel di controllo sono scelti a caso, quindi alcuni cadono in acqua. Lì la luce è quasi zero e le
  lucciole non possono esserci: includerli farebbe sembrare la zona più buia di com'è.
- **Dati (WorldCover 2021, pixel di controllo):**
  - Europa: 20.985 pixel su 246.780 (8,5%) per più di metà in acqua (soprattutto coste e grandi laghi);
    834 (0,3%) su suolo nudo o neve; 6 senza dato.
  - USA: 15.745 su 317.240 (5,0%) in acqua; 6.421 (2,0%) su suolo nudo o neve (soprattutto i deserti dell'Ovest);
    35 senza dato.
- **Decisione:**
  - esclusi dai confronti i pixel di controllo con più del 50% d'acqua e quelli senza dato di uso del suolo;
  - tenuti i pixel di suolo nudo o neve: sono terraferma e fanno parte della zona;
  - nessun pixel viene cancellato: nel database restano tutti, con un campo che indica se entrano nei confronti.
- **Da dichiarare:** con questa regola i pixel di controllo usati sono circa il 93,5% di quelli estratti.

### D22. Affidabilità della luce Black Marble (04/11/2026; era la questione aperta 13)

- **Qualità:** pixel con osservazioni 97,9% qualità 0, pixel di controllo 99,0%. I valori di qualità 1 e 2 restano nel
  database (`qualita_luce`), ma nei confronti principali si usano solo quelli di qualità 0.
- **Notti utili:** sotto i 60° N le misure basate su meno di 10 notti senza nuvole sono lo 0,3–0,5%; sopra i 60° N
  il 22% per i pixel con osservazioni e il 37% per quelli di controllo (notti chiare d'estate, neve d'inverno).
  Nei confronti si usano solo le misure con almeno 10 notti (`passaggi`); le altre restano nel database.
  Da dichiarare: sopra i 60° N il confronto della luce si basa su molti meno dati.
- **Cali bruschi:** 945 anni-pixel su 921.288 (0,1%) hanno luce sotto il 30% della mediana del pixel, in 576 pixel
  illuminati su 21.489. Si concentrano all'inizio (2012) e soprattutto alla fine (397 nel 2023): sono in gran parte
  cambiamenti reali, come nuove zone illuminate, lo spegnimento notturno durante la crisi energetica del 2022–2023
  e il passaggio ai LED. Non si tolgono.
- **Limite da dichiarare:** il sensore VIIRS vede poco la luce blu dei LED bianchi. Un calo della luce misurata
  negli ultimi anni può dipendere dal tipo di lampade e non da una riduzione reale della luce.

### D23. Firefly Watch anche nei pixel di luce e suolo (04/11/2026)

- **Scelta:** i rilievi Firefly Watch (D16) entrano nella lista dei pixel con osservazioni (script 21), insieme alle
  osservazioni GBIF di D18. Entrano anche i rilievi **senza lucciole**: sono assenze vere, rilevate con lo stesso
  protocollo, e sono il confronto più diretto con la luce (GBIF ha solo presenze).
- **Quali rilievi:** con esito noto, nel perimetro, nel 2012–2023 (D1), con coordinate precise almeno al terzo
  decimale (circa 100 m) in latitudine o longitudine. Nel 2012–2023 la regola non ne esclude nessuno: le coordinate
  con 1–2 decimali erano zeri finali (es. -87.1800). Resta come controllo.
- **Numeri:** 29.722 rilievi (24.565 con lucciole) in 5.909 pixel, di cui 206 già con osservazioni GBIF:
  **5.703 pixel nuovi**, tutti negli USA, in 15 tessere Black Marble già usate. In totale 58.766 pixel con
  osservazioni; 349 hanno solo rilievi senza lucciole.
- **Misure:** i pixel nuovi si misurano come gli altri pixel con osservazioni (luce in tutti gli anni 2012–2023,
  uso del suolo, perdita di alberi), senza rifare quelli già misurati (script 26, poi 20, 22 e 25).
- **Pixel di controllo:** gli esagoni con soli rilievi (243) ricevono 20 pixel di controllo come gli altri (D17),
  con un seme per esagono (script 26). 69 pixel di controllo già estratti contengono ora rilievi: si caricano solo
  come pixel con osservazioni.
- **Nel database:** il documento `pixel` ha `n_rilievi` e `n_rilievi_lucciole` accanto a `n_osservazioni` e
  `n_eventi` (GBIF); con `--collega-osservazioni` anche i rilievi ricevono il campo `pixel`.
- **Da dichiarare:** Firefly Watch è solo USA, quindi i confronti presenza/assenza valgono solo per gli USA; i siti
  sono scelti dai volontari (spesso giardini), non a caso.

### D24. Celle H3: prime scelte (04/11/2026)

- **Esagoni (per ora):** i 27.679 esagoni H3 di risoluzione 5 con lucciole (osservazioni GBIF o rilievi Firefly
  Watch, 13.337) o con stazioni dell'acqua nel perimetro (21.684); circa 7.340 hanno entrambe. Gli esagoni con
  solo sforzo sugli insetti (circa 71.000 in tutto, Canada e paesi fuori dal perimetro compresi) si aggiungono
  quando avremo i confini: servono per i casi con M2 = 0.
- **Forma:** un documento per esagono con un elemento per anno 2012–2023 (bucket, come `misure_annuali`).
- **Acque:** due livelli, entrambi nel documento: le stazioni dell'esagono e quelle dell'anello dei 6 esagoni vicini
  (circa 1.770 km²). Le stazioni sono rade: nell'esagono sono più locali, nell'anello coprono più esagoni con lucciole.
- **Luce e suolo dell'esagono:** dai 20 pixel di controllo (D17), quindi la luce solo nel 2012, 2017 e 2023 (D19).
  I pixel con osservazioni (12 anni) restano a livello di pixel, per i confronti con lucciole e senza.
- **Come si costruiscono:** da decidere dopo la risposta della professoressa (questione 11): aggregazioni di MongoDB
  (`$group`, `$lookup`, `$merge`) sulle collezioni, oppure DuckDB. Per tenere aperta la prima strada, tutte le
  collezioni hanno lo stesso codice dell'esagono:
  - `cella_h3` (risoluzione 5) e `cella_h3_r3` (risoluzione 3, valutazione B) in `osservazioni` (script 33;
    `cella_h3` solo con incertezza fino a 10 km, D15) e in `stazioni` (script 31);
  - `cella_h3` in `pixel` (script 34);
  - nuova collezione `sforzo_insetti` (script 36): un documento per esagono, `_id` = codice dell'esagono, anni con
    osservazioni di insetti e quadrati da 1 km; 70.969 esagoni, 120.835.734 osservazioni.
- **Perimetro geografico:** i siti di Census (stati e contee USA) e GISCO (paesi e regioni NUTS 2) non sono
  raggiungibili dalla rete del progetto (errore 403, 04/11). Da decidere: scaricarli a mano dal browser in
  `raw/confini/` (con manifest), oppure usare pacchetti npm (`us-atlas`, `world-atlas`), che però non hanno le NUTS 2.

### D25. Celle delle stazioni: dalla posizione o dal corpo idrico (12/11/2026; estensione di D11)

- **Problema:** l'analisi per cella mette insieme lucciole, luce, suolo e pesticidi nello stesso esagono H3.
  Il 16% delle stazioni-anno (26.444 su 165.833, 2012–2023) viene da stazioni senza coordinate pubbliche, quasi
  tutte riservate (prese d'acqua, pozzi) e in falda, soprattutto in Francia, Italia, Slovacchia e Belgio. Finora
  non entravano in nessuna cella, proprio dove le falde pesano di più (D11).
- **Scelta:** ogni stazione riceve un elenco di celle (`celle`) con un peso e la sua origine (script 14):
  - con coordinate: la cella che contiene il punto, peso 1, origine "posizione";
  - senza coordinate: le celle attraversate dal suo corpo idrico, origine "corpo_idrico". Peso = quota del corpo
    idrico in ogni cella: lunghezza per i fiumi (un punto ogni 250 m lungo il tratto), superficie per laghi e falde.
    I pesi di una stazione sommano a 1. Le coordinate nascoste non vengono ricostruite (per esempio dal nome della
    stazione): si usa solo il livello di dettaglio che la fonte pubblica, cioè il corpo idrico.
- **Confini dei corpi idrici:** EEA, WISE WFD Reference Spatial Datasets, versione pubblica 1.9 (settembre 2025),
  licenza CC BY 4.0, scaricati dallo script 14 con il loro manifest (`raw/corpi_idrici/manifest_corpi_idrici.csv`).
  Due cicli dei piani di gestione: 2016 e 2022. Per ogni codice vale il ciclo 2016; il 2022 serve per i codici
  nuovi del terzo piano (per esempio le falde francesi `FRAG3xx` e `FRDG3xx`, che nel 2016 non esistono).
- **Limite:** si usano i corpi idrici che coprono al massimo 49 celle, circa la superficie di un esagono di
  risoluzione 3 (stessa logica di D15). Oltre, la misura sarebbe distribuita su un'area troppo grande per dire
  qualcosa delle singole celle.
- **Esclusi dall'analisi per cella, non dal database:** stazioni con corpo idrico oltre il limite, con codice non
  presente nei confini EEA (codici di distretto come `IT003` o `DE001`, comuni fuori dall'Unione) o senza corpo
  idrico. Restano nei confronti per continente e categoria d'acqua (D11). Il campo `celle_esito` dice per ogni
  stazione perché ha o non ha celle: posizione, corpo_idrico, troppo_esteso, non_trovato, senza_corpo_idrico.
- **Risultato:** delle 26.444 stazioni-anno senza coordinate se ne recuperano 24.861 (94%), di cui 23.453 in falda.
  Restano escluse 1.462 per corpo idrico oltre 49 celle (tutte in falda, 1.326 in Francia), 100 per codice non
  trovato e 21 senza corpo idrico. Corpi idrici trovati: 1.739 su 1.888 (1.579 nel ciclo 2016, 160 nel 2022).
  Una stazione recuperata va in una mediana di 12 celle (massimo 49). Le stazioni-anno usabili per cella passano
  dall'84% (139.389) al 99% (164.250 su 165.833).
- **In MongoDB:**
  - `stazioni`: `celle` ([{h3, h3_r3, peso, origine}]) solo per le stazioni usabili per cella, `celle_esito` per
    tutte. La validazione controlla i campi e, con `$expr`, che i pesi di ogni stazione sommino a 1;
  - `misure_annuali`: `celle` copiato in ogni stazione-anno (extended reference), per le query per cella senza
    `$lookup`;
  - `h3_r3` è la cella madre di risoluzione 3: permette le stesse analisi a risoluzione 3 (D2, D15) senza
    ricalcolare niente.
- **Come si usa il peso:** nelle aggregazioni per cella, campioni e rilevamenti di ogni stazione si moltiplicano
  per il suo peso in quella cella prima di sommarli. La somma dei pesi di una cella (peso totale) dice quanto è
  solida la sua stima.
- **Da dichiarare:** un valore attribuito dal corpo idrico è meno preciso di quello di una stazione con coordinate.
  Ogni peso porta la sua origine, e i confronti per cella si ripetono anche con le sole stazioni con coordinate:
  se le conclusioni non cambiano, l'approssimazione regge.
- **Dove:** `scripts/14_celle_stazioni.py` (confini, celle, pesi, report in `processed/acque/`), letti da
  `scripts/31_mongo_stazioni.py` e copiati da `scripts/32_mongo_misure_annuali.py`. Il file
  `processed/acque/celle_stazioni.parquet` è su GitHub: chi non ha i confini (7,4 GB) carica le stesse celle.
