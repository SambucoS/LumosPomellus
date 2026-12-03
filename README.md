# LumosPomellus — Lucciole e pressioni ambientali

Progetto di Data Management Systems: presenza delle lucciole (famiglia Lampyridae)
negli **USA** e in **Europa** e relazione con inquinamento luminoso, pesticidi e uso del suolo,
modellata con MongoDB e Neo4j.

- Periodo di analisi: **2012–2023** (valutazione A, solo dati reali), con un'estensione **2001–2023**
  (valutazione B, integrazione dichiarata). Vedi `docs/Nota_periodo_di_studio.pdf`.
- Perimetro: **48 stati contigui degli USA** (più il Distretto di Columbia) ed **Europa**. Il Canada è stato
  escluso il 22/10/2026 per mancanza di dati (D3, `archivio/canada/`); Alaska e Hawaii il 04/11/2026 (D4).
  Vedi `docs/decisioni_aperte.md`.
- `docs/Proposta_progetto_lucciole.pdf` è la versione del 20/10/2026, precedente alle decisioni D1–D3
  (perimetro USA e Canada, periodo 1990–2025): da aggiornare.

## Struttura

```
## Struttura

LumosPomellus/
├── RELAZIONE.md            relazione di progetto
├── README.md               questo file
├── requirements.txt        librerie Python (pip install -r requirements.txt)
├── Dockerfile              ambiente riproducibile (vedi in fondo)
├── lumos.env.esempio       modello per il token NASA: copiarlo in lumos.env (escluso da Git)
├── import/                 acquisizione, pulizia e caricamento (script numerati nell'ordine di esecuzione)
│   ├── comune.py           funzioni condivise (download, sha256, manifest)
│   ├── sql/                query SQL inviata a GBIF (occurrence cube)
│   ├── 01–10               acquisizione: lucciole, cubo dello sforzo, acque, pesticidi, turismo
│   ├── 11, 13              pulizia di lucciole e turismo
│   ├── 14, 15              celle H3 delle stazioni e del turismo
│   ├── 20–26               luce notturna, copertura del suolo, sforzo, pixel di controllo
│   ├── 30–36               caricamento in MongoDB, una collezione per script
│   ├── 37                  esporta gli schemi in schema/ e il dizionario dei dati
│   ├── 40                  caricamento in Neo4j
│   └── strumenti/, analisi/, verifica_*.py   controlli e correzioni una tantum
├── schema/                 validatori $jsonSchema (un .json per collezione) e test degli inserimenti rifiutati
├── crud/                   operazioni di scrittura (inserimento, modifica, cancellazione)
├── indexes/                crea_indici.js: gli indici del database
├── explain/                explain() prima e dopo ogni indice (JSON)
├── queries/                query di lettura e aggregazioni
├── sample/                 1000 documenti casuali per collezione
├── docs/                   proposta, dizionario dei dati, decisioni, guide, diario MongoDB
├── notebooks/              esplorazione dei dati (non necessari per rigenerare il dataset)
├── raw/                    dati grezzi, mai modificati a mano (su GitHub solo i manifest)
├── processed/              dati puliti, rigenerabili dagli script (su GitHub solo report e tabelle piccole)
└── archivio/canada/        fonti acquisite e poi escluse, con la loro documentazione
```

Regole:

- tutto ciò che sta in `processed/` deve poter essere ricreato eseguendo gli script a partire da `raw/`;
- ogni fonte in `raw/` ha un manifest (URL o DOI, data di acquisizione, sha256);
- i dati non vanno su GitHub (troppo grandi): ci vanno gli script e i manifest, che bastano a ricostruirli
  e a verificare che siano identici (`.gitignore` è già impostato);
- le credenziali (GBIF, token NASA) stanno in variabili d'ambiente o in `lumos.env`, mai nei file del repository.
- **un responsabile per fonte:** solo chi ha fatto il download di una fonte ne riesegue la pulizia e ne carica i
  report. Gli altri usano i suoi file di `processed/`, senza rigenerarli dai propri file grezzi: alcune fonti (per
  esempio il Water Quality Portal) cambiano di continuo, e un nuovo download con la stessa richiesta non dà gli stessi
  dati. Prima di rieseguire una pulizia si verificano i file grezzi con il manifest (per il portale:
  `python import/08_wqp_download.py verifica`);
- eccezione ai dati su GitHub: le tabelle delle stazioni delle acque (`processed/wqp/stazioni.parquet`,
  `processed/waterbase/stazioni.parquet`, pochi MB), condivise perché servono anche alla scelta delle celle e dei
  pixel di controllo (script 24).
- i riferimenti `D1`, `D2`… nei commenti del codice rimandano alle decisioni documentate in `docs/decisioni_aperte.md`.

## Fonti acquisite

| Fonte                                                                                                | Chiave / DOI / manifest                      | Data                      | Record                                                                                                                                     |
| ---------------------------------------------------------------------------------------------------- | -------------------------------------------- | ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| GBIF, occorrenze Lampyridae (mondo)                                                                  | 0036638-260928105237408 / 10.15468/dl.bw64y2 | 2026-10-20                | 254.425 (USA 56.879, Europa 94.755)                                                                                                        |
| GBIF, cube sforzo di osservazione (Insecta, celle MGRS 1 km × anno)                                  | 0036968-260928105237408 / 10.15468/dl.yavv3s | 2026-10-20                | 21.369.165 righe (222,2 milioni di osservazioni)                                                                                           |
| Firefly Watch 2008–2016 e 2018–2023 (USA)                                                            | raw/fireflywatch/manifest.json               | 2026-10-20                | ~25.000 + ~16.500 rilievi                                                                                                                  |
| EEA Waterbase – Water Quality ICM 2026 (CC BY 4.0)                                                   | raw/waterbase/manifest.json                  | 2026-10-20                | 96,6 M misure; 37,9 M di pesticidi dopo la pulizia                                                                                         |
| USGS, uso agricolo stimato di pesticidi per contea 1992–2019 (pubblico dominio)                      | raw/usgs_pesticidi/manifest.json             | 2026-10-20                | ~9,5 M righe composto × contea × anno                                                                                                      |
| Water Quality Portal, pesticidi nelle acque USA 1990–2025 (servizio WQX 2.2)                         | raw/wqp/manifest.json                        | 2026-10-21                | 21,6 M misure, 85.537 stazioni; 19,7 M misure di pesticidi dopo la pulizia (pulizia corretta il 04/11/2026: vedi `docs/diario_mongodb.md`) |
| Turismo: Eurostat notti per regione NUTS2, visite ai parchi nazionali USA, zone note per le lucciole | raw/turismo/manifest.json                    | 2026-10-28                | —                                                                                                                                          |
| NASA Black Marble VNP46A4 (luce notturna annuale, 500 m), solo nei pixel delle osservazioni          | script 20 (manifest da aggiungere)           | ott. 2026 (da registrare) | —                                                                                                                                          |
| ESA WorldCover 2021 (10 m) e Hansen Global Forest Change v1.12 (30 m)                                | script 22 (manifest da aggiungere)           | ott. 2026 (da registrare) | —                                                                                                                                          |

Archiviata: Canadian Water Monitoring Program for Pesticides (archivio/canada/raw/cwmpp/manifest.json).

Citazioni GBIF:

- GBIF.org (20 October 2026) GBIF Occurrence Download https://doi.org/10.15468/dl.bw64y2
- GBIF.org (20 October 2026) GBIF Occurrence Download https://doi.org/10.15468/dl.yavv3s

Licenza complessiva dei download GBIF: CC BY-NC 4.0. Firefly Watch: licenza non indicata dalla fonte, uso didattico con citazione.

## Come riprodurre

Tutti i comandi si lanciano dalla cartella principale del progetto.

1. Installare le librerie: `pip install -r requirements.txt`
2. Download GBIF delle lucciole, in uno di questi modi:
   - scaricare lo stesso file dal DOI e metterlo in `raw/gbif/`, poi verificarlo:
     `python import/01_gbif_download.py verifica 0036638-260928105237408`
   - oppure scaricarlo con lo script: `python import/01_gbif_download.py fetch 0036638-260928105237408`
   - oppure rifare la richiesta da zero (dati aggiornati, quindi non identici):
     impostare `GBIF_USER`, `GBIF_PASSWORD`, `GBIF_EMAIL` ed eseguire
     `python import/01_gbif_download.py request`
3. Cube dello sforzo: `python import/01_gbif_download.py fetch 0036968-260928105237408`
   - sforzo per cella H3 e anno: `python import/23_sforzo_insetti.py` (scrive `processed/sforzo/sforzo_insetti_h3.parquet`)
4. Firefly Watch: `python import/03_fireflywatch_download.py` (verifica: `... verifica`)
5. Waterbase: `python import/04_waterbase_download.py`, poi `python import/05_waterbase_pesticidi.py`
6. USGS per contea: `python import/06_usgs_pesticidi_contee.py` (2013–2019: download manuale dai DOI, vedi lo script)
7. Water Quality Portal: `python import/07_wqp_ricognizione.py` (conteggi), poi `python import/08_wqp_download.py`
   (alcune ore; si può interrompere e riprendere)
8. Pulizia WQP: `python import/09_wqp_pesticidi.py` (richiede il passo 5)
   - Turismo: `python import/10_turismo_download.py` (in parte manuale, vedi lo script), poi la pulizia
     `python import/13_turismo_pulizia.py` e le celle `python import/15_celle_turismo.py --scarica`
     seguito da `python import/15_celle_turismo.py`; i file prodotti in `processed/turismo/` li legge lo script 35
   - Lucciole: `python import/11_lucciole_pulizia.py` (richiede i passi 2 e 4): GBIF e Firefly Watch in
     `processed/lucciole/osservazioni.parquet`, con perimetro, incertezza, doppioni e pseudonimi
9. Luce notturna nel punto di ogni osservazione (token NASA in `LAADS_TOKEN`, vedi `lumos.env.esempio`):
   `python import/20_luce_blackmarble.py --input raw/gbif/0036638-260928105237408.zip --cartella-output processed --solo-controllo`,
   poi lo stesso comando senza `--solo-controllo`
10. Celle del perimetro: `python import/21_celle_perimetro.py` (osservazioni GBIF e rilievi Firefly Watch)
    - pixel da aggiungere senza rifare le misure già fatte: `python import/26_pixel_aggiunti.py`;
      i comandi per misurarli sono nello script
    - tabelle finali di luce e suolo in Parquet, da condividere: `python import/25_luce_suolo_parquet.py`;
      caricamento in MongoDB: `python import/34_mongo_pixel.py --collega-osservazioni`
    - sforzo sugli insetti in MongoDB (sforzo di osservazione): `python import/36_mongo_sforzo.py`
11. Copertura del suolo e perdita di alberi: `python import/22_copertura_suolo.py --celle processed/celle_usa_europa.csv`
    11b. Pixel di controllo (celle senza osservazioni, per il confronto): `python import/24_pixel_controllo.py`, poi i
    comandi con `20_luce_blackmarble.py` e `22_copertura_suolo.py` su `processed/controllo/` che lo script stampa
    in testa (prima con `--solo-controllo`, poi senza)
12. Prime analisi: `python import/analisi/analizza_copertura.py`
13. Esplorare i dati: `notebooks/01_esplora_gbif.ipynb`
14. MongoDB (server locale su `localhost:27017`, database `lucciole`; servono i passi 5 e 8), in quest'ordine:
    `python import/30_mongo_sostanze.py`, `python import/31_mongo_stazioni.py`,
    `python import/32_mongo_misure_annuali.py`, Celle H3 delle stazioni (richiedono i passi 31 e 32): `python import/14_celle_stazioni.py --scarica 2016`,
    `python import/14_celle_stazioni.py --scarica 2022` (3,6 e 3,8 GB), `python import/14_celle_stazioni.py`
    (calcolo, senza toccare MongoDB) e infine ` python import/14_celle_stazioni.py --aggiorna-mongo --anche-misure``python import/33_mongo_osservazioni.py ` (dopo lo script 11),
    `python import/34_mongo_pixel.py --collega-osservazioni`, `python import/35_mongo_turismo.py`,
    `python import/36_mongo_sforzo.py` (ognuno accetta `--prova` per controllare senza scrivere).
15. Schemi di validazione ed elenco dei campi: `python import/37_mongo_schemi.py` scrive i `.json` in `schema/`
    e il dizionario dei dati in `docs/dizionario_dati.md`; `schema/test_rifiuti.js` verifica che gli inserimenti
    non validi vengano rifiutati.
16. MongoDB (server locale su `localhost:27017`, database `lucciole`; servono i passi 5 e 8), in quest'ordine:
    `python import/30_mongo_sostanze.py`, `python import/31_mongo_stazioni.py`,
    `python import/32_mongo_misure_annuali.py`, `python import/33_mongo_osservazioni.py` (dopo lo script 11),
    `python import/34_mongo_pixel.py --collega-osservazioni`, `python import/35_mongo_turismo.py`,
    `python import/36_mongo_sforzo.py` (ognuno accetta `--prova` per controllare senza scrivere).
    Poi le celle H3 delle stazioni (richiedono 31 e 32):
    `python import/14_celle_stazioni.py --scarica 2016`, `python import/14_celle_stazioni.py --scarica 2022`
    (3,6 e 3,8 GB), `python import/14_celle_stazioni.py` (calcolo, senza toccare MongoDB) e infine
    `python import/14_celle_stazioni.py --aggiorna-mongo --anche-misure`.
17. Indici: `mongosh --file indexes/crea_indici.js`; i piani di esecuzione prima e dopo ogni indice sono in `explain/`.
18. Operazioni: scritture in `crud/`, letture e aggregazioni in `queries/` (da eseguire con `mongosh --file`).
19. Campione per la consegna (1000 documenti per collezione): `python sample/genera_campione.py`.
20. Neo4j (facoltativo, istanza locale su `neo4j://127.0.0.1:7687`): `export NEO4J_PASSWORD='…'` e
    `python import/40_neo4j_carica.py` (con `--prova 1000` per un controllo rapido); crea nodi `Cella`
    collegati dalle relazioni `VICINA`.

Modello, verifiche e anomalie trovate sono descritti in `docs/diario_mongodb.md`.

Con Docker (stesse librerie per tutti):

```
docker build -t lumos .
docker run --rm -v "$PWD":/app --env-file lumos.env lumos import/20_luce_blackmarble.py --help
```
