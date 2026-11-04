# Allineamento in corso: operazioni da completare

File di lavoro: elenca le operazioni rimaste dopo la correzione di ogni disallineamento (vedi il documento "stato del
progetto e allineamento"). Alla fine diventerà la guida per riallinearsi. Ultimo aggiornamento: 04/11/2026.

## Disallineamento 1 — Water Quality Portal: file grezzi diversi (risolto nel repository)

Fatto: report WQP ripristinati (commit `74a81b1`); `processed/wqp/stazioni.parquet` e
`processed/waterbase/stazioni.parquet` su GitHub (commit `783eac6`, `8fe2e1d`); regola del responsabile per fonte
nel README.

Da fare:
- [ ] **Gioia:** spostare i propri `processed/wqp/stazioni.parquet` e `processed/waterbase/stazioni.parquet` fuori dal
  progetto, poi aggiornare il ramo `ordine-nuovo`. Controllo: sha256 `49338d8f…ecb9fd6a96` (WQP) e
  `4d847813…4277b7e79` (Waterbase).
- [ ] **Gioia (facoltativo):** `python scripts/08_wqp_download.py verifica` per vedere quali file grezzi del portale
  differiscono dal manifest. Non rieseguire lo script 09.
- [ ] **Da fare insieme al disallineamento 4:** aggiungere i pixel di controllo per gli esagoni con stazioni WQP che
  mancavano nel suo elenco, con un seme per esagono. **Non rilanciare lo script 24** (cambierebbero tutti i pixel già
  misurati).

## Disallineamento 2 — due pulizie delle lucciole (risolto negli script)

Fatto: lo script 11 segna gli errori gravi di posizione (`errore_grave_posizione`, 36 record); lo script 21 legge
`processed/lucciole/osservazioni.parquet` e produce lo stesso file di prima (stesse colonne, più conteggi); la chiave
del pixel è identica negli script 20, 21 e 24; D18 aggiornata. Lo script 21 scrive anche
`processed/osservazioni_pixel.csv` (osservazione → pixel), che lo script 34 usa al posto del vecchio
`processed/osservazioni.csv` per contare le osservazioni per pixel e per `--collega-osservazioni`.
Gioia ha rieseguito lo script 11 (04/11, 15:46) con il codice di prima: numeri identici, cambiava solo l'ora del report.

Da fare:
- [ ] **Salvatore:** ricaricare la collezione `osservazioni` in MongoDB (`python scripts/33_mongo_osservazioni.py`),
  perché la pulizia ha un problema in più (`errore_grave_posizione`). Le query 05 non cambiano.
- [ ] **Gioia:** avere `processed/lucciole/osservazioni.parquet` identico a quello di Salvatore. Dal 04/11 lo
  script 11 scrive le righe in ordine fisso, quindi il file è verificabile con `sha256sum`: quello di Salvatore è
  `8fe8e940eda732d35ec57c6b8791c1c824d77f77687ff9a51708eaaed6bcfb4e` (pandas/pyarrow possono cambiarlo tra versioni
  diverse; in quel caso confrontare il contenuto: 193.610 righe e la stessa somma di `hash` delle righe con DuckDB).
  Salvatore è il responsabile della fonte: il file va copiato, non rigenerato (vedi la nota sotto).
- [ ] **Gioia:** rinominare il proprio `processed/celle_usa_europa.csv` in `celle_usa_europa_vecchio.csv`, poi
  `python scripts/21_celle_perimetro.py --confronta processed/celle_usa_europa_vecchio.csv`. Atteso: 53.063 celle,
  0 differenze. Se compaiono celle da misurare, sono in `processed/celle_da_misurare.csv`: eseguire su quel file gli
  script 20 e 22.
- [ ] **Gioia:** non rilanciare lo script 24.
- [ ] **Gioia, dopo lo script 21:** ricaricare `pixel` con `python scripts/34_mongo_pixel.py --collega-osservazioni`
  (prima lo script 33 sullo stesso PC). Atteso: stessi documenti di prima; cambiano di poco i conteggi
  `n_osservazioni` e il numero di osservazioni collegate.
- [x] **Gioia:** condividere luce e suolo come Parquet (script 25, cartella `processed/luce_suolo/` su GitHub, 36 MB).
  I file del 04/11 alle 17:02 venivano ancora dalla vecchia pulizia: 53.066 pixel e 100.915 legami, cioè tutti quelli
  della pulizia unica (53.063 e 100.905, con luce, suolo e perdita di alberi per ognuno) più 3 pixel e 10
  osservazioni che la pulizia unica esclude. Le misure quindi vanno bene; cambiano solo i due file delle osservazioni.
- [ ] **Gioia:** eseguire lo script 21 (nuovo) e poi `python scripts/25_luce_suolo_parquet.py`, che ora prende pixel e
  legami dallo script 21; ricaricare la cartella su GitHub. Atteso: `celle_osservazioni` 53.063 righe,
  `legami_osservazioni` 100.905.
- [x] **Salvatore (ed eventualmente chiunque riceva la cartella):** script 33, script 21,
  `python scripts/25_luce_suolo_parquet.py --solo-osservazioni` (riscrive solo i due file delle osservazioni, fatto il
  04/11), poi `python scripts/34_mongo_pixel.py --collega-osservazioni`. Gli script 20, 22 e 24 non si rieseguono.
  Fatto il 04/11 da Salvatore: 617.083 documenti (53.063 con osservazioni, 564.020 di controllo, 548.400 nel
  perimetro, 512.507 usati nei confronti, cioè il 93,5% di D21); 100.905 osservazioni collegate su 100.905.
  Gioia, dopo il suo script 25, deve ottenere gli stessi numeri.
- [ ] **Da decidere:** se e come aggiungere i rilievi Firefly Watch ai pixel con osservazioni (circa 24.000 pixel USA
  nuovi, luce nell'anno del rilievo, circa 10 GB di download).

Nota: `osservazioni.parquet` non è su GitHub (`processed/` è escluso). Chi non è responsabile della fonte lo riceve da
chi lo è; in alternativa, rieseguire lo script 11 dà lo stesso file solo con gli stessi file grezzi (verificabili con i
manifest di GBIF e Firefly Watch) e con lo stesso sale degli pseudonimi in `lumos.env`.

## Disallineamento 3 — soglia di incertezza per M2 (risolto negli script)

Deciso (D15, nota del 04/11): una sola soglia di 10 km per numeratore e denominatore di M2. Lo script 23 tiene i
quadrati del cubo con incertezza minima fino a 10 km (prima 5 km); `uso.m2` (script 33) e il report dello script 11
escludono `incertezza_alta`. Righe per M2 nel 2012–2023: Europa 45.196, USA 19.283.

Da fare:
- [ ] **Salvatore:** ricaricare `osservazioni` (`python scripts/33_mongo_osservazioni.py`); poi la query O1 di
  `05_osservazioni.mongodb.js` deve dare 45.196 e 19.283 righe per M2. Dopo, `python scripts/34_mongo_pixel.py
  --collega-osservazioni` per ricollegare i pixel (lo script 33 ricrea la collezione).
- [ ] **Chi esegue lo script 23 (GBIF è di Salvatore; finora l'ha eseguito Gioia):** rieseguirlo con la nuova soglia
  (`python scripts/23_sforzo_insetti.py`) e condividere `processed/sforzo/sforzo_insetti_h3.parquet`; l'altro non
  lo riesegue. Il report deve indicare `soglia_incertezza_m` = 10000.

## Disallineamento 4 — esagoni con solo sforzo, senza pixel di controllo

(da affrontare)

## Disallineamento 5 — perimetro con rettangoli negli script 21 e 24

(da affrontare: lo script 21 ora usa `nel_perimetro` della pulizia; resta lo script 24 per le stazioni)
