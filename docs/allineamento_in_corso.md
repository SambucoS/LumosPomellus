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
- [ ] **Gioia:** avere `processed/lucciole/osservazioni.parquet` identico a quello di Salvatore (responsabile della
  fonte: va copiato, non rigenerato; vedi la nota sotto).
- [ ] **Gioia:** rinominare il proprio `processed/celle_usa_europa.csv` in `celle_usa_europa_vecchio.csv`, poi
  `python scripts/21_celle_perimetro.py --confronta processed/celle_usa_europa_vecchio.csv`. Atteso: 53.063 celle,
  0 differenze. Se compaiono celle da misurare, sono in `processed/celle_da_misurare.csv`: eseguire su quel file gli
  script 20 e 22.
- [ ] **Gioia:** non rilanciare lo script 24.
- [ ] **Gioia, dopo lo script 21:** ricaricare `pixel` con `python scripts/34_mongo_pixel.py --collega-osservazioni`
  (prima lo script 33 sullo stesso PC). Atteso: stessi documenti di prima; cambiano di poco i conteggi
  `n_osservazioni` e il numero di osservazioni collegate.
- [ ] **Salvatore, per avere la stessa collezione `pixel`:** ricevere da Gioia (responsabile di luce e suolo) i file
  `processed/luce_celle.csv`, `processed/copertura_suolo.csv`, `processed/perdita_alberi.csv` e
  `processed/controllo/{celle_controllo,luce_celle,copertura_suolo,perdita_alberi}.csv` (non rieseguire gli script
  20, 22 e 24); poi, in ordine: script 33, script 21 (produce `celle_usa_europa.csv` e `osservazioni_pixel.csv`),
  `python scripts/34_mongo_pixel.py --collega-osservazioni`. Atteso: stessi conteggi che ottiene Gioia.
- [ ] **Da decidere:** se e come aggiungere i rilievi Firefly Watch ai pixel con osservazioni (circa 24.000 pixel USA
  nuovi, luce nell'anno del rilievo, circa 10 GB di download).

Nota: `osservazioni.parquet` non è su GitHub (`processed/` è escluso). Chi non è responsabile della fonte lo riceve da
chi lo è; in alternativa, rieseguire lo script 11 dà lo stesso file solo con gli stessi file grezzi (verificabili con i
manifest di GBIF e Firefly Watch) e con lo stesso sale degli pseudonimi in `lumos.env`.

## Disallineamento 3 — soglia di incertezza per M2

(da affrontare)

## Disallineamento 4 — esagoni con solo sforzo, senza pixel di controllo

(da affrontare)

## Disallineamento 5 — perimetro con rettangoli negli script 21 e 24

(da affrontare: lo script 21 ora usa `nel_perimetro` della pulizia; resta lo script 24 per le stazioni)
