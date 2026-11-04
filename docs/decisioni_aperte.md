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

### 11. Qualità della luce Black Marble (04/11/2026)

- Ogni valore di luce ha un indice di qualità. Nei pixel con osservazioni: 97,9% qualità 0 (buona),
  2,1% qualità 1 (più bassa), 45 valori qualità 2.
- Da decidere: tenere i valori di qualità 1 segnandoli, oppure escluderli dai confronti.
- Proposta: tenerli nel database con la qualità come attributo, ed escluderli nei confronti principali.

Le questioni 1, 2, 3, 4, 6 e 7 sono diventate le decisioni D9–D12; la 8 non è mai stata usata; la 9 è D13; la 10 è D5; la 12 è D17.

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

### D13. Luce e suolo: due livelli, pixel con osservazioni e pixel di controllo (04/11/2026; era la questione aperta 9)

- **Problema:** gli script 20–22 misurano luce e suolo solo nei pixel (circa 500 m) dove è stata vista una lucciola.
  Senza un termine di confronto non si può dire se le lucciole stiano in posti più bui della zona.
  Verifica sui dati: in un esagono H3 ci sono circa 1.640 pixel, ma ne erano misurati in media 2 (0,12% della
  superficie); il 64% degli esagoni con stazioni dell'acqua (14.446 su 22.680) non aveva nessun dato di luce.
- **Scelta:** invece di calcolare la luce su tutti i pixel di ogni esagono (tessere intere, 84 GB solo per la luce),
  si scelgono a caso **20 pixel per esagono** come **pixel di controllo**, misurati con gli stessi script 20 e 22.
  - Esagoni (H3 risoluzione 5): quelli con osservazioni nel perimetro e quelli con stazioni dell'acqua nel perimetro.
  - Risultato: 564.020 pixel in 28.201 esagoni (5.684 solo con lucciole, 15.276 solo con stazioni, 7.241 con entrambi).
  - I pixel con osservazioni sono esclusi dai controlli; ogni pixel appartiene a un solo esagono (conta il suo centro).
  - Seme casuale fisso (2026): rilanciando lo script 24 escono gli stessi pixel.
- **Cosa permette:** confrontare, esagono per esagono, la luce e l'ambiente dei posti con lucciole con quelli della
  zona; dare una stima della luce anche agli esagoni con stazioni dell'acqua ma senza lucciole.
- **Cosa non permette:** dire che in un pixel senza osservazioni le lucciole non ci sono. Un pixel di controllo
  è "non osservato", non "senza lucciole" (stessa regola di D2).
- **Dove:** `scripts/24_pixel_controllo.py`; risultati in `processed/controllo/`.

### D14. Osservazioni usate per luce e suolo (04/11/2026)

- **Scelta (script 21):** un pixel entra nell'analisi se contiene almeno un'osservazione:
  - con coordinate **affidabili**: incertezza fino a 1.000 m, perché una posizione incerta di chilometri
    non dice niente su un pixel da 500 m;
  - di **presenza** (le assenze non sono avvistamenti);
  - **nel perimetro**: USA 48 stati (D4) ed Europa;
  - senza gli errori di posizione più gravi segnalati da GBIF.
- **Effetto:** da 202.076 osservazioni a 101.542 (Europa 59.404, USA 42.138), in **53.514 pixel**.
  Il calo più grande viene dall'incertezza: circa 49.000 osservazioni hanno una posizione incerta di oltre 1 km.
- **Le tabelle già calcolate restano valide:** luce, uso del suolo e perdita di alberi erano state misurate su una
  lista più ampia che contiene già tutti questi pixel. Non si ricalcolano: al caricamento si filtrano.

### D15. Anni misurati per luce e suolo (04/11/2026)

- **Pixel con osservazioni:** luce di tutti gli anni, al caricamento si tengono il 2012–2023 (D1);
  perdita di alberi (Hansen) 2012–2023.
- **Pixel di controllo:** luce solo per **2012, 2017 e 2023** (inizio, fine del primo sottoperiodo, fine del secondo).
  Bastano per la luce tipica della zona e per il suo cambiamento nei due sottoperiodi, e riducono il download
  da 686 file (84 GB) a 126 file (15 GB). Perdita di alberi 2012–2023.
- **Uso del suolo (WorldCover):** esiste solo per il 2021, per tutti i pixel. Per il cambiamento nel tempo si usa Hansen.

### D16. Provenienza dei dati satellitari (04/11/2026)

- Le tessere satellitari (Black Marble, WorldCover, Hansen) sono troppo grandi per tenerle: vengono cancellate
  subito dopo la lettura.
- Per non perdere la provenienza (requisito 15), ogni tessera letta viene registrata in un manifest con fonte,
  tessera, indirizzo di download, dimensione e data:
  `raw/blackmarble/manifest_blackmarble.csv` e `raw/copertura/manifest_copertura.csv`.
  Con questi file chiunque può riscaricare esattamente le stesse tessere.
- Gli script 20 e 22 usano ora come predefiniti il periodo 2012–2023 e le cartelle del progetto (`raw/`, `processed/`).

### D17. Pixel di controllo in acqua (04/11/2026; era la questione aperta 12)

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
