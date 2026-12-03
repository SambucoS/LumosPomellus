# MongoDB — database `lucciole`

Schemi di validazione e query del database a documenti. Modello, verifiche e anomalie trovate sono
raccontati in ordine cronologico in `docs/diario_mongodb.md`.

## Come si ricrea il database

Server locale (`mongodb://localhost:27017`, configurazione standalone), dalla cartella del progetto:

```
python scripts/30_mongo_sostanze.py
python scripts/31_mongo_stazioni.py
python scripts/32_mongo_misure_annuali.py
python scripts/33_mongo_osservazioni.py      # dopo la pulizia delle lucciole (scripts/11)
python scripts/34_mongo_pixel.py --collega-osservazioni   # luce e suolo (Parquet di processed/luce_suolo/), dopo il 33
python scripts/35_mongo_turismo.py           # turismo (Parquet di processed/turismo/)
python scripts/36_mongo_sforzo.py            # sforzo sugli insetti per esagono (denominatore di M2)
python scripts/37_mongo_schemi.py --applica --dizionario   # schemi: controllo, collMod, export, dizionario dei dati
```

Ogni schema ha un `title` e una `description` per ogni campo (annotazioni di JSON Schema: non vincolano i dati, ma si
vedono in Compass e nei messaggi di errore della validazione). Lo script 37 controlla quanti documenti non rispettano
lo schema, lo aggiorna nelle collezioni con `collMod` senza ricaricare i dati, lo esporta in `mongodb/schemi/` e
genera il dizionario dei dati in `docs/dizionario_dati.md`.

Differenze rispetto a JSON Schema "puro" (draft 2020-12, quello delle slide): `$jsonSchema` di MongoDB segue la
draft 4 con in più `bsonType`. Non sono supportati `$schema`, `$id`, `$ref`, `definitions`, `format`, `default`;
non esiste il tipo `integer` (si usa `bsonType` `int` o `long`); `exclusiveMinimum` e' un booleano accanto a
`minimum`. Il ruolo di `$ref` lo svolgono i pezzi di schema riusati negli script (es. `PUNTO`, `SCHEMA_SOSTANZA`).
I rapporti tra campi diversi (riepilogo di `misure_annuali`, pesi delle celle in `stazioni`) si controllano con
`$expr` accanto a `$jsonSchema`.

Le collezioni con dati nello spazio hanno lo stesso codice dell'esagono H3: `cella_h3` (risoluzione 5) e
`cella_h3_r3` (risoluzione 3) in `osservazioni` e `stazioni`, `cella_h3` in `pixel`, l'`_id` in `sforzo_insetti`
(D24): servono a costruire le celle con `$group` e `$lookup`.

Ogni script cancella e ricrea la propria collezione, con lo schema di validazione e gli indici.
Con `--prova` mostra cosa caricherebbe senza scrivere nulla.

## Come si eseguono le query

| File | Collezione | Query |
|---|---|---|
| `query/01_sostanze.mongodb.js` | `sostanze` | S1–S6 |
| `query/02_stazioni.mongodb.js` | `stazioni` | T1–T6 |
| `query/03_misure_annuali.mongodb.js` | `misure_annuali` (con `$lookup` su `sostanze`) | M1–M6 |
| `query/04_confronti_acque.mongodb.js` | `misure_annuali` + `sostanze` + `soglie_comuni` → scrive `sostanze_confrontabili` | M0: selezione delle sostanze confrontabili; M7–M9: confronti USA–Europa per categoria d'acqua, superamenti giudicabili, tendenze sulle stesse stazioni; M7b: M7 sopra una soglia comune di rilevamento |
| `query/05_osservazioni.mongodb.js` | `osservazioni` (O5 legge anche `stazioni`) | O1–O6: controlli dopo il caricamento, doppioni per paese, specie, rilievi Firefly Watch e luce, ricerca geografica con `$geoNear` |

Tre modi:
- **VS Code**, con l'estensione *MongoDB for VS Code*: i file `.mongodb.js` sono "playground" dell'estensione.
  Ci si collega a `mongodb://localhost:27017`, si apre il file e si preme ▶ (*Run All*); per una sola query
  la si seleziona e si usa *Run Selected Lines From Playground*.
- **Terminale**, con la MongoDB Shell installata a parte (`mongosh`):
  `mongosh mongodb/query/03_misure_annuali.mongodb.js`
- **Compass:** si copia un blocco nella shell (*Open MongoDB shell*), dopo `use lucciole`.

Ogni file comincia con `db = db.getSiblingDB("lucciole")`, quindi lavora sul database del progetto in tutti e
tre i casi. Ogni query è preceduta da un commento con la domanda, i concetti del corso che mostra e il
risultato ottenuto.

## Schemi di validazione

In `schemi/` c'è un file JSON per collezione, esportato dagli script: è lo stesso `$jsonSchema` che MongoDB
applica a ogni inserimento (`validationLevel: strict`, `validationAction: error`). In Compass si vede nella
scheda **Validation** della collezione, dalla shell con
`db.getCollectionInfos({ name: "stazioni" })[0].options.validator`.

Regola comune: **un valore sconosciuto non si scrive** (né `null` né zero). Il campo manca, e si
interroga con `$exists`.

### `sostanze` — un documento per pesticida (302)

| Campo | Tipo | Obbligatorio | Significato |
|---|---|---|---|
| `_id` | string | sì | Codice EEA della sostanza (`CAS_…` o `EEA_…`), chiave naturale |
| `cas` | string | | Numero CAS, se esiste |
| `nome` | string | sì | Nome nell'elenco EEA |
| `usi` | array di string | sì | Usi dichiarati (Insecticide, Herbicide, …), almeno uno |
| `classe` | enum | sì | Classe principale: insetticida, erbicida, fungicida, acaricida, nematicida, metabolita, altro |
| `insetticida` | bool | sì | Vero se tra gli usi c'è un'azione insetticida |
| `ue.approvata` | bool | | Approvata nell'Unione Europea |
| `ue.fino_a` | date | | Fine dell'approvazione UE |
| `eqs.media_annua_ug_l` | double ≥ 0 | | Soglia di qualità ambientale, media annua (AA-EQS), µg/L |
| `eqs.massima_ug_l` | double ≥ 0 | | Concentrazione massima ammissibile (MAC-EQS), µg/L |
| `nomi_usa` | array di string | | Nomi della sostanza nel Water Quality Portal |

Indici: `nome`; `nomi_usa` (multikey).

### `stazioni` — un documento per stazione di misura con pesticidi (110.345)

| Campo | Tipo | Obbligatorio | Significato |
|---|---|---|---|
| `_id` | string | sì | `WB:<codice>` (Waterbase) o `WQP:<codice>` (Water Quality Portal) |
| `fonte` | enum | sì | Waterbase, WQP |
| `area` | enum | sì | Europa, USA |
| `paese` | string (2) | sì | Codice del paese |
| `codice` | string | sì | Codice della stazione nella fonte |
| `nome` | string | | Nome della stazione |
| `schemi_codice` | array (eu, eionet) | | Solo Waterbase: schemi di codici in cui compare la stazione |
| `categoria_acqua` | enum | sì | RW fiume, LW lago, GW falda, TW transizione, CW costa, TeW territoriali, WE zona umida, altro |
| `posizione` | GeoJSON Point | | `{type: "Point", coordinates: [lon, lat]}`; assente se le coordinate mancano o non sono valide |
| `nel_perimetro` | bool | sì | Falso per territori d'oltremare, Alaska, Hawaii, coordinate non valide |
| `riservata` | bool | | Coordinate non pubbliche per scelta del paese (Waterbase) |
| `problemi` | array di string | | senza_coordinate, fuori_europa, coordinate_non_valide, datum_sconosciuto, alaska, hawaii, … |
| `corpo_idrico` | documento | | Solo Waterbase: codice, nome, tipo, distretto |
| `amministrativo` | documento | | Solo WQP: stato_fips, contea_fips, bacino_huc8 |
| `coordinate` | documento | | Solo WQP: datum, accuratezza, unita_accuratezza |
| `tipo_stazione`, `organizzazione` | string | | Solo WQP |
| `misure` | documento | sì | Riepilogo: n, primo_anno, ultimo_anno, n_sostanze |

Indici: 2dsphere su `posizione`; `{area, paese, categoria_acqua}`; `corpo_idrico.codice`.

### `misure_annuali` — un documento per stazione e anno (2012–2023, 165.860)

| Campo | Tipo | Obbligatorio | Significato |
|---|---|---|---|
| `_id` | string | sì | `<stazione_id>:<anno>` |
| `stazione_id` | string | sì | Riferimento a `stazioni._id` |
| `anno` | int | sì | Anno |
| `fonte`, `area`, `paese`, `categoria_acqua`, `nel_perimetro`, `posizione` | | sì (tranne `posizione`) | Copiati dalla stazione (extended reference) |
| `riepilogo` | documento | sì | n_rilevate, superamenti_mac, sopra_eqs_media |
| `sostanze` | array di documenti | sì | Una voce per sostanza misurata (vedi sotto) |

Ogni elemento di `sostanze`:

| Campo | Tipo | Obbligatorio | Significato |
|---|---|---|---|
| `id` | string | | Riferimento a `sostanze._id`, se la sostanza è nell'elenco EEA |
| `nome` | string | | Nome WQP, solo per le sostanze fuori dall'elenco EEA |
| `n` | int ≥ 1 | sì | Campioni |
| `rilevate` | int ≥ 0 | sì | Campioni con sostanza quantificata sopra il limite del laboratorio (un valore uguale al limite non conta: D6) |
| `freq` | double 0–1 | sì | rilevate / n |
| `media_ug_l` | double ≥ 0 | | Media annua (valori sotto il limite = limite/2) |
| `max_ug_l` | double ≥ 0 | | Massimo quantificato |
| `loq_mediano_ug_l` | double ≥ 0 | | Limite di quantificazione mediano |
| `superamenti_mac` | int ≥ 0 | | Campioni sopra la MAC-EQS (se la soglia esiste) |
| `supera_eqs_media` | bool | | Media sopra la AA-EQS (solo se rilevata almeno una volta) |
| `tracce` | int ≥ 1 | | Solo WQP: segnalate presenti ma non quantificate |
| `n_sc` | int ≥ 1 | | Campioni confrontabili alla soglia comune: limite ≤ soglia, o senza limite ma quantificati (D8) |
| `rilevate_sc` | int ≥ 0 | | Campioni quantificati sopra la soglia comune (D8) |

I limiti di quantificazione ≤ 0 si trattano come non dichiarati (D7). `n_sc` e `rilevate_sc` ci sono solo per le
sostanze con una voce in `soglie_comuni` e almeno un campione confrontabile.

Indici: univoco `{stazione_id, anno}`; `{area, anno}`; `{"sostanze.id", anno}` (multikey); 2dsphere su `posizione`.

### `osservazioni` — un documento per record di lucciola (193.610)

Presenze GBIF (Europa e USA) e rilievi Firefly Watch (USA) nella stessa collezione: campi comuni più un
sotto-documento proprio della fonte. Nessun record del perimetro è scartato: i casi dubbi stanno in `problemi`
e le regole di conteggio in `uso` (decisioni D13–D16 in `docs/decisioni_aperte.md`).

| Campo | Tipo | Obbligatorio | Significato |
|---|---|---|---|
| `_id` | string | sì | `GBIF:<gbifID>`, `FFW1:<sito>:<data>:<n>`, `FFW2:<observationID>` |
| `fonte`, `tipo` | string | sì | `GBIF` / `presenza`, `Firefly Watch` / `rilievo` |
| `area`, `paese`, `stato`, `contea` | | `area` sì | Dove; `contea` = nome e codice GADM (solo GBIF) |
| `posizione` | GeoJSON Point | | `[lon, lat]`, indice 2dsphere; assente senza coordinate |
| `incertezza_m` | double | | Incertezza dichiarata della posizione |
| `data`, `anno`, `mese` | date, int, int | | `data` solo se nota al giorno |
| `presente` | bool | | Lucciole trovate; per i rilievi anche `false` (assenze vere) |
| `nel_perimetro` | bool | sì | Dentro il perimetro (D3, D4, D13) |
| `uso` | documento | sì | `risoluzione_5` (incertezza ≤ 10 km, D15), `evento` (rappresentante dei doppioni), `m2` (filtri del cubo, D14) |
| `doppione` | documento | | `gruppo`, `rappresentante`: solo per i record in un gruppo di doppioni |
| `coordinate_generalizzate` | bool | | Posizione oscurata o generalizzata dall'editore |
| `problemi` | array di string | | Motivi di cautela, solo se ce ne sono |
| `gbif` | documento | | Solo GBIF: specie, genere, rango, taxon, tipo di record, dataset, editore, licenza, osservatore pseudonimo |
| `rilievo` | documento | | Solo Firefly Watch: protocollo, sito, conteggio (codice o classe), temperatura, habitat, sfalcio, fertilizzanti, diserbanti, pesticidi, luce artificiale |

Indici: 2dsphere su `posizione`; `{area, anno}`; `{fonte, anno}`; `gbif.specie`; `{rilievo.sito, data}`;
`doppione.gruppo` (sparse).

### `soglie_comuni` — collezione di riferimento (scritta dallo script 32)

Un documento per sostanza dell'elenco EEA misurata sia in Europa sia negli USA (179 per il 2012–2023). Serve per
l'analisi di sensibilità M7b (decisione D8 in `docs/decisioni_aperte.md`); M7b la legge con `$lookup`.

| Campo | Significato |
|---|---|
| `_id` | Riferimento a `sostanze._id` |
| `loq_mediano_europa_ug_l`, `loq_mediano_usa_ug_l` | Limite di quantificazione mediano per area nel periodo caricato (limiti ≤ 0 esclusi) |
| `soglia_ug_l` | Il più alto dei due: soglia comune di rilevamento |
| `periodo`, `criterio` | Anni usati e testo del criterio |

### `sostanze_confrontabili` — collezione derivata (scritta dalla query M0)

Non è caricata da uno script: la ricrea `query/04_confronti_acque.mongodb.js` con `$out` (vista materializzata)
a ogni esecuzione. Un documento per sostanza dell'elenco EEA con almeno 1.000 campioni sia in Europa sia negli USA
(2012–2023, stazioni nel perimetro). Il criterio non guarda le frequenze di rilevamento, per non selezionare
proprio le sostanze che danno differenze grandi.

| Campo | Significato |
|---|---|
| `_id` | Riferimento a `sostanze._id` |
| `nome`, `classe`, `insetticida`, `aa_eqs_ug_l` | Copiati da `sostanze` |
| `campioni_europa`, `campioni_usa` | Campioni 2012–2023 per area |
| `stazioni_anno_europa`, `stazioni_anno_usa` | Stazioni-anno con la sostanza per area |
| `criterio` | Testo del criterio di selezione |
| `data_selezione` | Data dell'esecuzione (`$$NOW`) |
