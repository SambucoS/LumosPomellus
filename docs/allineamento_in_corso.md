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
- [ ] **Fatto negli script (script 26, sezione D23 sotto):** gli esagoni con stazioni che mancavano nell'elenco dello
  script 24 ricevono pixel di controllo con un seme per esagono. **Non rilanciare lo script 24** (cambierebbero tutti
  i pixel già misurati).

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
  Dal 04/11 il file è su GitHub (eccezione in `.gitignore`): arriva con il pull.
- [ ] **Gioia:** rinominare il proprio `processed/celle_usa_europa.csv` in `celle_usa_europa_vecchio.csv`, poi
  `python scripts/21_celle_perimetro.py --confronta processed/celle_usa_europa_vecchio.csv`. Atteso dopo D23:
  58.766 celle, 53.063 in comune con la lista vecchia, 5.703 nuove (i pixel dei rilievi Firefly Watch, da misurare
  con lo script 26: vedi la sezione D23 sotto); con `--senza-rilievi` 53.063 celle e 0 differenze.
- [ ] **Gioia:** non rilanciare lo script 24.
- [ ] **Gioia, dopo lo script 21:** ricaricare `pixel` con `python scripts/34_mongo_pixel.py --collega-osservazioni`
  (prima lo script 33 sullo stesso PC). Atteso: gli stessi numeri di Salvatore (sotto).
- [x] **Gioia:** condividere luce e suolo come Parquet (script 25, cartella `processed/luce_suolo/` su GitHub, 36 MB).
  I file del 04/11 alle 17:02 venivano ancora dalla vecchia pulizia: 53.066 pixel e 100.915 legami, cioè tutti quelli
  della pulizia unica (53.063 e 100.905, con luce, suolo e perdita di alberi per ognuno) più 3 pixel e 10
  osservazioni che la pulizia unica esclude. Le misure quindi vanno bene; cambiano solo i due file delle osservazioni.
- [x] **Gioia:** eseguire lo script 21 (nuovo) e poi `python scripts/25_luce_suolo_parquet.py`, che ora prende pixel e
  legami dallo script 21; ricaricare la cartella su GitHub. Atteso dopo D23: `celle_osservazioni` 58.766 righe,
  `legami_osservazioni` 130.627 (100.905 GBIF, 29.722 rilievi).
- [x] **Salvatore (ed eventualmente chiunque riceva la cartella):** script 33, script 21,
  `python scripts/25_luce_suolo_parquet.py --solo-osservazioni` (riscrive solo i due file delle osservazioni, fatto il
  04/11), poi `python scripts/34_mongo_pixel.py --collega-osservazioni`. Gli script 20, 22 e 24 non si rieseguono.
  Fatto il 04/11 da Salvatore: 617.083 documenti (53.063 con osservazioni, 564.020 di controllo, 548.400 nel
  perimetro, 512.507 usati nei confronti, cioè il 93,5% di D21); 100.905 osservazioni collegate su 100.905.
  Gioia, dopo il suo script 25, deve ottenere gli stessi numeri.
- [x] **Deciso (D23):** i rilievi Firefly Watch entrano nei pixel; vedi la sezione D23 sotto.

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
- [x] **Chi esegue lo script 23 (GBIF è di Salvatore; finora l'ha eseguito Gioia):** rieseguirlo con la nuova soglia
  (`python scripts/23_sforzo_insetti.py`) e condividere `processed/sforzo/sforzo_insetti_h3.parquet`; l'altro non
  lo riesegue. Il report deve indicare `soglia_incertezza_m` = 10000.
  Fatto il 04/11 da Salvatore e pubblicato su GitHub (eccezione in `.gitignore`): 460.561 righe esagono-anno,
  70.969 esagoni, 120.835.734 osservazioni di insetti; sha256 `9abe7cbd…fea197524eb`. Gioia lo riceve con il pull.

## Firefly Watch nei pixel (D23) e disallineamenti 4–5 (risolti negli script, misure da fare)

Fatto: lo script 21 include i rilievi Firefly Watch (58.766 pixel, di cui 5.703 nuovi, tutti USA; 130.627 legami).
Lo script 26 prepara solo le aggiunte, senza toccare quanto già misurato: i pixel con osservazioni senza misure e
i pixel di controllo per gli esagoni che non li hanno, con un seme per esagono; le stazioni vengono dalla collezione
`stazioni` (disallineamento 5: niente più rettangoli). Lo script 25 unisce misure vecchie e aggiunte; lo script 34
scrive `n_rilievi` e `n_rilievi_lucciole` e carica solo come osservazioni i 69 controlli che ora contengono rilievi.
Provato sul PC di Salvatore senza MongoDB (`--senza-stazioni`): 5.703 pixel da misurare, 243 esagoni senza
controlli (tutti con soli rilievi), 4.860 nuovi controlli; due esecuzioni danno lo stesso file.

Da fare, in ordine:
- [x] **Salvatore (GBIF, Firefly Watch e stazioni sono sue fonti):** con MongoDB attivo e `stazioni` caricata,
  `python scripts/21_celle_perimetro.py` e poi `python scripts/26_pixel_aggiunti.py`. Così si aggiungono anche gli
  esagoni con stazioni che mancavano (disallineamenti 1 e 5). Gli elenchi in
  `processed/aggiunte/` (CSV piccoli e `report_aggiunte.json`) vanno su GitHub: c'è un'eccezione in `.gitignore`.
  Fatto il 04/11 con MongoDB: 5.703 pixel con osservazioni da misurare; 259 esagoni senza controlli (243 con soli
  rilievi, 16 con stazioni: il residuo del disallineamento 1), 5.180 nuovi pixel di controllo, tutti USA.
- [x] **Gioia:** ricevere `processed/lucciole/osservazioni.parquet` da Salvatore ed eseguire lo script 21 (atteso:
  58.766 celle, 130.627 legami): lo script 25 legge i suoi due file.
- [x] **Gioia (luce e suolo):** misurare le aggiunte con i comandi scritti in testa allo script 26 (script 20 e 22:
  pixel con osservazioni in tutti gli anni 2012–2023, controlli in 2012, 2017, 2023), poi
  `python scripts/25_luce_suolo_parquet.py` e caricare `processed/luce_suolo/` su GitHub.
- [x] **Gioia, fatto il 05–06/11:** misure delle aggiunte e script 25 (commit `9e0f69a`, `4d3d49f`). Parquet completi:
  58.766 pixel con osservazioni (luce in 12 anni per tutti), 569.200 di controllo (luce in 3 anni per tutti),
  130.627 legami. Lo script 25 toglie le misure doppie di 18–21 pixel già misurati nei CSV di prima (identiche).
  Correzione di Salvatore (06/11): lo script 25 scriveva i Parquet non ordinati (`preserve_insertion_order = false`
  fa ignorare `ORDER BY` al COPY): file fino a 7 volte più grandi (perdita_controllo 50,3 MB) e diversi a ogni
  esecuzione. Script corretto; i file su GitHub sono stati riscritti in ordine, con contenuto identico (stessa somma
  di hash delle righe): totale da 95,8 a 33,2 MB.
- [x] **Entrambi:** `python scripts/34_mongo_pixel.py --collega-osservazioni` (dopo lo script 33). Atteso: 58.766 pixel
  con osservazioni e 130.627 tra osservazioni e rilievi collegati; 569.131 pixel di controllo
  (564.020 + 5.180 nuovi − 69 diventati osservazioni). Prima delle misure di Gioia, i pixel nuovi senza misure
  vengono saltati (lo script lo dice).
- [ ] **Da decidere più avanti (non è un disallineamento):** pixel di controllo anche per gli esagoni con sforzo sugli
  insetti ma senza lucciole né stazioni. Servirebbero per confrontare la luce dove M2 = 0, ma sono decine di migliaia
  di esagoni (il cubo degli insetti, 2012–2023 e incertezza fino a 10 km, copre 70.971 esagoni compresi Canada e paesi
  fuori dal perimetro) e il cubo non dice il paese: serve prima un perimetro geografico (confini di stati e paesi),
  lo stesso che servirà alla griglia H3 unica.

## Celle H3 (D24) — preparazione, non è un disallineamento

Fatto negli script il 04/11: `cella_h3` e `cella_h3_r3` in `osservazioni` (script 33) e in `stazioni` (script 31);
nuova collezione `sforzo_insetti` (script 36). Provati sul PC di Salvatore senza MongoDB: 181.188 osservazioni con
`cella_h3` (coincide con `uso.risoluzione_5`), 189.173 con `cella_h3_r3`; 21.684 esagoni con stazioni nel perimetro;
70.969 esagoni di sforzo.

Da fare, su entrambi i PC (insieme al ricaricamento di MongoDB dopo le misure di Gioia), in quest'ordine:
- [x] `python scripts/31_mongo_stazioni.py` (un paio di minuti)
- [x] `python scripts/33_mongo_osservazioni.py`
- [x] `python scripts/34_mongo_pixel.py --collega-osservazioni`
- [x] `python scripts/36_mongo_sforzo.py`
  Fatto da Salvatore il 06/11: stazioni 110.345 (21.684 esagoni nel perimetro), osservazioni 193.610, pixel 627.897
  (58.766 con osservazioni, 569.131 di controllo; nel perimetro 27.679 esagoni, come in D24; 0 pixel senza misure),
  130.627 collegamenti su 130.627, sforzo 70.969 esagoni. Query O1 confermata: 45.196 e 19.283 righe per M2; O2–O6 come prima.
  Gioia deve ottenere gli stessi numeri (script 31, 33, 34, 36).
- [ ] **Da decidere:** come procurarsi i confini (vedi D24).
