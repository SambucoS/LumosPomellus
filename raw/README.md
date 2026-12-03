# raw/ — dati grezzi

Questa cartella contiene i dati così come scaricati dalle fonti, prima di qualunque elaborazione. I file non vengono mai modificati a mano: ogni trasformazione avviene negli script di `import/` e produce file in `processed/`.

## Cosa è incluso nel repository

I dati grezzi completi occupano diversi gigabyte (archivi Waterbase e WQP, tessere satellitari Black Marble e WorldCover, download GBIF) e non sono inclusi. Il repository conserva soltanto:

1. **I manifest dei download** (`manifest*.json`, `manifest_*.csv`, `*.request.json`). Per ogni file scaricato registrano la fonte, l'URL, la data di acquisizione, la dimensione e, dove disponibili, l'impronta sha256, la licenza e la citazione. Documentano quindi con precisione quali dati sono stati usati e quando.
2. **I file ottenuti a mano**, che nessuno script può riscaricare e senza i quali gli script del turismo (13 e 15) non sono rieseguibili:
   - `turismo/zone_lucciole_note.csv`: elenco, compilato dal gruppo, delle zone note per la presenza di lucciole, con la fonte di ciascuna;
   - `turismo/nps_ranking_2000.csv` … `turismo/nps_ranking_2025.csv`: classifiche annuali delle visite alle unità del National Park Service, esportate manualmente dal sito delle statistiche NPS;
   - `turismo/nps_codici_manuali.csv`: corrispondenze tra nomi e codici delle unità NPS, verificate a mano.
3. **Il file Eurostat delle presenze turistiche** (`turismo/eurostat_tour_occ_nin2.csv`). Lo script 10 lo riscaricherebbe, ma Eurostat aggiorna i dati nel tempo: il file è conservato per congelare la versione effettivamente usata (download del 28/10/2026).
4. **I README originali delle fonti** (`waterbase/README.md`, `corpi_idrici/README.md`).

## Fonti, script di download e date di acquisizione

| Cartella | Fonte | Script | Acquisizione | Licenza |
|---|---|---|---|---|
| `gbif/` | GBIF, osservazioni di Lampyridae (DOI 10.15468/dl.bw64y2) e cubo degli insetti per lo sforzo di osservazione (DOI 10.15468/dl.yavv3s) | 01, 23 | 20/10/2026 | CC BY-NC 4.0 |
| `fireflywatch/` | Firefly Watch (Museum of Science Boston, Mass Audubon) | 03 | 20/10/2026 | non indicata dalla fonte; uso didattico con citazione |
| `waterbase/` | EEA Waterbase – Water Quality ICM, 2026 | 04 | 20/10/2026 | CC BY 4.0 |
| `wqp/` | Water Quality Portal (USGS, EPA, NWQMC), servizio WQX 2.2 (DOI 10.5066/P9QRKUVJ) | 07, 08 | 21/10/2026 | dati pubblici USA, con citazione |
| `turismo/` | Eurostat `tour_occ_nin2`; NPS Visitor Use Statistics; confini NPS e NUTS 2021 (GISCO); elenco manuale | 10, 15 | 28/10/2026 | Eurostat: riuso con citazione; NPS: pubblico dominio; NUTS: © EuroGeographics |
| `corpi_idrici/` | EEA WISE WFD Reference Spatial Datasets, versione 1.9 (settembre 2025) | 14 | vedi manifest | vedi README della fonte |
| `blackmarble/` | NASA Black Marble VNP46A4 (collezione 5200), luce notturna annuale | 20 | 04/11/2026 | dati NASA, uso libero con citazione |
| `copertura/` | ESA WorldCover 2021 v200; Hansen Global Forest Change | 22 | 04/11/2026 | CC BY 4.0 |

## Come ricostruire la cartella completa

Gli script di download, eseguiti dalla cartella principale nell'ordine della tabella, ricreano i file mancanti e aggiornano i manifest. Due avvertenze:

- **Black Marble** richiede un account NASA Earthdata gratuito: il token personale va inserito in `lumos.env`, creato a partire da `lumos.env.esempio`. Il token non è incluso nel repository.
- **Le fonti vengono aggiornate nel tempo** (in particolare Waterbase, Water Quality Portal ed Eurostat): un nuovo download può restituire dati diversi da quelli usati nel progetto. Fanno eccezione i download GBIF, che tramite il DOI restituiscono esattamente gli stessi record. I risultati del progetto si riferiscono ai dati acquisiti nelle date indicate.
