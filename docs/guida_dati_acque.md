# Guida all'acquisizione dei dati sulle acque e sui pesticidi

Versione del 20/10/2026, aggiornata il 22/10/2026. Perimetro: Europa e Stati Uniti; anni 1990–2025
(periodo di analisi 2012–2023, vedi decisioni_aperte.md D1). Il Canada è stato escluso il 22/10/2026 (D3):
la sezione C resta come documentazione di ciò che è stato acquisito e poi archiviato in `archivio/canada/`.

Obiettivo: per ogni area, due tipi di dato sui pesticidi.

| Area | Pesticidi **misurati** nelle acque | Pesticidi **applicati** (stime) |
|---|---|---|
| Europa | EEA Waterbase – Water Quality ICM 2026 | PEST-CHEMGRIDS (griglia globale) |
| Stati Uniti | Water Quality Portal (USGS, EPA, agenzie statali) | USGS, uso agricolo stimato per contea + PEST-CHEMGRIDS |

Regole valide per tutte le fonti:
- i file scaricati vanno in `raw/<fonte>/` e **non si modificano mai**;
- ogni fonte ha un `manifest.json` (URL, data, dimensione, sha256), scritto dagli script con `scripts/comune.py`;
- filtri e trasformazioni producono file nuovi in `processed/`, mai sovrascrivendo i grezzi;
- ogni scelta (sostanze incluse, anni, matrici) va annotata nella documentazione con il numero di misure escluse.

---

## A. Europa – EEA Waterbase

**Cosa contiene.** Analisi delle acque di fiumi, laghi e falde inviate dai paesi europei all'EEA.
Una riga per misura: stazione, sostanza (codice CAS), data, valore, unità, flag "sotto il limite di
quantificazione" (LOQ), controlli di qualità dell'EEA. Licenza CC BY 4.0.

Campi principali (verificati sul servizio Discodata dell'EEA):
`countryCode`, `monitoringSiteIdentifier`, `monitoringSiteIdentifierScheme`, `parameterWaterBodyCategory`
(RW fiumi, LW laghi, GW falde…), `observedPropertyDeterminandCode` (es. `CAS_15972-60-8`),
`observedPropertyDeterminandLabel`, `procedureAnalysedMatrix` (W = acqua), `resultUom`,
`phenomenonTimeSamplingDate`, `phenomenonTimeReferenceYear`, `resultObservedValue`,
`resultQualityObservedValueBelowLOQ`, `procedureLOQValue`, `metadata_statements`.

**A1. Individuare i file (browser, a cura di Salvatore).**
Pagina: https://www.eea.europa.eu/data-and-maps/data/waterbase-water-quality-icm →
riga "Waterbase - Water Quality ICM, 2026" → "Direct download". Annotare nome, dimensione e link di:
- `…DisaggregatedData…` (le misure; il file grande),
- `…SpatialObject_DerivedData…` (le stazioni, con coordinate),
- i file di definizione delle colonne (`…dataset_definition…`).

**A2. Elenco ufficiale dei pesticidi.** Scaricare l'allegato con le 301 sostanze dell'indicatore EEA
"Pesticides in rivers, lakes and groundwater" (Annex 1–2), dalla pagina
https://water.europa.eu/freshwater/europe-freshwater/pesticides/documentation .
Serve per decidere quali codici CAS sono pesticidi in modo documentato, non arbitrario.
Salvarlo in `raw/waterbase/`.

**A3. Download** – `scripts/04_waterbase_download.py` (da scrivere con i link di A1).
Scarica i file in `raw/waterbase/` e scrive il manifest. Spazio su disco disponibile: ~900 GB.

**A4. Filtro dei pesticidi** – `scripts/05_waterbase_pesticidi.py` (DuckDB). Tiene solo:
- sostanze dell'elenco EEA (A2), tramite `observedPropertyDeterminandCode`;
- matrice acqua (`procedureAnalysedMatrix = 'W'`; esclusi sedimenti, organismi, particolato);
- anni 1990–2025;
- stazioni presenti nella tabella SpatialObject con coordinate.
Output: `processed/waterbase_pesticidi.parquet` + report con i conteggi esclusi per motivo.

**A5. Regole di qualità** (allineate alla metodologia EEA dell'indicatore pesticidi):
- valori con flag sotto LOQ: **mai trattati come zero**; si conserva il flag e il LOQ; per le medie si usa LOQ/2;
- valori sotto LOQ senza LOQ riportato: esclusi dalle medie, conteggiati nel report;
- unità armonizzate in µg/L;
- `metadata_statements` con segnalazione di outlier: esclusi dalle medie, conteggiati nel report.

**A6. Controllo.** Misure per paese, anno, sostanza; numero di stazioni; quota sotto LOQ.

Piano di riserva: servizio Discodata (`https://discodata.eea.europa.eu/sql?query=...&p=1&nrOfHits=20000`,
tabella `[WISE_SOE].[latest].[Waterbase_T_WISE6_DisaggregatedData]`). Limiti: 20.000 righe per
richiesta, 20 secondi per query. Da usare solo se il download completo non fosse disponibile.

---

## B. Stati Uniti

### B-I. Pesticidi applicati – USGS, stime per contea

**Cosa contiene.** Chilogrammi di ogni principio attivo usati in agricoltura, per contea e anno,
negli Stati Uniti contigui. Pubblico dominio. File tabulati: composto, anno, codice FIPS di stato e
contea, kg (stima bassa ed alta).

Rilasci da coprire (anni diversi in pubblicazioni diverse):
- 1992–2009: USGS Data Series 752;
- 2008–2012: USGS Data Series 907;
- 2013–2017 (ver. 2.0): https://doi.org/10.5066/P9F2SRYH ;
- 2018 e successivi: rilasci "preliminary" annuali.
Tabelle 1992–2012 anche sulla pagina del Pesticide National Synthesis Project: https://doi.org/10.5066/F7NP22KM

**B1. Download** – `scripts/06_usgs_pesticidi_contee.py`: tutti i rilasci in `raw/usgs_pesticidi/`, un manifest.
**B2. Armonizzazione** – unione degli anni in un'unica tabella; anni sovrapposti (2008–2009) presi
dal rilascio più recente; nomi dei composti uniformati.
**Da documentare:** i metodi di stima cambiano tra i rilasci (per esempio sul trattamento dei semi
conciati), quindi la serie non è perfettamente omogenea; si usano le stime **basse** come principali
e le alte come verifica.
**B3. Contee → celle** – con i confini delle contee (US Census, TIGER/Line) il valore di ogni contea
viene ripartito sugli esagoni in proporzione alla superficie (fase di aggregazione).

### B-II. Pesticidi misurati – Water Quality Portal (WQP)

**Cosa contiene.** Le analisi delle acque di USGS, EPA e agenzie statali, con servizi web filtrabili.
- Misure: `https://www.waterqualitydata.us/data/Result/search?`
- Stazioni: `https://www.waterqualitydata.us/data/Station/search?`
- Parametri utili: `countrycode=US`, `statecode=US:XX`, `characteristicType=...`, `sampleMedia=Water`,
  `startDateLo=01-01-1990`, `startDateHi=12-31-2025` (formato MM-GG-AAAA), `mimeType=csv`, `zip=yes`.

**B4. Ricognizione** – `scripts/07_wqp_riepilogo.py`: prima di scaricare, chiede il **numero** di misure
di pesticidi per stato (servizio di riepilogo) e lo salva in un CSV. Serve a stimare il volume e a
verificare il nome esatto del gruppo di sostanze "pesticidi" nel vocabolario WQP (da confermare con
la prima esecuzione; l'elenco dei valori ammessi è su https://www.waterqualitydata.us/Codes/characteristictype).
**B5. Download** – `scripts/08_wqp_download.py`: uno stato alla volta, file separati in
`raw/wqp/<stato>.zip` (misure) e `raw/wqp/stazioni/<stato>.zip`; se una richiesta fallisce si ripete
solo quella; manifest unico.
**B6. Filtro e armonizzazione** – come per Waterbase: sostanze allineate tramite codice CAS
(tabella di corrispondenza WQP ↔ EEA), unità in µg/L, valori "non rilevati" mai trattati come zero.

---

## C. Canada (escluso il 22/10/2026, dati in `archivio/canada/`)

**C1. Canadian Water Monitoring Program for Pesticides (CWMPP)** – Health Canada / ECCC,
Open Government Licence – Canada. Oltre 200 pesticidi in acque superficiali e sotterranee,
campioni circa due volte a settimana nella stagione di crescita.
Pagina dei file: https://data-donnees.az.ec.gc.ca/data/sites/assess/Canadian-Water-Monitoring-Program-for-Pesticides-(CWMPP)-Data?lang=en
(si carica solo nel browser: serve uno screenshot dei file per scrivere lo script).
**Limite da dichiarare:** programma recente (pilota di due anni, piena attività dal 2024), quindi
utile come dato recente, non per le tendenze di lungo periodo; i siti cambiano di anno in anno.

**C2. Script** – `archivio/canada/scripts/10_cwmpp_download.py` e `11_cwmpp_pesticidi.py`.

**C3. Cosa non c'è.** Il monitoraggio federale di lungo periodo (ECCC, dal 2000) copre soprattutto
nutrienti, metalli e parametri fisici, non i pesticidi in modo regolare. Non esiste un equivalente
delle stime USGS per contea. Per il Canada le pressioni da pesticidi sono quindi rappresentate dal
livello comune (PEST-CHEMGRIDS, FAOSTAT) e, dagli anni recenti, da CWMPP.

---

## D. Passi comuni dopo l'acquisizione

1. **Tabella delle sostanze** (`processed/sostanze.csv`): codice CAS, nome, classe (erbicida, insetticida,
   fungicida…), presenza in ciascuna fonte. È anche il nodo `Sostanza` del grafo Neo4j.
2. **Tabella delle stazioni** unificata (Europa, USA): identificativo, fonte, coordinate,
   tipo di acqua, cella H3.
3. **Aggregazione per stazione, sostanza e anno**: numero di campioni, media (LOQ/2 per i valori sotto
   LOQ), massimo, quota sotto LOQ. È la relazione `RILEVA` del grafo e la collezione `stazioni` di MongoDB.
4. **Aggregazione per cella e anno**: numero di stazioni, sostanze rilevate, superamenti.
5. **Report di qualità** con tutte le esclusioni, per fonte.

## E. Asimmetrie da dichiarare nella documentazione

- Solo gli USA hanno stime di uso per unità amministrativa fine (contea).
- I limiti di quantificazione e le liste di sostanze analizzate cambiano tra paesi e nel tempo:
  un'assenza di rilevamento non equivale ad assenza della sostanza.
- Le stazioni misurano l'acqua, non il suolo dove vivono le larve delle lucciole: il dato è un
  indicatore indiretto della pressione da pesticidi nel territorio.
