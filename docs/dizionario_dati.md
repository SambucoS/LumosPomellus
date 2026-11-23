# Dizionario dei dati (database `lucciole`)

Generato da `scripts/37_mongo_schemi.py` dalle `description` degli schemi di validazione: per cambiare un testo si modifica lo schema nello script di caricamento, non questo file.

## `sostanze`

Sostanza pesticida dell'elenco EEA, con approvazione UE e soglie di qualita' delle acque

Script: `scripts/30_mongo_sostanze.py`

| Campo | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `_id` | string | sì | Codice della sostanza in Waterbase: CAS_ seguito dal numero CAS, oppure codice EEA_ |
| `cas` | string |  | Numero CAS (registro internazionale delle sostanze chimiche), se esiste |
| `nome` | string | sì | Nome della sostanza (in inglese, come nell'elenco EEA) |
| `usi` | array | sì | Usi dichiarati dall'EEA (Insecticide, Herbicide, ...): una sostanza puo' averne piu' d'uno |
| `classe` | uno tra: insetticida, erbicida, fungicida, acaricida, nematicida, metabolita, altro | sì | Classe principale usata nei confronti (insetticida se tra gli usi c'e' Insecticide) |
| `insetticida` | bool | sì | Vero se la sostanza e' usata anche come insetticida: la classe piu' rilevante per le lucciole |
| `ue` | object |  | Stato di approvazione nell'Unione europea (banca dati UE dei pesticidi) |
| `ue.approvata` | bool |  | Vero se oggi approvata nell'UE |
| `ue.fino_a` | date |  | Data di scadenza dell'approvazione |
| `eqs` | object |  | Soglie di qualita' ambientale UE (EQS), in microgrammi per litro |
| `eqs.media_annua_ug_l` | double |  | Soglia per la media dell'anno (AA-EQS) |
| `eqs.massima_ug_l` | double |  | Soglia per la singola misura (MAC-EQS) |
| `nomi_usa` | array |  | Nomi della sostanza nel Water Quality Portal (USA), per collegare le misure WQP |

## `stazioni`

Stazione di monitoraggio delle acque con misure di pesticidi (Waterbase per l'Europa, WQP per gli USA)

Script: `scripts/31_mongo_stazioni.py`

| Campo | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `_id` | string | sì | Codice unico: fonte (WB: o WQP:) seguita dal codice della stazione |
| `fonte` | uno tra: Waterbase, WQP | sì | Banca dati di provenienza: Waterbase (EEA) o Water Quality Portal (USA); dice quali campi propri aspettarsi nel documento |
| `area` | uno tra: Europa, USA | sì | Area di studio (D3, D4, D13) |
| `paese` | string | sì | Paese della stazione, codice a due lettere (Grecia EL, come in Waterbase) |
| `codice` | string | sì | Codice della stazione nella fonte originale |
| `nome` | string |  | Nome della stazione, se pubblicato |
| `schemi_codice` | array |  | Solo Waterbase: schemi in cui compare il codice della stazione |
| `categoria_acqua` | uno tra: RW, LW, GW, TW, CW, TeW, WE, altro | sì | Tipo di acqua: RW fiumi, LW laghi, GW falde, TW transizione, CW costiere, TeW territoriali, WE zone umide (D10) |
| `posizione` | object |  | Punto in GeoJSON: coordinates = [longitudine, latitudine], gradi WGS84; assente se le coordinate sono riservate o non valide (D11) |
| `posizione.type` | uno tra: Point | sì | Tipo di geometria GeoJSON: sempre Point |
| `posizione.coordinates` | array | sì | [longitudine, latitudine] in gradi |
| `coordinate` | object |  | Solo WQP: come sono state rilevate le coordinate |
| `coordinate.datum` |  |  | Sistema di riferimento dichiarato (UNKWN = sconosciuto) |
| `coordinate.accuratezza` |  |  | Accuratezza dichiarata della posizione |
| `coordinate.unita_accuratezza` |  |  | Unita' di misura dell'accuratezza |
| `corpo_idrico` | object |  | Solo Waterbase: corpo idrico della Direttiva Quadro Acque in cui sta la stazione |
| `corpo_idrico.codice` | string |  | Codice del corpo idrico (lo stesso dei confini EEA WISE, D25) |
| `corpo_idrico.nome` | string |  | Nome del corpo idrico |
| `corpo_idrico.tipo` | string |  | Tipo: fiume, lago, falda, acque di transizione o costiere |
| `corpo_idrico.distretto` | string |  | Distretto idrografico (bacino di gestione) |
| `amministrativo` | object |  | Solo WQP: unita' amministrative e bacino della stazione |
| `amministrativo.stato_fips` | string |  | Stato USA, codice FIPS a due cifre |
| `amministrativo.contea_fips` | string |  | Contea, codice FIPS |
| `amministrativo.bacino_huc8` | string |  | Bacino idrografico USGS a 8 cifre (HUC8) |
| `tipo_stazione` | string |  | Solo WQP: tipo di sito (fiume, pozzo, lago, ...) |
| `organizzazione` | string |  | Solo WQP: ente che gestisce la stazione |
| `celle` | array |  | Esagoni H3 per l'analisi, con il loro peso: dal punto (peso 1) o, per le stazioni senza coordinate, dal corpo idrico (D25). Assente se la stazione non e' usabile per cella |
| `celle[].h3` | string | sì | Esagono H3 di risoluzione 5 (circa 250 km2) |
| `celle[].h3_r3` | string | sì | Esagono madre di risoluzione 3 (circa 12.000 km2) |
| `celle[].peso` | double | sì | Quota della stazione attribuita all'esagono; i pesi sommano a 1 |
| `celle[].origine` | uno tra: posizione, corpo_idrico | sì | Da dove viene l'esagono: posizione della stazione o corpo idrico |
| `celle_esito` | uno tra: posizione, corpo_idrico, troppo_esteso, non_trovato, senza_corpo_idrico, non_valutata |  | Perche' la stazione ha o non ha celle (D25): troppo_esteso = corpo idrico oltre 49 celle; non_valutata = fuori perimetro |
| `nel_perimetro` | bool | sì | Vero se la stazione e' nell'area di studio (48 stati USA contigui, Europa di D13) |
| `riservata` | bool |  | Vero se il paese non pubblica le coordinate |
| `problemi` | array |  | Anomalie trovate nella pulizia (senza_coordinate, datum_sconosciuto, alaska, ...) |
| `misure` | object | sì | Riepilogo delle misure di pesticidi della stazione (dettaglio in misure_annuali) |
| `misure.n` | int o long | sì | Numero di misure |
| `misure.primo_anno` | int | sì | Primo anno con misure |
| `misure.ultimo_anno` | int | sì | Ultimo anno con misure |
| `misure.n_sostanze` | int | sì | Sostanze diverse misurate |

Controllo aggiuntivo con `$expr` (rapporti tra campi diversi dello stesso documento): vedi lo script.

## `misure_annuali`

Misure di pesticidi di una stazione in un anno (bucket: tutte le sostanze dell'anno in un documento)

Script: `scripts/32_mongo_misure_annuali.py`

| Campo | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `_id` | string | sì | Codice della stazione seguito dall'anno (es. WB:FR123:2020) |
| `stazione_id` | string | sì | Riferimento alla stazione (_id in stazioni) |
| `anno` | int | sì | Anno delle misure |
| `fonte` | uno tra: Waterbase, WQP | sì | Copiato dalla stazione (riferimento esteso) |
| `area` | uno tra: Europa, USA | sì | Copiato dalla stazione (riferimento esteso) |
| `paese` | string | sì | Copiato dalla stazione (riferimento esteso) |
| `categoria_acqua` | string | sì | Copiato dalla stazione (riferimento esteso) |
| `nel_perimetro` | bool | sì | Copiato dalla stazione (riferimento esteso) |
| `posizione` | object |  | Copiato dalla stazione: punto GeoJSON, per le ricerche geografiche senza $lookup |
| `celle` | array |  | Copiato dalla stazione: esagoni H3 con peso (D25); la forma e' controllata in stazioni |
| `riepilogo` | object | sì | Conteggi dell'anno ricavati dall'array sostanze (pattern computed); la coerenza e' controllata dal validatore con $expr |
| `riepilogo.n_rilevate` | int o long | sì | Sostanze rilevate almeno una volta nell'anno |
| `riepilogo.superamenti_mac` | int o long |  | Campioni sopra la soglia massima ammissibile, tutte le sostanze |
| `riepilogo.sopra_eqs_media` | int o long |  | Sostanze con media annua sopra la soglia di media annua |
| `sostanze` | array | sì | Una voce per ogni sostanza misurata nell'anno |
| `sostanze[].id` | string |  | Codice della sostanza (_id in sostanze) |
| `sostanze[].nome` | string |  | Nome della sostanza (copiato da sostanze) |
| `sostanze[].n` | int o long | sì | Numero di campioni analizzati |
| `sostanze[].rilevate` | int o long | sì | Campioni con valore sopra il limite di quantificazione (D6) |
| `sostanze[].freq` | double | sì | Frequenza di rilevamento: rilevate / n |
| `sostanze[].media_ug_l` | double |  | Concentrazione media in microgrammi per litro; sotto il limite vale meta' del limite |
| `sostanze[].max_ug_l` | double |  | Concentrazione massima misurata, microgrammi per litro |
| `sostanze[].loq_mediano_ug_l` | double |  | Limite di quantificazione mediano dei laboratori (limiti <= 0 = non dichiarati, D7) |
| `sostanze[].superamenti_mac` | int o long |  | Campioni sopra la soglia massima ammissibile (MAC-EQS) |
| `sostanze[].tracce` | int o long |  | Solo WQP: campioni segnalati presenti ma non quantificati |
| `sostanze[].supera_eqs_media` | bool |  | Vero se la media dell'anno supera la soglia di media annua (AA-EQS) |
| `sostanze[].n_sc` | int o long |  | Campioni confrontabili alla soglia comune Europa-USA (D8) |
| `sostanze[].rilevate_sc` | int o long |  | Campioni quantificati sopra la soglia comune (D8) |

Controllo aggiuntivo con `$expr` (rapporti tra campi diversi dello stesso documento): vedi lo script.

## `osservazioni`

Osservazione di lucciole: presenza GBIF o rilievo Firefly Watch (pulizia unica, script 11)

Script: `scripts/33_mongo_osservazioni.py`

| Campo | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `_id` | string | sì | Codice unico: GBIF: e il codice GBIF, oppure FFW1:/FFW2: e sito, data e ora del rilievo |
| `fonte` | uno tra: GBIF, Firefly Watch | sì | Banca dati di provenienza; dice quale sotto-documento c'e' (gbif o rilievo) |
| `tipo` | uno tra: presenza, rilievo | sì | presenza: lucciola vista (GBIF); rilievo: serata di osservazione con o senza lucciole (D16) |
| `area` | uno tra: Europa, USA | sì | Area di studio (D3, D4, D13) |
| `paese` | string |  | Paese, codice ISO a due lettere (Grecia GR, Regno Unito GB, come in GBIF) |
| `stato` | string |  | Stato USA o regione europea, come indicato dalla fonte |
| `contea` | object |  | Contea o provincia |
| `contea.nome` | string |  | Nome |
| `contea.gadm` | string |  | Codice GADM dell'unita' amministrativa |
| `posizione` | object |  | Punto in GeoJSON: coordinates = [longitudine, latitudine], gradi WGS84 |
| `posizione.type` | uno tra: Point | sì | Tipo di geometria GeoJSON: sempre Point |
| `posizione.coordinates` | array | sì | [longitudine, latitudine] in gradi |
| `cella_h3` | string |  | Esagono H3 di risoluzione 5 (circa 250 km2); solo con incertezza fino a 10 km (D15) |
| `cella_h3_r3` | string |  | Esagono H3 di risoluzione 3 (circa 12.000 km2), per ogni record con posizione |
| `pixel` | string |  | Pixel Black Marble che contiene l'osservazione (_id in pixel); scritto dallo script 34 |
| `incertezza_m` | double |  | Incertezza della posizione dichiarata dalla fonte, in metri |
| `data` | date |  | Data dell'osservazione, solo se nota al giorno |
| `anno` | int |  | Anno dell'osservazione (gli esemplari di museo arrivano al 1600) |
| `mese` | int |  | Mese, se noto |
| `presente` | bool |  | Vero se sono state viste lucciole (per i rilievi puo' essere falso) |
| `nel_perimetro` | bool | sì | Vero se l'osservazione e' nell'area di studio |
| `uso` | object | sì | In quali analisi conta il record |
| `uso.risoluzione_5` | bool | sì | Entra nelle celle di risoluzione 5 (incertezza fino a 10 km, D15) |
| `uso.evento` | bool | sì | Conta come evento: non e' un doppione, o ne e' il rappresentante (D14) |
| `uso.m2` | bool | sì | Conta per la quota di lucciole sugli insetti (stessi filtri del cubo, D14, D15) |
| `coordinate_generalizzate` | bool |  | Vero se la posizione e' stata spostata o arrotondata dall'editore |
| `doppione` | object |  | Solo se il record ha doppioni (stesso taxon, giorno e luogo, D14) |
| `doppione.gruppo` | string | sì | Codice del gruppo di doppioni |
| `doppione.rappresentante` | bool | sì | Vero per il record che rappresenta il gruppo |
| `problemi` | array |  | Anomalie trovate nella pulizia (incertezza_alta, data_senza_giorno, ...) |
| `gbif` | object |  | Solo GBIF: tassonomia, provenienza e licenza del record |
| `gbif.specie` | string |  | Specie |
| `gbif.genere` | string |  | Genere |
| `gbif.rango` | string |  | Livello di identificazione (SPECIES, GENUS, ...) |
| `gbif.taxon` | string |  | Codice del taxon in GBIF |
| `gbif.nome_accettato` | string |  | Nome scientifico accettato, con autore |
| `gbif.tipo_record` | string | sì | Tipo di record (HUMAN_OBSERVATION, PRESERVED_SPECIMEN, ...) |
| `gbif.individui` | double |  | Numero di individui, se dichiarato |
| `gbif.stadio` | string |  | Stadio di vita (Adult, Larva, ...) |
| `gbif.dataset` | string | sì | Codice del dataset di origine |
| `gbif.nome_dataset` | string |  | Nome del dataset |
| `gbif.editore` | string |  | Ente che pubblica il dataset |
| `gbif.licenza` | string |  | Licenza del record (CC0, CC BY, ...) |
| `gbif.osservatore` | string |  | Pseudonimo dell'osservatore (il nome non e' conservato) |
| `rilievo` | object |  | Solo Firefly Watch: protocollo, sito e condizioni della serata |
| `rilievo.protocollo` | uno tra: FFW 2008-2016, FFW 2018-2023 | sì | Versione del protocollo Firefly Watch |
| `rilievo.sito` | string | sì | Codice del sito del volontario |
| `rilievo.conteggio_codice` | int |  | Classe di lucciole contate, come codice da 0 a 5 |
| `rilievo.conteggio_classe` | uno tra: 0, 1-5, 6-10, 11-25, >25 |  | Lucciole contate nella serata, per classi |
| `rilievo.temperatura_f` | double |  | Temperatura della serata, in gradi Fahrenheit |
| `rilievo.habitat` | string |  | Habitat del sito dichiarato dal volontario |
| `rilievo.sfalcio` | string |  | Frequenza dello sfalcio dell'erba |
| `rilievo.fertilizzanti` | string |  | Uso di fertilizzanti nel sito |
| `rilievo.diserbanti` | string |  | Uso di diserbanti nel sito |
| `rilievo.pesticidi` | string |  | Uso di pesticidi nel sito |
| `rilievo.luce_artificiale` | string |  | Luce artificiale dichiarata dal volontario (Nessuna, lontana, vicina, dentro l'habitat) |

## `pixel`

Pixel NASA Black Marble (circa 500 m) con luce notturna, uso del suolo e perdita di alberi

Script: `scripts/34_mongo_pixel.py`

| Campo | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `_id` | string | sì | Codice del pixel in Black Marble: tessera (hXXvYY), riga e colonna del pixel nella tessera |
| `tipo` | uno tra: osservazione, controllo | sì | osservazione: pixel con osservazioni GBIF o rilievi Firefly Watch (D18, D23); controllo: pixel scelto a caso nel suo esagono H3, che contiene osservazioni o stazioni dell'acqua, come termine di confronto (D17); i controlli in acqua, senza uso del suolo o fuori perimetro non sono caricati (D21) |
| `area` | uno tra: Europa, USA | sì | Area di studio (D3, D4, D13) |
| `cella_h3` | string | sì | Esagono H3 di risoluzione 5 (circa 250 km2) che contiene il centro del pixel |
| `posizione` | object | sì | Centro del pixel in GeoJSON: coordinates = [longitudine, latitudine], gradi WGS84 |
| `posizione.type` | uno tra: Point | sì |  |
| `posizione.coordinates` | array | sì |  |
| `motivo` | uno tra: lucciole, stazioni, entrambi |  | Solo controlli: perche' l'esagono e' stato scelto (osservazioni, stazioni dell'acqua o entrambe) |
| `lucciole` | int |  | Solo pixel con osservazioni: quante volte sono state viste lucciole, cioe' osservazioni GBIF (doppioni compresi, D14) piu' rilievi Firefly Watch con lucciole. 0 = solo rilievi Firefly Watch, tutti senza lucciole (assenze vere, D23). I controlli non hanno il campo: sono non osservati, non assenze |
| `chioma_2000_pct` | double |  | Quota del pixel con chioma di alberi almeno al 30% nel 2000 (Hansen Global Forest Change); base della perdita di alberi |
| `copertura` | object |  | Uso del suolo nel 2021: quota della superficie del pixel per gruppo di classi. Le 11 classi originali restano nei Parquet di processed/luce_suolo/ |
| `copertura.fonte` | uno tra: ESA WorldCover 2021 v200 | sì |  |
| `copertura.gruppi` | object | sì |  |
| `copertura.gruppi.bosco` | double |  | Alberi (classe WorldCover 10) |
| `copertura.gruppi.prati` | double |  | Prati e pascoli, compresi muschi e licheni (classi 30 e 100) |
| `copertura.gruppi.arbusti` | double |  | Arbusteti (classe 20) |
| `copertura.gruppi.agricolo` | double |  | Coltivi (classe 40) |
| `copertura.gruppi.urbano` | double |  | Edificato (classe 50) |
| `copertura.gruppi.suolo_nudo_neve` | double |  | Suolo nudo o con vegetazione rada, neve e ghiaccio (classi 60 e 70) |
| `copertura.gruppi.acqua` | double |  | Acque permanenti (classe 80) |
| `copertura.gruppi.zone_umide` | double |  | Zone umide erbacee e mangrovie (classi 90 e 95) |
| `anni` | array | sì | Misure annuali (2012-2023): luce (nei controlli solo 2012, 2017 e 2023, D19) e perdita di alberi in tutti gli anni |
| `anni[].anno` | int | sì |  |
| `anni[].luce_nw_cm2_sr` | double |  | Luce notturna media dell'anno in nW/cm2/sr (Black Marble VNP46A4, senza neve, vicino al nadir) |
| `anni[].qualita_luce` | int |  | Qualita' della luce: 0 buona, 1 piu' bassa, 2 scarsa (nei confronti solo 0, D22) |
| `anni[].passaggi` | int |  | Notti senza nuvole usate per la media dell'anno (nei confronti almeno 10, D22) |
| `anni[].perdita_pct` | double |  | Quota del pixel in cui gli alberi presenti nel 2000 sono stati persi in quell'anno |
| `anni[].perdita_cumulata_pct` | double |  | Perdita di alberi dal 2001 fino a quell'anno, sulla superficie del pixel |

## `zone_turistiche`

Unita' del National Park System e zone note per le lucciole

Script: `scripts/35_mongo_turismo.py`

| Campo | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `_id` | string | sì | Nome dell'unita' come lo scrive il report NPS (nome attuale per quelle rinominate, es. Indiana Dunes NP, prima Indiana Dunes NL), o nome della zona |
| `paese` | string | sì | Paese della zona (per i parchi NPS: USA) |
| `nota_per_lucciole` | bool | sì | Vero per le zone dell'elenco compilato a mano, con una fonte che documenta la presenza di lucciole |
| `codice_nps` | string |  | Codice di quattro lettere dell'unita' nei confini NPS (es. GRSM); due codici uniti da + per le unita' doppie (es. CRMO+CRMP) |
| `tipo_unita` | object |  | Tipo di unita' NPS, dalla sigla in fondo al nome |
| `tipo_unita.sigla` | uno tra: NP, NP & PRES, NPRES, NM, NM & PRES, NM & HS, NHP, NHP & PRES, NHP & EPRES, NHS, IHS, EHP, NMEM, MEM, MEM PKWY, PKWY, NB, NBP, NMP, NL, NS, NR, NRA, NRRA, NRR, NSR, S&RR, W&SR, WR, NRES, NST | sì | Sigla NPS (es. NP, NHS, PKWY) |
| `tipo_unita.nome` | string | sì | Sigla per esteso (es. National Historic Site) |
| `tipo_unita.categoria` | uno tra: naturale, storico, lineare, misto | sì | Per filtrare l'analisi: naturale (parchi, coste, fiumi, aree ricreative), storico (siti storici, memoriali, campi di battaglia), lineare (strade e sentieri), misto (tipo che comprende entrambi, es. National Monument) |
| `posizione` | object |  | Punto della zona in GeoJSON: coordinates = [longitudine, latitudine], gradi WGS84 |
| `posizione.type` | uno tra: Point | sì | Tipo di geometria GeoJSON: sempre Point |
| `posizione.coordinates` | array | sì | [longitudine, latitudine] in gradi decimali (WGS84) |
| `confine` | object |  | Confine semplificato in GeoJSON (circa 100 m per le unita' NPS, 1 km per le regioni; script 15), con indice 2dsphere: serve a dire in quale zona cade un punto ($geoIntersects) o quali osservazioni stanno dentro una zona ($geoWithin). Assente se MongoDB non ha accettato la geometria |
| `confine.type` | uno tra: Polygon, MultiPolygon | sì | Tipo di geometria GeoJSON |
| `confine.coordinates` | array | sì | Anelli di [longitudine, latitudine] in gradi WGS84 |
| `area_km2` | double |  | Superficie del confine in km2 (EPSG:6933) |
| `celle` | array |  | Esagoni H3 coperti dal confine (script 15), con la quota di superficie in ciascuno; i pesi sommano a 1. Visite o notti attribuite a una cella = valore annuale x peso |
| `celle[].h3` | string | sì | Esagono H3 di risoluzione 5 (circa 250 km2) |
| `celle[].h3_r3` | string | sì | Esagono H3 di risoluzione 3 che contiene h3 (circa 12.400 km2) |
| `celle[].peso` | double | sì | Quota della superficie della zona in questa cella (celle sotto lo 0,1% scartate e pesi ridistribuiti) |
| `celle_origine` | uno tra: confine, posizione |  | confine: celle dal confine (NPS o NUTS); posizione: una sola cella, quella del punto della zona (zone con lucciole senza confine NPS) |
| `cella_h3` | string |  | Esagono H3 di risoluzione 5 che contiene il punto della zona |
| `pixel` | string |  | Codice del pixel Black Marble che contiene il punto (non sempre presente nella collezione pixel) |
| `lucciole` | object |  | Fonte che documenta le lucciole nella zona (obbligatoria se nota_per_lucciole) |
| `lucciole.fonte` | string | sì | Ente o pubblicazione |
| `lucciole.url_fonte` | string | sì | Indirizzo della pagina della fonte |
| `visite` | array |  | Visite ricreative annuali (NPS Annual Park Ranking Report), 2012-2023 |
| `visite[].anno` | int | sì | Anno delle visite |
| `visite[].visite` | int o long | sì | Visite ricreative registrate nell'anno |
| `visite[].posizione_classifica` | int |  | Posizione del parco nella classifica NPS dell'anno per numero di visite |

Controllo aggiuntivo con `$expr` (rapporti tra campi diversi dello stesso documento): vedi lo script.

## `regioni_turismo`

Regioni NUTS 2 con le notti nelle strutture ricettive (Eurostat tour_occ_nin2)

Script: `scripts/35_mongo_turismo.py`

| Campo | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `_id` | string | sì | Codice NUTS 2 della regione (le prime due lettere sono il paese, codici Eurostat: EL per la Grecia) |
| `paese` | string | sì | Codice Eurostat del paese |
| `nome` | string |  | Nome della regione (GISCO, in caratteri latini) |
| `versione_nuts` | uno tra: 2010, 2013, 2016, 2021, 2024 |  | Versione NUTS del confine usato per le celle: la piu' recente che contiene il codice. I codici vecchi (es. le regioni francesi prima del 2016) hanno le notti solo degli anni in cui Eurostat le dava con loro |
| `posizione` | object |  | Punto della zona in GeoJSON: coordinates = [longitudine, latitudine], gradi WGS84 |
| `posizione.type` | uno tra: Point | sì | Tipo di geometria GeoJSON: sempre Point |
| `posizione.coordinates` | array | sì | [longitudine, latitudine] in gradi decimali (WGS84) |
| `confine` | object |  | Confine semplificato in GeoJSON (circa 100 m per le unita' NPS, 1 km per le regioni; script 15), con indice 2dsphere: serve a dire in quale zona cade un punto ($geoIntersects) o quali osservazioni stanno dentro una zona ($geoWithin). Assente se MongoDB non ha accettato la geometria |
| `confine.type` | uno tra: Polygon, MultiPolygon | sì | Tipo di geometria GeoJSON |
| `confine.coordinates` | array | sì | Anelli di [longitudine, latitudine] in gradi WGS84 |
| `area_km2` | double |  | Superficie del confine in km2 (EPSG:6933) |
| `celle` | array |  | Esagoni H3 coperti dal confine (script 15), con la quota di superficie in ciascuno; i pesi sommano a 1. Visite o notti attribuite a una cella = valore annuale x peso |
| `celle[].h3` | string | sì | Esagono H3 di risoluzione 5 (circa 250 km2) |
| `celle[].h3_r3` | string | sì | Esagono H3 di risoluzione 3 che contiene h3 (circa 12.400 km2) |
| `celle[].peso` | double | sì | Quota della superficie della zona in questa cella (celle sotto lo 0,1% scartate e pesi ridistribuiti) |
| `celle_origine` | uno tra: confine, posizione |  | confine: celle dal confine (NPS o NUTS); posizione: una sola cella, quella del punto della zona (zone con lucciole senza confine NPS) |
| `notti` | array | sì | Notti trascorse in tutte le strutture ricettive (hotel, case vacanza, campeggi) da residenti e non residenti, per anno, 2012-2023 |
| `notti[].anno` | int | sì | Anno delle notti |
| `notti[].notti` | int o long |  | Numero di notti; assente se il valore manca (mai zero al posto di un dato mancante) |
| `notti[].codice` | string |  | Nota di Eurostat sul valore (OBS_FLAG): e stimato, u poco affidabile, b interruzione della serie, c riservato |

Controllo aggiuntivo con `$expr` (rapporti tra campi diversi dello stesso documento): vedi lo script.

## `sforzo_insetti`

Sforzo di osservazione sugli insetti per esagono H3 (denominatore di M2, cubo GBIF)

Script: `scripts/36_mongo_sforzo.py`

| Campo | Tipo | Obbligatorio | Descrizione |
|---|---|---|---|
| `_id` | string | sì | Esagono H3 di risoluzione 5 (circa 250 km2): lo stesso codice di cella_h3 nelle altre collezioni |
| `cella_h3_r3` | string | sì | Esagono madre di risoluzione 3 (circa 12.000 km2) |
| `anni` | array | sì | Un elemento per ogni anno 2012-2023 con osservazioni di insetti nell'esagono |
| `anni[].anno` | int | sì | Anno |
| `anni[].osservazioni` | int o long | sì | Osservazioni di insetti (classe Insecta) con incertezza fino a 10 km (D15) |
| `anni[].quadrati_1km` | int | sì | Quadrati MGRS da 1 km con osservazioni: dice quanto e' diffuso lo sforzo |
| `totale` | object | sì | Totali del periodo, calcolati una volta (pattern computed) |
| `totale.osservazioni` | int o long | sì | Osservazioni di insetti nel 2012-2023 |
| `totale.anni_con_dati` | int | sì | Anni con almeno un'osservazione |
