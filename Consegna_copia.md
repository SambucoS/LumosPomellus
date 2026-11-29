# Relazione – Lumos

Componenti: Salvatore Sambuco, [matricola]; Gioia Iannuzzi, [matricola]

## Dominio e applicazione (max 150 parole)

Le lucciole sono in calo in Europa e Nord America. Le cause ipotizzate sono la luce artificiale notturna, i pesticidi, la perdita di habitat e la pressione turistica, ma i dati che le misurano vengono da fonti pubbliche diverse, con unità spaziali e temporali diverse. Il database li riunisce per il periodo 2012–2023 su una griglia esagonale comune (H3): osservazioni di lucciole, misure di pesticidi nelle acque, luce notturna da satellite, uso del suolo e perdita di alberi, presenze turistiche e, come misura dello sforzo di osservazione, le segnalazioni degli altri insetti. L'applicazione è un atlante per ricercatori ed enti parco: per un'area o un punto mostra nello stesso esagono le lucciole e le pressioni che vi agiscono, confronta sostanze e territori tra Europa e USA e raccoglie i rilievi dei volontari. Mostra coincidenze, non dimostra cause. Fonti e preprocessing sono descritti nel README.

## 1. Operazioni e workload

| ID  | Operazione                                                                                                                                                                                                                                                        | Tipo (R/W) | Frequenza stimata (A/M/B) | Dati coinvolti                                                                                                                                                                     | Campi di filtro/ordinamento                                                                                                                               | Motivazione della stima (1-2 righe)                                                                                                                                |
| --- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- | ------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| OP1 | **Scheda di un'area**: per un esagono e un anno mostra le lucciole osservate e le pressioni che vi agiscono                                                                                                                                                       | R          | A                         | osservazioni di lucciole; luce notturna e uso del suolo dei punti dell'esagono; misure di pesticidi delle stazioni nell'esagono, con le sostanze sopra soglia; presenze turistiche | esagono (uguaglianza), anno (uguaglianza o intervallo)                                                                                                    | È la schermata principale dell'atlante: ogni consultazione della mappa apre la scheda di uno o più esagoni.                                                        |
| OP2 | **Lucciole vicino a me**: le osservazioni più recenti entro pochi km da un punto                                                                                                                                                                                  | R          | A                         | osservazioni di lucciole (luogo, data, presenza, fonte)                                                                                                                            | posizione (distanza da un punto), data (ordinamento decrescente), primi N risultati                                                                       | La usano volontari e visitatori prima di uscire, soprattutto nelle sere d'estate. È la più frequente lato pubblico.                                                |
| OP3 | **Profilo di una sostanza**: dove e quante volte un pesticida è stato rilevato e ha superato la soglia, Europa e USA a confronto                                                                                                                                  | R          | M                         | misure annuali delle stazioni; sostanza, con soglia e classe; area                                                                                                                 | sostanza (uguaglianza), superamento della soglia (sì/no), anno (intervallo); raggruppamento per area                                                      | Analisi mirate dei ricercatori, qualche volta a settimana. Non la usa il pubblico.                                                                                 |
| OP4 | **Pressioni a confronto**: per un esagono e quelli adiacenti, luce, suolo e turismo dove ci sono lucciole e dove no                                                                                                                                               | R          | M                         | punti con e senza lucciole: luce notturna, uso del suolo, perdita di alberi; presenze turistiche per esagono                                                                       | esagono e suoi vicini (insieme di codici), presenza di lucciole (uguaglianza), luce (intervallo), uso del suolo (insieme di valori); ordinamento per luce | Serve agli enti parco per relazioni e piani di gestione, periodici ma non quotidiani. Include i vicini perché luce e pesticidi agiscono anche dalle celle intorno. |
| OP5 | **Aggiornamento annuale dei dati**: arriva l'anno di misure di una stazione (se la stazione è nuova la si registra prima; l'anno si crea, o si aggiorna se c'è già); arrivano le presenze turistiche di un nuovo anno per una zona, o un anno rivisto dalla fonte | W          | B                         | stazione e suoi dati descrittivi; misure annuali (elenco delle sostanze con i valori, riepilogo dell'anno); zona turistica e serie annuale delle visite                            | stazione + anno (uguaglianza, identifica un solo anno); zona (uguaglianza) e anno dentro la serie delle visite                                            | Misure delle acque e statistiche turistiche vengono pubblicate una volta l'anno; nuove stazioni e revisioni sono sporadiche.                                       |
| OP6 | **Invio di un rilievo serale**: un volontario registra luogo, data e lucciole contate (anche zero), collegati al punto in cui cadono; un rilievo sbagliato si ritira                                                                                              | W          | A d'estate, B d'inverno   | rilievo di lucciole; punto ed esagono in cui cade                                                                                                                                  | inserimento; ritiro per identificativo del rilievo                                                                                                        | I rilievi si fanno ogni settimana da giugno ad agosto, da migliaia di volontari. Fuori stagione quasi nulla. I ritiri sono rari.                                   |
| OP7 | **Statistiche sulle Pressioni**: come luce, uso del suolo, sostanze e turismo impattano negli anni di riferimento (2012, 2017 e 2023) sulle osservazioni                                                                                                          | R          | B                         | pixel (luce, suolo), osservazioni, misure annuali, zone turistiche, sforzo di osservazione sugli insetti.                                                                          | anno, area, fascia di luce                                                                                                                                | Analisi periodiche di ricercatori, non quotidiane, ma annuali . Aggrega l'intero db.                                                                               |
| OP8 | **Correzione delle celle di una stazione**: si toglie una cella assegnata per errore e si ricalcolano i pesi                                                                                                                                                      | W          | B                         | stazione e celle con pesi; misure annuali che ne copiano le celle                                                                                                                  | stazione (uguaglianza), cella (uguaglianza)                                                                                                               | Capita quando si rivede il collegamento al corpo idrico: raro, ma obbliga a riallineare le copie.                                                                  |

## 2. Modellazione (max 120 parole per relazione)

Relazione 1: stazione → misure annuali

**Cardinalità:** 1:N (una stazione ha da 1 a 12 anni di misure nel 2012–2023).

**Scelta:** referencing con riferimento esteso: ogni anno è un documento con `stazione_id` e una copia dei campi della stazione usati nei filtri (area, paese, categoria d'acqua, posizione, celle H3).

**Alternative scartate:**

- (1) Incorporare le misure annuali nella stazione. Sono entità distinte: la stazione esiste a prescindere e chi la consulta non vuole sempre le sue misure, né il contrario. Inoltre OP5 scrive un solo anno e OP1 e OP3 filtrano per anno su tutte le stazioni.
- (2) Riferimento puro, senza copiare i campi della stazione: richiederebbe un `$lookup` sulle stazioni a ogni filtro per area o cella.

**Operazioni che motivano la scelta:** OP1, OP3, OP5.

**Rischio al crescere dei dati:** crescono i documenti, non la loro dimensione. Se una stazione cambia (OP8, correzione delle celle), i campi copiati vanno riallineati con un `updateMany` su `stazione_id`.

Esempio (`stazioni`):

```js
{ _id: "WB:ITR1101618PO", fonte: "Waterbase", area: "Europa", paese: "IT", codice: "ITR1101618PO",
  schemi_codice: ["eu"], categoria_acqua: "RW", nome: "RIO CATIGNANO SECTION 1 CIA",
  posizione: { type: "Point", coordinates: [13.30158, 43.28122] }, nel_perimetro: true,
  corpo_idrico: { codice: "IT11_R016_070_TR01_A", nome: "RIO CATIGNANO SECTION 1 CI-A",
                  tipo: "riverWaterBody", distretto: "DISTRETTO APPENNINO CENTRALE" },
  misure: { n: 497, primo_anno: 2020, ultimo_anno: 2024, n_sostanze: 94 },
  celle: [ { h3: "851e85d7fffffff", h3_r3: "831e85fffffffff", peso: 1, origine: "posizione" } ],
  celle_esito: "posizione" }
```

Esempio (`misure_annuali`, 2 sostanze su 6 mostrate):

```js
{ _id: "WB:ATKK30500752:2012", stazione_id: "WB:ATKK30500752", anno: 2012,
  fonte: "Waterbase", area: "Europa", paese: "AT", categoria_acqua: "GW", nel_perimetro: true,
  posizione: { type: "Point", coordinates: [14.83305, 47.92255] },
  celle: [ { h3: "851e14affffffff", h3_r3: "831e14fffffffff", peso: 1, origine: "posizione" } ],
  riepilogo: { n_rilevate: 4, superamenti_mac: 0, sopra_eqs_media: 0 },
  sostanze: [
    { id: "CAS_122-34-9", n: 1, rilevate: 1, freq: 1, media_ug_l: 0.02, max_ug_l: 0.02,
      superamenti_mac: 0, supera_eqs_media: false, n_sc: 1, rilevate_sc: 1 },
    { id: "CAS_15972-60-8", n: 1, rilevate: 1, freq: 1, media_ug_l: 0.02, max_ug_l: 0.02,
      superamenti_mac: 0, supera_eqs_media: false, n_sc: 1, rilevate_sc: 0 },
    … ] }
```

---

Relazione 2: anno di misure ↔ sostanze

**Cardinalità:** N:M.

**Scelta:** ibrido. I risultati per sostanza sono un array nel documento della misura annuale; ogni elemento rimanda a `sostanze` con il solo `id` (le sostanze USA fuori elenco EEA hanno solo il `nome`). Soglie e classe restano in `sostanze`, la soglia comune di rilevamento in `soglie_comuni`. Un `riepilogo` riassume l'array, e il validatore rifiuta le scritture in cui non coincide con le sostanze.

**Alternativa scartata:** un documento per stazione-anno-sostanza (milioni di documenti), mentre OP1 e OP5 trattano un anno intero in un accesso.

**Operazioni che motivano la scelta:** OP1, OP3, OP5.

**Rischio al crescere dei dati:** l'array è limitato dalle sostanze misurate, quindi i documenti restano lontani dai 16 MB. Se cambia una soglia va ricalcolato `supera_eqs_media`.

Esempio (`sostanze`):

```js
{ _id: "CAS_634-66-2", nome: "1,2,3,4-tetrachlorophene", usi: ["Metabolite"], classe: "metabolita",
  insetticida: false, cas: "634-66-2", eqs: { media_annua_ug_l: 0.32 } }
```

---

Relazione 2b: sostanza ↔ soglie

**Cardinalità:** 1:1 (una soglia comune per sostanza).

**Scelta:** referencing. Soglia e classe restano nel documento della sostanza (`sostanze`), la soglia comune di rilevamento in `soglie_comuni`, con lo stesso `_id`. Le misure rimandano alla sostanza con il solo `id`.

**Alternativa scartata:**

- (1) copiare soglia e classe in ogni elemento delle misure annuali, perché un cambio di legge obbligherebbe a riscriverle ovunque.
- (2) modellare campioni e misure singole come documenti separati, che moltiplicherebbe i documenti ben oltre le misure annuali

**Operazioni che motivano la scelta:** OP3.

**Rischio al crescere dei dati:** se cambia una soglia va ricalcolato `supera_eqs_media` nelle misure.

Esempio (`soglie_comuni`):

```js
{ _id: "CAS_1007-28-9", loq_mediano_europa_ug_l: 0.01, loq_mediano_usa_ug_l: 0.02, soglia_ug_l: 0.02,
 periodo: "2012-2023",
 criterio: "il piu' alto dei due limiti di quantificazione mediani (Europa, USA); limiti <= 0 esclusi" }
```

---

Relazione 3: osservazione → pixel

**Cardinalità:** N:1 (molte osservazioni, anche moltissime, nello stesso pixel; i pixel di controllo non ne hanno).

**Scelta:** referencing. `osservazioni.pixel` contiene l'`_id` del pixel; il pixel conserva il conteggio `lucciole`. Sono due entità che vivono separate, e da un'osservazione si raggiungono luce e suolo tramite il suo pixel. Tenerle separate permette di seguire negli anni l'andamento del pixel (luce, perdita di alberi) e delle osservazioni collegate. In un rapporto 1:N con N potenzialmente molto grande la regola standard è riferire dal lato N.

**Alternative scartate:**

- (1) Incorporare luce e suolo in ogni osservazione: duplicherebbe i dati del pixel per tutte le osservazioni che vi cadono, e i pixel di controllo resterebbero senza documento, mentre OP4 li confronta proprio con quelli con lucciole.
- (2) Incorporare le osservazioni nel pixel: l'array crescerebbe a ogni rilievo inviato (OP6) e diventerebbe sempre più pesante con gli anni.

**Operazioni che motivano la scelta:** OP1, OP4, OP6, OP7.

**Rischio al crescere dei dati:** nessun array senza limite. OP6 deve trovare il pixel del nuovo rilievo e aggiornarne `lucciole`; senza transazioni il conteggio si ricalcola dalle osservazioni.

Esempio (`osservazioni`):

```js
{ _id: "GBIF:1019823387", fonte: "GBIF", tipo: "presenza", area: "USA", paese: "US", stato: "Ohio",
  contea: { nome: "Wayne", gadm: "USA.36.86_1" },
  posizione: { type: "Point", coordinates: [-82.109167, 40.915556] },
  cella_h3: "852ab32bfffffff", cella_h3_r3: "832ab3fffffffff", presente: true, nel_perimetro: true,
  uso: { risoluzione_5: true, evento: true, m2: false },
  problemi: ["incertezza_ignota", "senza_anno", "fuori_filtri_cubo"],
  gbif: { specie: "Photinus pyralis", genere: "Photinus", rango: "SPECIES", taxon: "4GSXS",
          nome_accettato: "Photinus pyralis (Linnaeus, 1758)", tipo_record: "PRESERVED_SPECIMEN",
          individui: 1, stadio: "Adult", dataset: "84ab7b76-f762-11e1-a439-00145eb45e9a",
          editore: "Museum of Biological Diversity, The Ohio State University", licenza: "CC_BY_4_0" },
  pixel: "h09v04_2180_1893" }
```

Esempio (`pixel`, 2 anni su 12 mostrati):

```js
{ _id: "h05v04_0267_1732", tipo: "osservazione", area: "USA", cella_h3: "8528d163fffffff",
  posizione: { type: "Point", coordinates: [-122.78125, 48.885416666666664] },
  lucciole: 1, chioma_2000_pct: 83.82,
  anni: [
    { anno: 2012, luce_nw_cm2_sr: 0.8000756502151489, qualita_luce: 0, passaggi: 26, perdita_pct: 0, perdita_cumulata_pct: 0 },
    { anno: 2013, luce_nw_cm2_sr: 0.8218609094619751, qualita_luce: 0, passaggi: 29, perdita_pct: 0, perdita_cumulata_pct: 0 },
    … ],
  copertura: { fonte: "ESA WorldCover 2021 v200",
               gruppi: { bosco: 84.72, prati: 11.32, arbusti: 0, agricolo: 0, urbano: 0.56,
                         suolo_nudo_neve: 0.08, acqua: 3.32, zone_umide: 0 } } }
```

---

Relazione 4: pixel, zone, regioni e sforzo → dati per anno

**Cardinalità:** 1:N limitata. Ogni pixel, zona o regione ha un valore per ciascun anno (ad esempio la luce di un pixel o le visite di una zona): al massimo 12 anni per pixel e sforzo, 30 per zone e regioni.

**Scelta:** embedding. I dati anno per anno stanno in un array dentro il documento dell'entità (`anni` per pixel e sforzo, `visite` per le zone, `notti` per le regioni). Gli anni sono pochi e sempre letti insieme all'entità, quindi un solo documento contiene tutta la serie.

**Alternativa scartata:** un documento per ogni entità e anno (fino a 12 volte i documenti dei pixel), mentre OP1 e OP4 leggono sempre tutta la serie di un pixel o di una zona: servirebbero molte letture invece di una.

**Operazioni che motivano la scelta:** OP1, OP4, OP5, OP7.

**Rischio al crescere dei dati:** gli array non crescono senza limite, perché `maxItems` nel validatore li ferma (vale anche per `anni` di `pixel`, relazione 3). Un anno nuovo si aggiunge con `$push`, e succede di rado perché i dati sono annuali.

Esempio (`sforzo_insetti`):

```js
{ _id: "85001aaffffffff", cella_h3_r3: "83001afffffffff",
  anni: [ { anno: 2016, osservazioni: 4, quadrati_1km: 3 } ],
  totale: { osservazioni: 4, anni_con_dati: 1 } }
```

Esempio (`zone_turistiche`, senza il poligono `confine`; 2 celle e 2 anni mostrati):

```js
{ _id: "Assateague Island NS", paese: "USA", nota_per_lucciole: true, codice_nps: "ASIS",
  tipo_unita: { sigla: "NS", nome: "National Seashore", categoria: "naturale" },
  posizione: { type: "Point", coordinates: [-75.23533637197585, 38.07591418580032] }, area_km2: 197.309,
  celle: [ { h3: "852a1a4bfffffff", h3_r3: "832a1afffffffff", peso: 0.144241 },
           { h3: "852aa9a3fffffff", h3_r3: "832aa9fffffffff", peso: 0.315847 }, … ],
  celle_origine: "confine",
  visite: [ { anno: 2012, visite: 2154859, posizione_classifica: 40 },
            { anno: 2013, visite: 2056828, posizione_classifica: 39 }, … ],
  lucciole: { fonte: "Southern Living",
              url_fonte: "https://www.southernliving.com/where-to-find-fireflies-in-the-south-8652789" },
  cella_h3: "852aa9b3fffffff", pixel: "h10v05_0461_1143" }
```

Esempio (`regioni_turismo`, senza il poligono `confine`; 2 celle e 2 anni mostrati):

```js
{ _id: "AL01", paese: "AL", nome: "Veri", versione_nuts: "2024",
  posizione: { type: "Point", coordinates: [19.986743, 41.948699] }, area_km2: 10825.069,
  celle: [ { h3: "851ed413fffffff", h3_r3: "831ed4fffffffff", peso: 0.012905 },
           { h3: "851ed417fffffff", h3_r3: "831ed4fffffffff", peso: 0.008777 }, … ],
  celle_origine: "confine",
  notti: [ { anno: 2018, notti: 915992, codice: "e" }, { anno: 2019, notti: 1078360, codice: "e" }, … ] }
```

---

Relazione 5: osservazioni, pixel, stazioni, zone e regioni ↔ cella H3

**Cardinalità:** N:1 per osservazioni, pixel e zone senza confine (ognuno cade in una sola cella, ma in una cella ne cadono molti). N:M per le stazioni (il corpo idrico attraversa più celle) e per i confini di zone e regioni (coprono più celle, e una cella può essere coperta da più zone).

**Scelta:** la cella non è una collezione: il suo codice è incorporato (`cella_h3`) o, per N:M, in un array `celle` di {h3, h3_r3, peso}, con pesi che nelle stazioni sommano a 1 (`$expr`).

**Alternativa scartata:** una collezione `celle`, o un confronto geometrico (`$geoIntersects`) a ogni consultazione: OP1 diventerebbe un join spaziale invece di un'uguaglianza su un codice indicizzato.

**Operazioni che motivano la scelta:** OP1, OP4, OP7, OP8.

**Rischio al crescere dei dati:** array fissi, perché la griglia non cambia (per le stazioni al massimo 49 celle, D25). Togliere una cella a una stazione (OP8) obbliga a rinormalizzare i pesi e a riallineare la copia delle celle nelle misure annuali. L'OP7 unisce più collezioni per cella: conviene ridurre ogni fonte a una riga per cella prima del `$lookup`.

Esempio (la stessa cella vista dalle diverse collezioni; documenti completi nelle relazioni 1, 3 e 4):

```js
// N:1 — un'osservazione e un pixel cadono in una sola cella: codice incorporato
{ _id: "GBIF:1019823387", …, cella_h3: "852ab32bfffffff", cella_h3_r3: "832ab3fffffffff", … }
// N:M — una regione copre più celle, ciascuna con la quota di superficie
{ _id: "AL01", …, celle: [ { h3: "851ed413fffffff", h3_r3: "831ed4fffffffff", peso: 0.012905 },
                          { h3: "851ed417fffffff", h3_r3: "831ed4fffffffff", peso: 0.008777 }, … ] }
// 1:1 — lo sforzo di osservazione ha un documento per cella, con la cella come _id
{ _id: "85001aaffffffff", cella_h3_r3: "83001afffffffff", anni: [ … ], totale: { … } }
```

---

## 3. Validazione (max 100 parole)

Le 8 collezioni caricate hanno un `$jsonSchema` (`strict`, `error`) con una `description` per campo (`schema/`); non `soglie_comuni`, derivata.

- **tipi e campi obbligatori**: un documento incompleto sparirebbe dai conteggi;
- **enum** (area, fonte, classe…): varianti come "EU" spezzerebbero i raggruppamenti;
- **range** (anni, percentuali, concentrazioni ≥ 0): niente valori impossibili;
- **pattern** su identificativi e celle H3: OP1 confronta codici esatti;
- **`maxItems`** sulle serie annuali;
- **`$expr`**: pesi delle celle che sommano a 1 (anche dopo la correzione di OP8), riepilogo coerente con le sostanze;

Esempio di inserimento rifiutato: `schema/test_rifiuti.js`, prova 1 → `classe: "pesticida"` non è nell'`enum` →

```
Document failed validation
{ failingDocumentId: 'CAS_000-00-0',
  details: { operatorName: '$jsonSchema',
    schemaRulesNotSatisfied: [ { operatorName: 'properties',
      propertiesNotSatisfied: [ { propertyName: 'classe',
        description: "Classe principale usata nei confronti (insetticida se tra gli usi c'e' Insecticide)",
        details: [ { operatorName: 'enum',
          specifiedAs: { enum: ['insetticida', 'erbicida', 'fungicida', 'acaricida', 'nematicida', 'metabolita', 'altro'] },
          reason: 'value was not found in enum', consideredValue: 'pesticida' } ] } ] } ] } }
```

Prova 4 → `riepilogo.n_rilevate: 2` con una sola sostanza rilevata, regola `$expr` →

```
Document failed validation
{ failingDocumentId: 'WB:PROVA:2020',
  details: { operatorName: '$and', clausesNotSatisfied: [ { index: 1,
    details: { operatorName: '$expr', specifiedAs: { '$expr': { '$and': [ … ] } },
               reason: 'expression did not match', expressionResult: false } } ] } }
```

Con `$expr` MongoDB non dice quale condizione fallisce: le regole esprimibili in `$jsonSchema` restano lì.

Vincoli NON imposti e motivo: `posizione` obbligatoria: 6.568 stazioni e 4.437 osservazioni senza coordinate restano utili (celle dal corpo idrico). Esistenza di pixel, stazione e sostanze referenziati: MongoDB non ha chiavi esterne, quindi li controllano le operazioni di inserimento (OP5, OP6).

## 4. CRUD (max 80 parole)

| Operazione                                                                                                             | File                                | OP di riferimento (sezione 1) |
| ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------- | ----------------------------- |
| Create: invio di un rilievo (osservazione in un pixel esistente, con `$inc` su `lucciole`)                             | `crud/C1_invio_rilievo.js`          | OP6                           |
| Create o aggiornamento: misura annuale di una stazione (se l'anno c'è già viene sostituito: `replaceOne` con `upsert`) | `crud/C2_misura_annuale_upsert.js`  | OP5                           |
| Create: nuova stazione che copre più celle                                                                             | `crud/C3_nuova_stazione.js`         | OP5                           |
| Read: lucciole vicino a me                                                                                             | `queries/Q1_lucciole_vicine.js`     | OP2                           |
| Read: pressioni a confronto in una cella e nei 6 vicini (`$in` sui codici H3)                                          | `queries/P3_pressioni_confronto.js` | OP4                           |
| Read: statistiche OLAP su pressioni e osservazioni                                                                     | `queries/P4_statistiche_olap.js`    | OP7                           |
| Update: aggiunta di una sostanza a una misura annuale esistente (`$push`, `$inc`)                                      | `crud/U1_aggiungi_sostanza.js`      | OP5                           |
| Delete: ritiro di un rilievo sbagliato (con correzione di `lucciole`)                                                  | `crud/D1_ritiro_rilievo.js`         | OP6                           |
| Delete: rimozione di una cella da una stazione (con rinormalizzazione dei pesi)                                        | `crud/D2_rimuovi_cella.js`          | OP8                           |

Coerenza dei dati duplicati. Alcuni dati sono copiati in più punti e vanno tenuti allineati:

- **Dati della stazione** (area, paese, categoria d'acqua, posizione, celle) copiati in `misure_annuali`: la Create della misura li legge dalla stazione. Se la stazione cambia (OP8), un `updateMany` su `stazione_id` aggiorna tutti i suoi anni.
- **`riepilogo`** (conteggi sulle sostanze) dentro la misura: si aggiorna nello stesso update che modifica `sostanze`. Il validatore rifiuta i valori incoerenti.
- **`lucciole`** sul pixel: `$inc` a ogni invio o ritiro di un rilievo (OP6). Il server è singolo e non ha transazioni, ma il contatore si può ricalcolare dalle osservazioni.

Nota: `sforzo_insetti` è una collezione di supporto per le statistiche di OP7.

- **Cosa contiene:** un documento per esagono H3, con lo sforzo di osservazione sugli insetti per anno (numero di osservazioni e quadrati da 1 km coperti).
- **A cosa serve:** a controllare, a parità di condizioni di osservazione, se i problemi delle lucciole si vedono anche negli altri insetti. È un'analisi statistica fatta una volta, non una funzione dell'applicazione.
- OP7 la legge per cella con `_id`, quindi non servono indici extra.

## 5. Indici (max 100 parole per indice)

| Indice                                                   | OP servite    | Stage prima → dopo            | docsExamined prima → dopo | keysExamined prima → dopo | nReturned | ms prima → dopo | File explain                                                                            |
| -------------------------------------------------------- | ------------- | ----------------------------- | ------------------------- | ------------------------- | --------- | --------------- | --------------------------------------------------------------------------------------- |
| `stazioni._id` (predefinito)                             | OP5, OP8      | `COLLSCAN` → `EXPRESS_IXSCAN` | 109.591 → 1               | 0 → 1                     | 1         | ≈70 → 0,2       | `explain/stazioni_id_prima.json`, `explain/stazioni_id_dopo.json`                       |
| `misure_annuali {stazione_id, anno}` (unico)             | OP8, OP5      | `COLLSCAN` → `IXSCAN`         | 165.833 → 1               | 0 → 1                     | 1         | 2.734 → 2,2     | `explain/misure_stazione_prima.json`, `explain/misure_stazione_dopo.json`               |
| `misure_annuali {celle.h3, anno}`                        | OP1, OP7      | `COLLSCAN` → `IXSCAN`         | 165.833 → 3               | 0 → 3                     | 3         | 1.162 → 5,2     | `explain/misure_cella_prima.json`, `explain/misure_cella_dopo.json`                     |
| `misure_annuali {sostanze.id, anno}` (sostanza rara, 7%) | OP3           | `COLLSCAN` → `IXSCAN`         | 165.833 → 12.104          | 0 → 12.104                | 12.104    | ≈1.690 → 25     | `explain/misure_sostanza_rara_prima.json`, `explain/misure_sostanza_rara_dopo.json`     |
| `zone_turistiche.celle.h3_1`                             | OP1, OP4, OP7 | `COLLSCAN` → `IXSCAN`         | 367 → 1                   | 0 → 1                     | 1         | 1,3 → 0,35      | `explain/zone_h3_prima.json`, `explain/zone_h3_dopo.json`                               |
| `regioni_turismo.celle.h3_1`                             | OP1, OP7      | `COLLSCAN` → `IXSCAN`         | 343 → 2                   | 0 → 2                     | 2         | 19,4 → 1,7      | `explain/regioni_h3_prima.json`, `explain/regioni_h3_dopo.json`                         |
| `osservazioni.posizione_2dsphere`                        | OP2           | `COLLSCAN` → `IXSCAN`         | 193.610 → 189             | 0 → 197                   | 174       | ≈369 → 7        | `explain/osservazioni_posizione_prima.json`, `explain/osservazioni_posizione_dopo.json` |
| `osservazioni {cella_h3, anno}`                          | OP1, OP7      | `COLLSCAN` → `IXSCAN`         | 193.610 → 1               | 0 → 1                     | 1         | ≈81 → 0,26      | `explain/osservazioni_cella_prima.json`, `explain/osservazioni_cella_dopo.json`         |
| `pixel.cella_h3`                                         | OP4           | `COLLSCAN` → `IXSCAN`         | 575.654 → 265             | 0 → 265                   | 265       | ≈343 → 0,7      | `explain/pixel_cella_prima.json`, `explain/pixel_cella_dopo.json`                       |

**Indici composti – ordine dei campi (se ESR)**

Vale per `{stazione_id, anno}`, `{celle.h3, anno}`, `{sostanze.id, anno}` e `{cella_h3, anno}`.

- **Filtro:** uguaglianza su entrambi i campi, senza Sort né Range. Di ESR resta solo la E.
- **Ordine:** prima il campo che scarta di più (stazione, cella o sostanza), poi l'anno, che rifinisce.
- **Vantaggio del prefisso:** lo stesso indice serve anche le ricerche sul solo primo campo (OP8 cerca per stazione, senza anno).
- **Array:** `celle.h3` e `sostanze.id` sono array, quindi questi indici sono multikey.

**Indici scartati (e perché)**

1. `osservazioni.cella_h3` da solo
   - **Test:** stessa ricerca (cella + anno) con l'indice singolo e con il composto `{cella_h3, anno}`.
     - Solo `cella_h3`: legge 3.289 documenti per restituirne 353 (8,0 ms), perché poi deve filtrare per anno. File: `explain/osservazioni_cella_solo_h3.json`.
     - Composto `{cella_h3, anno}`: ne legge 353 su 353 (0,9 ms). File: `explain/osservazioni_cella_composto.json`.
   - **Ridondante:** il composto serve già anche le ricerche per sola cella.
2. `osservazioni.pixel`
   - **Nessuno cerca le osservazioni per pixel:** il flusso va sempre dall'osservazione al pixel, mai al contrario.
   - **Inserimento (OP6):** l'osservazione porta il codice del suo pixel; si incrementa `lucciole` sul pixel con una ricerca per `_id` (indice predefinito di `pixel`).
   - **Statistiche e schede annuali:** per sapere quanti pixel di una cella hanno osservazioni si legge `pixel` (campo `lucciole`, condizione `lucciole > 0`), senza contare le osservazioni una per una.
   - **Ricalcolo del contatore:** manutenzione rara che legge comunque tutta la collezione.
3. `pixel {cella_h3, tipo}` (si tiene solo `cella_h3`)
   - **Test:** stessa ricerca (cella + tipo `osservazione`) sulla cella più grande provata, 265 pixel.
     - Solo `cella_h3`: legge 265 pixel e ne restituisce 247 (circa 0,8 ms). File: `explain/pixel_cella_tipo_solo_h3.json`.
     - Composto `{cella_h3, tipo}`: ne legge 247 su 247 (circa 0,7-0,9 ms). File: `explain/pixel_cella_tipo_composto.json`.
   - `tipo` scarta poco, perché in quella cella 247 pixel su 265 sono di tipo `osservazione`. Una cella ha pochi pixel, quindi filtrarli a mano costa quasi niente.
   - **Differenza da `osservazioni`:** lì una cella contiene migliaia di documenti e il secondo campo serve; qui no.
4. `pixel {area, tipo, lucciole}`
   - **Chi lo userebbe:** solo P4 (statistiche OLAP), che calcola un trend generale su tutti i pixel e quindi legge quasi tutta la collezione. Un indice non fa risparmiare lettura.
   - **Poco selettivo:** `controllo` è il 90% dei 575.654 pixel (516.888) e `area` divide la collezione quasi a metà (Europa e USA).
   - **`lucciole` non aggiunge nulla:** su 58.766 pixel di osservazione, 58.417 hanno `lucciole > 0` (il 99%), quindi la condizione coincide quasi con `tipo = osservazione`.
   - **Costo:** 2,9 MB di spazio e un aggiornamento in più a ogni incremento del contatore `lucciole` (OP6).
5. `sostanze.nome` e `sostanze.nomi_usa`
   - **Collezione piccola:** 302 documenti.
   - **Test (senza indice):** la ricerca per nome fa un `COLLSCAN` su 302 documenti e restituisce 1 documento in circa 381 µs.
   - **Perché non servono:** a questa dimensione la scansione completa costa meno di quanto costerebbe mantenere due indici da aggiornare ad ogni scrittura.

**Perché ne teniamo pochi:** ogni inserimento in `osservazioni` (OP6, frequenza A in estate) aggiorna tutti gli indici. Per lo stesso motivo su `stazioni` non c'è nessun indice oltre a `_id`: nessuna OP li usa.

## 6. Query e aggregation

| Query                                                                                                                                         | OP  | File                                     | Operatori                                                                                                                                |
| --------------------------------------------------------------------------------------------------------------------------------------------- | --- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Q1: le 20 osservazioni con lucciole più recenti entro 25 km da un punto                                                                       | OP2 | `queries/Q1_lucciole_vicine.js`          | `$geoWithin`/`$centerSphere`, confronto (`$gte`), proiezione, `sort`, `limit`                                                            |
| Q2: stazioni-anno con una sostanza sopra la soglia di media annua, dove il laboratorio poteva giudicarlo                                      | OP3 | `queries/Q2_sostanza_sopra_soglia.js`    | array (`$elemMatch` con tre condizioni sullo stesso elemento), confronto (`$gte`, `$lte`), proiezione posizionale (`sostanze.$`), `sort` |
| Q3: punti di controllo bui e verdi (senza lucciole) in una cella e nei vicini, in uno degli anni con la luce dei controlli (2012, 2017, 2023) | OP4 | `queries/Q3_punti_bui_senza_lucciole.js` | `$in`, logico (`$or`), array (`$elemMatch`), confronto, proiezione `$elemMatch`, `sort`                                                  |

**P1 — profilo di una sostanza (OP3)**, `queries/P1_profilo_sostanza.js`

| Stage     | Ruolo (1 riga)                                                                                          |
| --------- | ------------------------------------------------------------------------------------------------------- |
| `$match`  | stazioni-anno 2012–2023 nel perimetro che contengono la sostanza                                        |
| `$unwind` | un documento per ogni sostanza misurata                                                                 |
| `$match`  | tiene solo l'elemento della sostanza cercata                                                            |
| `$group`  | comprime per area, limite di quantificazione ed esito: da decine di migliaia di elementi a pochi gruppi |
| `$lookup` | prende soglia e nome da `sostanze`                                                                      |
| `$set`    | porta soglia e nome al primo livello e segna i gruppi giudicabili (limite ≤ soglia)                     |
| `$group`  | per area: stazioni-anno, giudicabili, superamenti, campioni e rilevamenti sopra la soglia comune        |
| `$set`    | frequenza sopra la soglia comune e quota di superamenti tra i giudicabili                               |
| `$sort`   | ordina per area                                                                                         |

L'ordine influisce? Sì: il primo `$match` usa l'indice; il `$group` di compressione prima del `$lookup` fa leggere la soglia per pochi gruppi invece che per ogni elemento.

**P2 — scheda di un'area (OP1)**, `queries/P2_scheda_area.js`

| Stage                         | Ruolo (1 riga)                                                                                            |
| ----------------------------- | --------------------------------------------------------------------------------------------------------- |
| `$documents`                  | crea il documento di partenza con cella e anno richiesti                                                  |
| `$lookup` (`osservazioni`)    | osservazioni della cella nell'anno, per fonte, con e senza lucciole                                       |
| `$lookup` (`pixel`)           | luce (ultimo anno disponibile), perdita di alberi e uso del suolo medi, con e senza lucciole              |
| `$lookup` (`misure_annuali`)  | stazioni misurate nella cella e sostanze sopra soglia, con nome, soglia e se il superamento è giudicabile |
| `$lookup` (`zone_turistiche`) | visite delle zone NPS, ripartite sulla cella con il peso                                                  |
| `$lookup` (`regioni_turismo`) | notti delle regioni NUTS 2, ripartite sulla cella con il peso                                             |
| `$project`                    | compone la scheda                                                                                         |

L'ordine influisce? Dentro ogni `$lookup` sì: il filtro per cella (sul campo indicizzato) viene prima dei raggruppamenti; l'ordine dei `$lookup` tra loro no, sono indipendenti.

**P3 — pressioni a confronto, cella e vicini (OP4)**, `queries/P3_pressioni_confronto.js`

| Stage                         | Ruolo (1 riga)                                                                                             |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `$match`                      | pixel della cella e dei suoi 6 vicini (`$in`)                                                              |
| `$set`                        | estrae dalla serie annuale l'anno richiesto (2012, 2017 o 2023: gli anni con la luce dei controlli, D19)   |
| `$group`                      | per cella e presenza di lucciole: pixel, luce, perdita di alberi, bosco medi                               |
| `$lookup` (`zone_turistiche`) | visite delle zone NPS (USA) che coprono la cella, ripartite con il peso                                    |
| `$lookup` (`regioni_turismo`) | notti delle regioni NUTS 2 (Europa) che coprono la cella, ripartite con il peso                            |
| `$set`                        | visite e notti della cella in due campi separati (`null` se nessuna zona o regione la copre: non misurato) |
| `$sort`                       | dalla cella con più luce media                                                                             |

L'ordine influisce? Sì: il `$match` iniziale usa l'indice su `cella_h3`; i due `$lookup` dopo il `$group` girano una volta per cella e tipo (al più 14) invece che per ogni pixel.

**P4 — statistiche sulle pressioni (OP7)**, `queries/P4_statistiche_olap.js`

| Stage                                            | Ruolo (1 riga)                                                                           |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| `$set`                                           | tiene nell'array `anni` solo 2012, 2017 e 2023, gli anni con la luce dei controlli (D19) |
| `$unwind`                                        | una riga per pixel e anno                                                                |
| `$match`                                         | tiene le righe che hanno la luce                                                         |
| `$group`                                         | per cella e anno: luce, bosco e urbano medi, pixel con lucciole e pixel di controllo     |
| `$lookup` (`osservazioni`)                       | lucciole della cella nell'anno                                                           |
| `$lookup` (`sforzo_insetti`)                     | osservazioni di tutti gli insetti nella cella (l'`_id` è la cella)                       |
| `$lookup` (`misure_annuali`)                     | stazioni nella cella e nell'anno, con i superamenti di soglia                            |
| `$lookup` (`zone_turistiche`, `regioni_turismo`) | visite e notti ripartite sulla cella con il peso                                         |
| `$set`                                           | riduce ogni fonte a un valore per cella e anno e assegna la fascia di luce               |
| `$group`                                         | per anno, area e fascia di luce: somme e medie                                           |
| `$set`                                           | tasso normalizzato: lucciole diviso osservazioni di tutti gli insetti                    |
| `$sort`                                          | per anno, area e fascia                                                                  |

L'ordine influisce? Sì: il primo `$group` riduce circa 1,7 milioni di righe pixel-anno a una riga per cella e anno prima dei `$lookup`, così ognuno gira una volta per cella e non per ogni pixel, usando il suo indice per cella e anno. Limite: i risultati mostrano coincidenze, non cause (i controlli sono 20 per esagono e le osservazioni seguono la presenza di persone).

## 7. Riflessione critica e uso dell'AI (max 250 parole)

Parti in cui è stata usata l'AI:
Un suggerimento rifiutato e perché:
La decisione di cui siamo meno convinti:
