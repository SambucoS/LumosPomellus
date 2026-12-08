# Relazione – Lumos

Componenti:

Salvatore Sambuco, [matricola];

Gioia Iannuzzi, IE22700036

## Dominio e applicazione (max 150 parole)

Le lucciole sono in calo in Europa e Nord America. Le cause ipotizzate sono la luce artificiale notturna, i pesticidi, la perdita di habitat e la pressione turistica, ma i dati che le misurano vengono da fonti pubbliche diverse, con unità spaziali e temporali diverse. Il database li riunisce per il periodo 2012–2023 su una griglia esagonale comune (H3): osservazioni di lucciole, misure di pesticidi nelle acque, luce notturna da satellite, uso del suolo e perdita di alberi, presenze turistiche e, come misura dello sforzo di osservazione, le segnalazioni degli altri insetti. L'applicazione è un atlante per ricercatori ed enti parco: per un'area o un punto mostra nello stesso esagono le lucciole e le pressioni che vi agiscono, confronta sostanze e territori tra Europa e USA e raccoglie i rilievi dei volontari. Mostra coincidenze, non dimostra cause. Fonti e preprocessing sono descritti in `homework1/README.md`.

## 1. Operazioni e workload

| ID  | Operazione                                                                                                                                                              | Tipo (R/W) | Frequenza stimata (A/M/B) | Dati coinvolti                                                                                                                                                                     | Campi di filtro/ordinamento                                                                                                                                     | Motivazione della stima (1-2 righe)                                                                                                                                |
| --- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- | ------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| OP1 | **Scheda di un'area**: per un esagono e un anno mostra le lucciole osservate e le pressioni che vi agiscono                                                             | R          | A                         | osservazioni di lucciole; luce notturna e uso del suolo dei punti dell'esagono; misure di pesticidi delle stazioni nell'esagono, con le sostanze sopra soglia; presenze turistiche | esagono (uguaglianza), anno (uguaglianza o intervallo)                                                                                                          | È la schermata principale dell'atlante: ogni consultazione della mappa apre la scheda di uno o più esagoni.                                                        |
| OP2 | **Lucciole vicino a me**: le osservazioni più vicine a un punto                                                                                                         | R          | A                         | osservazioni di lucciole (luogo, fonte)                                                                                                                                            | posizione (distanza da un punto, ordinamento per distanza crescente), primi N risultati                                                                         | La usano volontari e visitatori prima di uscire, soprattutto nelle sere d'estate. È la più frequente lato pubblico.                                                |
| OP3 | **Profilo di una sostanza**: dove e quante volte un pesticida è stato rilevato e ha superato la soglia, Europa e USA a confronto                                        | R          | M                         | misure annuali delle stazioni; sostanza, con soglia e classe; area                                                                                                                 | sostanza (uguaglianza), superamento della soglia (sì/no), anno (intervallo); raggruppamento per area                                                            | Analisi mirate dei ricercatori, qualche volta a settimana. Non la usa il pubblico.                                                                                 |
| OP4 | **Pressioni a confronto**: per un esagono e quelli adiacenti, luce, suolo e turismo dove ci sono lucciole e dove no                                                     | R          | M                         | punti con e senza lucciole: luce notturna, uso del suolo, perdita di alberi; presenze turistiche per esagono                                                                       | esagono e suoi vicini (insieme di codici), presenza di lucciole (uguaglianza), luce (intervallo), uso del suolo (insieme di valori); ordinamento per luce media | Serve agli enti parco per relazioni e piani di gestione, periodici ma non quotidiani. Include i vicini perché luce e pesticidi agiscono anche dalle celle intorno. |
| OP5 | **Aggiornamento annuale delle misure**: arriva l'anno di misure di una stazione (se la stazione è nuova la si registra prima; l'anno si crea, o si aggiorna se c'è già) | W          | B                         | stazione e suoi dati descrittivi; misure annuali (elenco delle sostanze con i valori, riepilogo dell'anno)                                                                         | stazione + anno (uguaglianza, identifica un solo anno)                                                                                                          | Le misure delle acque vengono pubblicate una volta l'anno; nuove stazioni e revisioni sono sporadiche.                                                             |
| OP6 | **Invio di un rilievo serale**: un volontario registra luogo, data e lucciole contate (anche zero), collegati al punto in cui cadono; un rilievo sbagliato si ritira    | W          | A d'estate, B d'inverno   | rilievo di lucciole; punto ed esagono in cui cade                                                                                                                                  | inserimento; ritiro per identificativo del rilievo                                                                                                              | I rilievi si fanno ogni settimana da giugno ad agosto, da migliaia di volontari. Fuori stagione quasi nulla. I ritiri sono rari.                                   |
| OP7 | **Correzione delle celle di una stazione**: si toglie una cella assegnata per errore e si ricalcolano i pesi                                                            | W          | B                         | stazione e celle con pesi; misure annuali che ne copiano le celle                                                                                                                  | stazione (uguaglianza), cella (uguaglianza)                                                                                                                     | Capita quando si rivede il collegamento al corpo idrico: raro, ma obbliga a riallineare le copie.                                                                  |

## 2. Modellazione (max 120 parole per relazione)

Relazione 1: stazione → misure annuali

**Cardinalità:** 1:N (da 1 a 12 anni di misure per stazione nel 2012–2023).

**Scelta:** referencing esteso: ogni anno è un documento con `stazione_id` e una copia dei campi della stazione usati nei filtri (area, paese, categoria d'acqua, posizione, celle H3).

**Alternative scartate:**

- (1) Misure nella stazione: entità distinte; OP5 scrive un solo anno e OP1 e OP3 filtrano per anno su tutte le stazioni.
- (2) Riferimento puro: servirebbe un `$lookup` a ogni filtro per area o cella.

**Operazioni che motivano la scelta:** OP1, OP3, OP5.

**Rischio al crescere dei dati:** crescono i documenti, non la dimensione. Se una stazione cambia (OP7), un `updateMany` su `stazione_id` riallinea le copie.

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

**Scelta:** ibrido. I risultati per sostanza sono un array nella misura annuale; ogni elemento rimanda a `sostanze` con il solo `id` (le sostanze USA fuori elenco EEA hanno solo il `nome`). Soglie e classe restano in `sostanze`, la soglia comune in `soglie_comuni`. Il `riepilogo` dell'array è controllato dal validatore.

**Alternativa scartata:** un documento per stazione-anno-sostanza (milioni di documenti), mentre OP1 e OP5 trattano un anno intero in un accesso.

**Operazioni che motivano la scelta:** OP1, OP3, OP5.

**Rischio al crescere dei dati:** l'array è limitato dalle sostanze misurate, lontano dai 16 MB. Se cambia una soglia va ricalcolato `supera_eqs_media`.

Esempio (`sostanze`):

```js
{ _id: "CAS_634-66-2", nome: "1,2,3,4-tetrachlorophene", usi: ["Metabolite"], classe: "metabolita",
  insetticida: false, cas: "634-66-2", eqs: { media_annua_ug_l: 0.32 } }
```

---

Relazione 2b: sostanza ↔ soglie

**Cardinalità:** 1:1 (una soglia comune per sostanza).

**Scelta:** referencing. Soglia e classe restano in `sostanze`, la soglia comune di rilevamento in `soglie_comuni`, con lo stesso `_id`. Le misure rimandano alla sostanza con il solo `id`.

**Alternative scartate:**

- (1) Copiare soglia e classe in ogni elemento delle misure annuali: un cambio di legge obbligherebbe a riscriverle ovunque.
- (2) Campioni e misure singole come documenti separati: i documenti si moltiplicherebbero ben oltre le misure annuali.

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

**Cardinalità:** N:1 (moltissime osservazioni nello stesso pixel; i pixel di controllo non ne hanno).

**Scelta:** referencing. `osservazioni.pixel` contiene l'`_id` del pixel, che conserva il conteggio `lucciole`; da un'osservazione si raggiungono luce e suolo tramite il pixel. Con N molto grande si riferisce dal lato N.

**Alternative scartate:**

- (1) Luce e suolo nelle osservazioni: duplicherebbero i dati del pixel, e i pixel di controllo (confrontati in OP4) resterebbero senza documento.
- (2) Osservazioni nel pixel: l'array crescerebbe a ogni rilievo (OP6).

**Operazioni che motivano la scelta:** OP1, OP4, OP6.

**Rischio al crescere dei dati:** nessun array senza limite. OP6 aggiorna `lucciole` sul pixel; senza transazioni il conteggio si ricalcola dalle osservazioni.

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

**Cardinalità:** 1:N limitata: un valore per anno (luce di un pixel, visite di una zona), al massimo 12 anni per pixel e sforzo, 30 per zone e regioni.

**Scelta:** embedding. I dati per anno stanno in un array nell'entità (`anni` per pixel e sforzo, `visite` per le zone, `notti` per le regioni): pochi, letti sempre insieme.

**Alternativa scartata:** un documento per entità e anno (fino a 12 volte i pixel), mentre OP1 e OP4 leggono sempre tutta la serie.

**Operazioni che motivano la scelta:** OP1, OP4.

**Rischio al crescere dei dati:** array limitati da `maxItems` (validatore, anche per `anni` di `pixel`). Un anno nuovo si aggiunge con `$push`, di rado.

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

**Cardinalità:** N:1 per osservazioni, pixel e zone senza confine; N:M per le stazioni e per i confini di zone e regioni (coprono più celle).

**Scelta:** la cella non è una collezione: il suo codice è incorporato (`cella_h3`) o, per N:M, in un array `celle` di {h3, h3_r3, peso}, con pesi che nelle stazioni sommano a 1 (`$expr`).

**Alternativa scartata:** una collezione `celle` o un confronto `$geoIntersects` a ogni consultazione: OP1 sarebbe un join spaziale, non un'uguaglianza su un codice indicizzato.

**Operazioni che motivano la scelta:** OP1, OP4, OP7.

**Rischio al crescere dei dati:** array fissi, la griglia non cambia (al massimo 49 celle per stazione). Togliere una cella (OP7) obbliga a rinormalizzare i pesi.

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

Le 8 collezioni caricate hanno un `$jsonSchema` (`strict`, `error`) con `description` per campo (`homework1/schema/`); non `soglie_comuni`, derivata. Regole: tipi e campi obbligatori; `enum` (evita varianti come "EU"); range (anni, percentuali, concentrazioni ≥ 0); pattern su identificativi e celle H3; `maxItems` sulle serie annuali; `$expr` per pesi che sommano a 1 e riepilogo coerente.

Rifiuti (`homework1/schema/test_rifiuti.js`). Prova 1, `classe: "pesticida"` fuori dall'`enum`:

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

Prova 4, `riepilogo.n_rilevate: 2` con una sola sostanza (`$expr`, che non indica la condizione fallita):

```
Document failed validation
{ failingDocumentId: 'WB:PROVA:2020',
  details: { operatorName: '$and', clausesNotSatisfied: [ { index: 1,
    details: { operatorName: '$expr', specifiedAs: { '$expr': { '$and': [ … ] } },
               reason: 'expression did not match', expressionResult: false } } ] } }
```

Non imposti: `posizione` obbligatoria (6.568 stazioni e 4.437 osservazioni senza coordinate restano utili) ed esistenza dei riferimenti (senza chiavi esterne li controllano OP5 e OP6).

## 4. CRUD (max 80 parole)

| Operazione                                                                                                             | File                                          | OP di riferimento (sezione 1) |
| ---------------------------------------------------------------------------------------------------------------------- | --------------------------------------------- | ----------------------------- |
| Create: invio di un rilievo (osservazione in un pixel esistente, con `$inc` su `lucciole`)                             | `homework1/crud/C1_invio_rilievo.js`          | OP6                           |
| Create o aggiornamento: misura annuale di una stazione (se l'anno c'è già viene sostituito: `replaceOne` con `upsert`) | `homework1/crud/C2_misura_annuale_upsert.js`  | OP5                           |
| Create: nuova stazione che copre più celle                                                                             | `homework1/crud/C3_nuova_stazione.js`         | OP5                           |
| Read: lucciole vicino a me                                                                                             | `homework1/queries/Q1_lucciole_vicine.js`     | OP2                           |
| Read: pressioni a confronto in una cella e nei 6 vicini (`$in` sui codici H3)                                          | `homework1/queries/P3_pressioni_confronto.js` | OP4                           |
| Update: aggiunta di una sostanza a una misura annuale esistente (`$push`, `$inc`)                                      | `homework1/crud/U1_aggiungi_sostanza.js`      | OP5                           |
| Delete: ritiro di un rilievo sbagliato (con correzione di `lucciole`)                                                  | `homework1/crud/D1_ritiro_rilievo.js`         | OP6                           |
| Delete: rimozione di una cella da una stazione (con rinormalizzazione dei pesi)                                        | `homework1/crud/D2_rimuovi_cella.js`          | OP7                           |

Dati duplicati da tenere allineati:

- **Dati della stazione** in `misure_annuali`: la Create li legge dalla stazione; se cambia (OP7), un `updateMany` su `stazione_id` li aggiorna.
- **`riepilogo`**: si aggiorna nello stesso update di `sostanze`.
- **`lucciole`** sul pixel: `$inc` a ogni invio o ritiro (OP6); senza transazioni si ricalcola dalle osservazioni.

`sforzo_insetti` è di supporto, non usata dalle operazioni: lo sforzo di osservazione sugli insetti per esagono e anno, per un'analisi statistica fatta una volta.

## 5. Indici (max 100 parole per indice)

| Indice                                                   | OP servite | Stage prima → dopo               | docsExamined prima → dopo | keysExamined prima → dopo | nReturned | ms prima → dopo | File explain                                                                                                |
| -------------------------------------------------------- | ---------- | -------------------------------- | ------------------------- | ------------------------- | --------- | --------------- | ----------------------------------------------------------------------------------------------------------- |
| `stazioni._id` (predefinito)                             | OP5, OP7   | `COLLSCAN` → `EXPRESS_IXSCAN`    | 109.591 → 1               | 0 → 1                     | 1         | ≈70 → 0,2       | `homework1/explain/stazioni_id_prima.json`, `homework1/explain/stazioni_id_dopo.json`                       |
| `misure_annuali {stazione_id, anno}` (unico)             | OP7, OP5   | `COLLSCAN` → `IXSCAN`            | 165.833 → 1               | 0 → 1                     | 1         | 2.734 → 2,2     | `homework1/explain/misure_stazione_prima.json`, `homework1/explain/misure_stazione_dopo.json`               |
| `misure_annuali {celle.h3, anno}`                        | OP1        | `COLLSCAN` → `IXSCAN`            | 165.833 → 3               | 0 → 3                     | 3         | 1.162 → 5,2     | `homework1/explain/misure_cella_prima.json`, `homework1/explain/misure_cella_dopo.json`                     |
| `misure_annuali {sostanze.id, anno}` (sostanza rara, 7%) | OP3        | `COLLSCAN` → `IXSCAN`            | 165.833 → 12.104          | 0 → 12.104                | 12.104    | ≈1.690 → 25     | `homework1/explain/misure_sostanza_rara_prima.json`, `homework1/explain/misure_sostanza_rara_dopo.json`     |
| `zone_turistiche.celle.h3_1`                             | OP1, OP4   | `COLLSCAN` → `IXSCAN`            | 367 → 1                   | 0 → 1                     | 1         | 1,3 → 0,35      | `homework1/explain/zone_h3_prima.json`, `homework1/explain/zone_h3_dopo.json`                               |
| `regioni_turismo.celle.h3_1`                             | OP1        | `COLLSCAN` → `IXSCAN`            | 343 → 2                   | 0 → 2                     | 2         | 19,4 → 1,7      | `homework1/explain/regioni_h3_prima.json`, `homework1/explain/regioni_h3_dopo.json`                         |
| `osservazioni.posizione_2dsphere`                        | OP2        | `COLLSCAN` → `GEO_NEAR_2DSPHERE` | 193.610 → 39              | 0 → 161                   | 41 → 10   | 1.559 → 18      | `homework1/explain/osservazioni_posizione_prima.json`, `homework1/explain/osservazioni_posizione_dopo.json` |
| `osservazioni {cella_h3, anno}`                          | OP1        | `COLLSCAN` → `IXSCAN`            | 193.610 → 1               | 0 → 1                     | 1         | ≈81 → 0,26      | `homework1/explain/osservazioni_cella_prima.json`, `homework1/explain/osservazioni_cella_dopo.json`         |
| `pixel.cella_h3`                                         | OP1, OP4   | `COLLSCAN` → `IXSCAN`            | 575.654 → 265             | 0 → 265                   | 265       | ≈343 → 0,7      | `homework1/explain/pixel_cella_prima.json`, `homework1/explain/pixel_cella_dopo.json`                       |

**Indici composti – ordine dei campi (se ESR)**

Vale per `{stazione_id, anno}`, `{celle.h3, anno}`, `{sostanze.id, anno}` e `{cella_h3, anno}`.

- **Filtro:** uguaglianza su entrambi i campi, senza Sort né Range. Di ESR resta solo la E.
- **Ordine:** prima il campo che scarta di più (stazione, cella o sostanza), poi l'anno, che rifinisce.
- **Vantaggio del prefisso:** lo stesso indice serve anche le ricerche sul solo primo campo (OP7 cerca per stazione, senza anno).
- **Array:** `celle.h3` e `sostanze.id` sono array, quindi questi indici sono multikey.

**Indici scartati (e perché)**

1. `osservazioni.cella_h3` da solo
   - **Test:** stessa ricerca (cella + anno) con l'indice singolo e con il composto `{cella_h3, anno}`.
     - Solo `cella_h3`: legge 3.289 documenti per restituirne 353 (8,0 ms), perché poi deve filtrare per anno. File: `homework1/explain/osservazioni_cella_solo_h3.json`.
     - Composto `{cella_h3, anno}`: ne legge 353 su 353 (0,9 ms). File: `homework1/explain/osservazioni_cella_composto.json`.
   - **Ridondante:** il composto serve già anche le ricerche per sola cella.
2. `osservazioni.pixel`
   - **Nessuno cerca le osservazioni per pixel:** il flusso va sempre dall'osservazione al pixel, mai al contrario.
   - **Inserimento (OP6):** l'osservazione porta il codice del suo pixel; si incrementa `lucciole` sul pixel con una ricerca per `_id` (indice predefinito di `pixel`).
   - **Schede annuali (OP1):** per sapere quanti pixel di una cella hanno osservazioni si legge `pixel` (campo `lucciole`, condizione `lucciole > 0`), senza contare le osservazioni una per una.
   - **Ricalcolo del contatore:** manutenzione rara che legge comunque tutta la collezione.
3. `pixel {cella_h3, tipo}` (si tiene solo `cella_h3`)
   - **Test:** stessa ricerca (cella + tipo `osservazione`) sulla cella più grande provata, 265 pixel.
     - Solo `cella_h3`: legge 265 pixel e ne restituisce 247 (circa 0,8 ms). File: `homework1/explain/pixel_cella_tipo_solo_h3.json`.
     - Composto `{cella_h3, tipo}`: ne legge 247 su 247 (circa 0,7-0,9 ms). File: `homework1/explain/pixel_cella_tipo_composto.json`.
   - **Scarta poco:** 247 pixel su 265 sono di tipo `osservazione`, e filtrare i pochi pixel di una cella a mano costa quasi niente.
   - **Differenza da `osservazioni`:** lì una cella contiene migliaia di documenti e il secondo campo serve; qui no.
4. `pixel {area, tipo, lucciole}`
   - **Chi lo userebbe:** nessuna operazione: i pixel si leggono sempre per cella (indice `cella_h3`), mai per area, tipo e numero di lucciole insieme.
   - **Poco selettivo:** `controllo` è il 90% dei 575.654 pixel (516.888) e `area` divide la collezione quasi a metà (Europa e USA).
   - **`lucciole` non aggiunge nulla:** su 58.766 pixel di osservazione, 58.417 hanno `lucciole > 0` (il 99%), quindi la condizione coincide quasi con `tipo = osservazione`.
   - **Costo:** 2,9 MB di spazio e un aggiornamento in più a ogni incremento del contatore `lucciole` (OP6).
5. `sostanze.nome` e `sostanze.nomi_usa`
   - **Collezione piccola:** 302 documenti.
   - **Test (senza indice):** la ricerca per nome fa un `COLLSCAN` su 302 documenti e restituisce 1 documento in circa 381 µs.
   - **Perché non servono:** a questa dimensione la scansione completa costa meno di quanto costerebbe mantenere due indici da aggiornare ad ogni scrittura.

**Perché ne teniamo pochi:** ogni inserimento in `osservazioni` (OP6, frequenza A in estate) aggiorna tutti gli indici. Per lo stesso motivo su `stazioni` non c'è nessun indice oltre a `_id`: nessuna OP li usa.

## 6. Query e aggregation

| Query                                                                                                                                         | OP  | File                                               | Operatori                                                                                                                                |
| --------------------------------------------------------------------------------------------------------------------------------------------- | --- | -------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Q1: le 10 osservazioni più vicine a un punto, entro 10 km (se non ce ne sono, il raggio si allarga fino a 250 km)                             | OP2 | `homework1/queries/Q1_lucciole_vicine.js`          | `$near` (`$geometry`, `$maxDistance`), confronto (`$ne`), proiezione, limit                                                              |
| Q2: stazioni-anno con una sostanza sopra la soglia di media annua                                                                             | OP3 | `homework1/queries/Q2_sostanza_sopra_soglia.js`    | array (`$elemMatch` con due condizioni sullo stesso elemento), confronto (`$gte`, `$lte`), proiezione posizionale (`sostanze.$`), `sort` |
| Q3: punti di controllo bui e verdi (senza lucciole) in una cella e nei vicini, in uno degli anni con la luce dei controlli (2012, 2017, 2023) | OP4 | `homework1/queries/Q3_punti_bui_senza_lucciole.js` | `$in`, logico (`$or`), array (`$elemMatch`), confronto, proiezione `$elemMatch`, `sort`                                                  |

**P1 — profilo di una sostanza (OP3)**, `homework1/queries/P1_profilo_sostanza.js`

| Stage     | Ruolo (1 riga)                                                                                          |
| --------- | ------------------------------------------------------------------------------------------------------- |
| `$match`  | stazioni-anno 2012–2023 nel perimetro che contengono la sostanza                                        |
| `$set`    | tiene nell'array solo l'elemento della sostanza cercata (`$filter`)                                     |
| `$unwind` | un documento per ogni stazione-anno, con il solo elemento della sostanza                                |
| `$group`  | comprime per area, limite di quantificazione ed esito: da decine di migliaia di elementi a pochi gruppi |
| `$lookup` | prende soglia e nome da `sostanze`                                                                      |
| `$set`    | porta soglia e nome al primo livello e segna i gruppi giudicabili (limite ≤ soglia)                     |
| `$group`  | per area: stazioni-anno, giudicabili, superamenti, campioni e rilevamenti sopra la soglia comune        |
| `$set`    | frequenza sopra la soglia comune e quota di superamenti tra i giudicabili                               |
| `$sort`   | ordina per area                                                                                         |

L'ordine influisce? Sì: il primo `$match` usa l'indice; il `$group` di compressione prima del `$lookup` fa leggere la soglia per pochi gruppi invece che per ogni elemento.

**P2 — scheda di un'area (OP1)**, `homework1/queries/P2_scheda_area.js`

| Stage                         | Ruolo (1 riga)                                                                                            |
| ----------------------------- | --------------------------------------------------------------------------------------------------------- |
| `$documents`                  | crea il documento di partenza con cella e anno richiesti                                                  |
| `$lookup` (`osservazioni`)    | osservazioni della cella nell'anno, per fonte, con e senza lucciole                                       |
| `$lookup` (`pixel`)           | luce (ultimo anno disponibile), perdita di alberi e uso del suolo medi, con e senza lucciole              |
| `$lookup` (`misure_annuali`)  | stazioni misurate nella cella e sostanze sopra soglia, con nome e soglia (da `sostanze`) e se giudicabili |
| `$lookup` (`zone_turistiche`) | visite delle zone NPS, ripartite sulla cella con il peso                                                  |
| `$lookup` (`regioni_turismo`) | notti delle regioni NUTS 2, ripartite sulla cella con il peso                                             |
| `$project`                    | compone la scheda                                                                                         |

L'ordine influisce? Dentro ogni `$lookup` sì: il filtro per cella (sul campo indicizzato) viene prima dei raggruppamenti; l'ordine dei `$lookup` tra loro no, sono indipendenti.

**P3 — pressioni a confronto, cella e vicini (OP4)**, `homework1/queries/P3_pressioni_confronto.js`

| Stage                         | Ruolo (1 riga)                                                                                             |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `$match`                      | pixel della cella e dei suoi 6 vicini (`$in`)                                                              |
| `$set`                        | estrae dalla serie annuale l'anno richiesto (2012, 2017 o 2023: gli anni con la luce dei controlli)        |
| `$group`                      | per cella e presenza di lucciole: pixel, luce, perdita di alberi, bosco medi                               |
| `$lookup` (`zone_turistiche`) | visite delle zone NPS (USA) che coprono la cella, ripartite con il peso                                    |
| `$lookup` (`regioni_turismo`) | notti delle regioni NUTS 2 (Europa) che coprono la cella, ripartite con il peso                            |
| `$set`                        | visite e notti della cella in due campi separati (`null` se nessuna zona o regione la copre: non misurato) |
| `$sort`                       | dalla cella con più luce media                                                                             |

I due `$lookup` girano dopo il `$group`, quindi una volta per cella e tipo (al più 14) e non per ogni pixel.

## 7. Riflessione critica e uso dell'AI (max 250 parole)

**Parti in cui è stata usata l'AI**

- Script di importazione e di calcolo (celle H3 delle stazioni, pixel, luce e suolo) e primo generatore del sample, rifiniti in conversazione. Riformattazione della relazione.
- Decisioni progettuali: la ripartizione delle stazioni su più celle con dei pesi e i pixel di controllo sono idee nostre, messe in pratica dall'AI. Il problema dello sforzo di osservazione l'ha segnalato l'AI: le osservazioni crescono negli ultimi anni perché sono aumentati i mezzi per osservare (smartphone, iNaturalist), non le lucciole, e vanno rapportate a quanto si osserva in generale.
- Query: provate da noi nella shell di MongoDB, con l'AI che segnalava gli errori, poi scritte dall'AI come script. È stata utile per comporre query con operatori non visti a lezione ($near, $elemMatch, $set, $filter, $map, $let, $lookup con pipeline, $documents), fondamentali per il nostro ambito: dati geospaziali, serie annuali dentro array e confronti tra collezioni. Ogni query l'abbiamo verificata sui dati.

**La decisione di cui siamo meno convinti**

Il turismo. I dati sono totali annuali per zona (visite per i parchi USA, notti per le regioni europee) e nei parchi cambiano poco da un anno all'altro, quindi spiegano poco il calo nel tempo. Li ripartiamo sulle celle in proporzione all'area coperta, con rischio di doppio conteggio (parco e sentiero sulla stessa cella) e `null` dove nessuna zona copre la cella. Visite e notti sono misure diverse e non si confrontano.
