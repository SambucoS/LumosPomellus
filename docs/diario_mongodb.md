# Diario: MongoDB

Registro delle attività sul database a documenti, per la relazione finale (capitoli 5, 8, 11).
Ogni voce: cosa si è fatto, perché, con quali numeri, cosa resta aperto.

---

## 03/11/2026 — Ambiente di lavoro

- **Configurazione:** MongoDB Community Server **9.0.4** sul PC, in configurazione **standalone**
  (un solo processo `mongod`, senza replica né sharding), su `localhost:27017`. È la configurazione
  di sviluppo e test; replica set e sharding verranno provati più avanti (fase F6, esperimenti E2–E4).
- **Strumenti:** MongoDB Compass come interfaccia grafica e shell (mongosh integrata); Python 3.14 con
  `pymongo` 4.19 per gli script di caricamento.
- **Verifiche:** `db.getMongo()` → localhost; `db.version()` → 9.0.4; `db.hello().setName` → assente
  (quindi standalone).
- **Database:** `lucciole`.
- **Inconveniente risolto:** `ModuleNotFoundError: pymongo` dal pulsante di esecuzione di VS Code, che usava un
  interprete diverso da quello del terminale. Soluzione: `python -m pip install` e selezione
  dell'interprete in VS Code (*Python: Select Interpreter*).

## 03/11/2026 — Collezione `sostanze`

- **Script:** `scripts/30_mongo_sostanze.py` (opzione `--prova` per vedere i documenti senza scrivere).
- **Fonti:** `processed/waterbase/sostanze_eea.csv` (elenco EEA, 302 pesticidi) e
  `processed/wqp/sostanze_wqp.csv` (abbinamento dei nomi del Water Quality Portal).
- **Un documento = una sostanza.** 302 documenti.
- **Scelte di modello:**
  - `_id` = codice EEA (`CAS_…`), chiave naturale e univoca, al posto di un ObjectId: le misure lo useranno come
    riferimento (referencing);
  - `usi` e `nomi_usa` sono array (più usi, più nomi negli USA);
  - `ue` (approvazione) ed `eqs` (soglie) sono sotto-documenti, letti sempre insieme alla sostanza (embedding);
  - un valore sconosciuto **non si scrive**: niente `null` e niente zero. 135 sostanze non hanno il campo `eqs`;
    si interrogano con `$exists`;
  - validazione `$jsonSchema` con `bsonType` (`string`, `double`, `date`, `bool`), `enum` per la classe,
    `pattern` per il codice; `validationLevel: strict`, `validationAction: error`;
  - indici: `nome` e `nomi_usa`; quello su un array è un indice *multikey*.
- **Trattamenti:** il refuso "Herbicicde" nell'allegato EEA è stato corretto; alcune date con l'ora sono state
  ridotte alla data; ogni sostanza ha una classe principale (insetticida 110, erbicida 107, fungicida 60,
  metabolita 22, altre 3).
- **Verifica prima del carico:** tutti i 302 documenti rispettano lo schema.
- **Primo risultato:** 188 sostanze hanno almeno un nome nel Water Quality Portal; **115 sono vietate nell'UE ma
  misurate nelle acque USA** (per esempio l'atrazina, vietata in UE dal 2007).
- **Query di prova:** `countDocuments`; `find` con filtro, proiezione, `sort` e `limit` sulle soglie;
  ricerca in un array (`usi: "Acaricide"`); `$exists`; primo `$group` per classe; inserimento non valido
  rifiutato dalla validazione.
- **Esito sul PC (04/11):**
  - `countDocuments({classe: "insetticida"})` → 110;
  - **insetticidi con la soglia più bassa:** eptacloro (2e-7 µg/L), deltametrina (3,1e-6 µg/L)…;
  - **ricerca nell'array `usi`:** restituisce anche le sostanze con più usi (azinfos-metile: insetticida, acaricida,
    molluschicida);
  - **`$group` per classe:** 110 / 107 / 60 / 22 / 1 / 1 / 1;
  - **inserimento `{_id: "prova", nome: 123}`:** rifiutato con `Document failed validation`.
  - **sostanze vietate nell'UE e misurate negli USA:** `countDocuments({"ue.approvata": false, nomi_usa: {$exists: true}})` → 115.
- **Osservazioni utili per la relazione:**
  - **comandi scritti insieme nella shell:** mongosh mostra solo il risultato dell'ultimo; i conteggi vanno
    eseguiti uno alla volta;
  - **proiezione su un campo annidato assente** (`"ue.fino_a": 1` su una sostanza senza data): MongoDB restituisce
    il sotto-documento vuoto (`ue: {}`). Non è un errore: segnala che la sostanza è vietata ma la data di fine
    approvazione non è nota;
  - **dettaglio dell'errore di validazione:** espandendo il messaggio (`errInfo`) si vede quale regola dello schema
    è violata (qui `nome` non è una stringa).

## 04/11/2026 — Collezione `stazioni`

- **Script:** `scripts/31_mongo_stazioni.py` (opzione `--prova`).
- **Fonti:** stazioni e misure di Waterbase e del Water Quality Portal (`processed/…/stazioni.parquet`,
  `processed/…/misure_pesticidi.parquet`).
- **Un documento = una stazione con almeno una misura di pesticidi.** 110.345 documenti nella versione
  corretta (Waterbase 31.432, WQP 78.913); la prima versione ne aveva 110.829 (vedi "Correzione" sotto).
- **Controlli sui dati prima del modello:**
  - **Codici Waterbase in due schemi:** 35.449 righe ma 34.772 codici. Waterbase usa due schemi di codici
    (`euMonitoringSiteCode`, `eionetMonitoringSiteCode`) e alcuni codici compaiono in entrambi;
  - **Coordinate Waterbase:** 112 stazioni sono nei territori francesi d'oltremare o comunque fuori
    dall'Europa; 6.666 non hanno coordinate pubbliche, quasi tutte classificate come riservate;
  - **Coordinate WQP:** 26 sono impossibili (0,0 oppure longitudine positiva); 8.181 hanno datum sconosciuto;
    370 stazioni sono in Alaska e 259 alle Hawaii (perimetro da decidere: proposta di tenere solo gli USA contigui);
  - **Categoria d'acqua:** ogni stazione Waterbase ha una sola categoria nelle misure (tranne un caso), che viene
    usata perché la tabella delle stazioni non la riporta.
- **Scelte di modello:**
  - **documenti eterogenei nella stessa collezione:** campi comuni (`fonte`, `area`, `paese`, `codice`,
    `categoria_acqua`, `posizione`, `misure`) più quelli propri della fonte (`corpo_idrico` per Waterbase;
    `amministrativo` con stato, contea e bacino, `coordinate`, `organizzazione` per WQP). È l'assenza di schema
    fisso, controllata dalla validazione solo sui campi comuni;
  - **`_id`** leggibile: `WB:<codice>`, `WQP:<codice>`; per Waterbase l'array `schemi_codice` dice in quali
    schemi compare la stazione;
  - **`posizione`** in GeoJSON (`{type: "Point", coordinates: [lon, lat]}`, longitudine prima) con indice
    **2dsphere**; il campo manca se le coordinate non ci sono o non sono valide (l'indice 2dsphere ignora quei
    documenti);
  - **nessuna stazione scartata:** i casi dubbi sono segnalati da `nel_perimetro`, `riservata` e dall'array
    `problemi`, e si escludono nelle query. La decisione resta reversibile senza ricaricare;
  - **riepilogo `misure`** (numero, primo e ultimo anno, numero di sostanze) calcolato al caricamento
    (pattern *computed*), per non rileggere milioni di misure a ogni query;
  - **`contea_fips`** conservato per collegare in seguito le stazioni USA alle stime d'uso per contea;
  - **indici:** 2dsphere su `posizione`; composto `{area, paese, categoria_acqua}`; `corpo_idrico.codice` (servirà per
    l'idea "lungo il fiume").
- **Verifica prima del carico (prima versione):** tutti i 110.829 documenti rispettano lo schema; nessun `_id`
  duplicato; 104.137 con posizione.
- **Esito delle query sul PC (prima versione):**
  - `countDocuments({posizione: {$exists: true}})` → 104.137;
  - **fiumi italiani con più sostanze misurate:** Fiume Ippari, foce (171) e Fiume Irminio (168), entrambi nella
    Sicilia sud-orientale;
  - **`$near` entro 20 km da Bologna:** funziona grazie all'indice 2dsphere, ma la stazione "IT08BOH3-00 - BOLOGNA"
    compare **due volte** (vedi sotto);
  - **stazioni senza coordinate per paese** (`$match` su un array + `$group`): FR 1.747, IT 1.557, HU 860, SK 634,
    IE 336…;
  - **stazioni USA nel perimetro e con coordinate valide:** 78.258, cioè 78.913 meno 629 in Alaska e Hawaii e
    meno 26 con coordinate impossibili. La condizione `problemi: {$ne: "coordinate_non_valide"}` è superflua,
    perché `nel_perimetro` esclude già quei casi: lo stesso risultato si ottiene con un filtro solo.
- **Correzione (04/11), nata dalla query geografica.** Il doppione di Bologna ha portato a un controllo sui
  dati. 484 codici Waterbase hanno misure in entrambi gli schemi, e risultano essere la stessa stazione:
  - **stesso codice e stesso nome;**
  - **stessa posizione:** sulle 389 coppie con coordinate in entrambi gli schemi, 289 coincidono, 95 distano meno
    di 1 km e 5 tra 1 e 7 km;
  - **nessun anno di misura in comune** tra i due schemi: lo schema "eionet" arriva al 2021-2023, "eu" parte dal
    2000-2024. La stazione ha semplicemente cambiato schema di trasmissione;
  - **nessuna misura ripetuta:** zero righe identiche tra i due schemi, quindi nessun doppio conteggio.

  Tenerle separate avrebbe spezzato in due la serie storica di quelle stazioni (438 su 484 sono italiane).
  **Soluzione:** un documento per codice, con l'anagrafica dello schema "eu" (o "eionet" se la prima manca o
  non ha coordinate) e i due schemi in `schemi_codice`.
- **Verifica della versione corretta:** 110.345 documenti, tutti conformi allo schema, nessun `_id` duplicato;
  103.751 con posizione, 109.578 nel perimetro; 6.568 Waterbase senza coordinate. Bologna: un documento
  (`WB:IT08BOH3-00`, schemi eionet ed eu, 255 misure 2017–2023, 88 sostanze).
- **Esito sul PC dopo il nuovo caricamento:** `countDocuments({schemi_codice: {$size: 2}})` → 484 (operatore
  `$size` sugli array); `countDocuments({fonte: "Waterbase"})` → 31.432; nessun doppione nella query su Bologna.

## 04/11/2026 — Collezione `misure_annuali`

- **Script:** `scripts/32_mongo_misure_annuali.py` (opzioni `--prova`, `--da`, `--a`; predefinito 2012–2023).
  Va eseguito dopo 30 e 31: copia campi da `stazioni` e usa le soglie EQS dell'elenco EEA.
- **Un documento = una stazione in un anno.** Contiene l'elenco delle sostanze misurate, ciascuna con campioni,
  rilevamenti, frequenza, media, massimo, limite di quantificazione mediano e superamenti delle soglie.
  Per il 2012–2023 sono circa 167.000 documenti (Waterbase ~109.000, WQP ~57.600) al posto di ~57 milioni di misure.
- **Perché non un documento per misura:** le query del progetto ragionano per stazione e anno; 57 milioni di documenti
  peserebbero molto di più, senza dare risposte migliori. È il pattern **bucket**.
- **Perché non tutto dentro `stazioni`:** una stazione arriva a oltre 2.600 combinazioni sostanza-anno. Sarebbe un
  array che cresce senza limite, il caso in cui gli appunti consigliano il **referencing**. L'array per stazione e anno
  è invece limitato: al massimo 248 sostanze nei dati di prova, circa 360 in teoria.
- **Riferimenti:** `stazione_id` → `stazioni._id`; `sostanze[].id` → `sostanze._id` (codice EEA). Le sostanze del WQP
  fuori dall'elenco EEA non hanno `id` ma `nome`: altro esempio di sotto-documenti con campi diversi.
- **Extended reference:** `fonte`, `area`, `paese`, `categoria_acqua`, `nel_perimetro`, `posizione` sono copiati dalla
  stazione, per filtrare senza `$lookup`. Il prezzo è la ridondanza: se cambia la stazione, va ricaricata anche questa
  collezione.
- **Regole di calcolo** (le stesse dell'indicatore EEA):
  - **rilevata:** quantificata sopra il limite (Waterbase) o segnalata come rilevata (WQP, tracce comprese);
  - **media:** i valori sotto il limite di quantificazione valgono LOQ/2, mai zero;
  - **superamenti_mac:** campioni sopra la concentrazione massima ammissibile;
  - **supera_eqs_media:** media annua sopra la soglia AA-EQS, solo se la sostanza è stata rilevata almeno una volta;
    `loq_mediano_ug_l` serve a riconoscere i casi in cui il limite del laboratorio è troppo alto per giudicare;
  - **misure escluse:** quelle segnalate come anomale dall'EEA (125.819) e i campioni WQP senza né valore né limite.
    Si usano solo le misure singole di Waterbase; le medie annuali trasmesse a parte restano fuori (decisione aperta 3).
- **Validazione:** `$jsonSchema` anche sugli elementi dell'array (`items`), con intervalli (`freq` tra 0 e 1, valori ≥ 0).
- **Indici:** univoco su `{stazione_id, anno}`; `{area, anno}`; multikey `{"sostanze.id", anno}` per cercare una
  sostanza; 2dsphere su `posizione`.
- **Problemi incontrati nella preparazione:**
  1. **Filtro sulle anomalie:** il campo `anomalo_eea` è vuoto per la maggior parte delle misure, e la condizione
     `not anomalo_eea` le escludeva quasi tutte (vuoto ≠ falso). Corretto con `coalesce(anomalo_eea, false)`.
  2. **Memoria:** far costruire a DuckDB direttamente gli array annidati richiedeva troppa memoria. Soluzione:
     DuckDB produce righe piatte (stazione, anno, sostanza) ordinate, Python compone i documenti, un anno alla volta.
  3. **File temporanei:** in una prova DuckDB ha lasciato file temporanei nella cartella `scripts/`, spostati in
     `_da_eliminare/`. Ora lo script li manda nella cartella temporanea di sistema.
  4. **Valori negativi e nulli, scoperti dalla validazione.** Al primo caricamento sul PC MongoDB ha rifiutato
     un documento (`WQP:CEDEN-ASBS-TRI000_ORW:2012`) con l'errore `Document failed validation`: in `errInfo`, la
     regola `minimum: 0` violata da `media_ug_l: -0.0012`. Il controllo sui dati ha mostrato due problemi, sfuggiti
     alla pulizia (script 09):
     - **222.961 misure WQP con valore negativo**, da 312 stazioni di tre organizzazioni (SRA 104.647,
       INSTOR 100.825, CEDEN 17.489), anni 1990–2018. In quei database un valore negativo significa "non rilevato,
       sotto questo limite" (es. -0.01 = "< 0,01"), ma le misure risultavano *rilevate*;
     - **438.064 misure WQP "rilevate" con valore 0**, e 9.453 in Waterbase non segnate come sotto il limite: una
       concentrazione rilevata non può essere zero.

     Insieme valgono circa il 20% dei rilevamenti USA: senza correzione la frequenza di rilevamento sarebbe stata
     gonfiata. **Regola adottata:** un valore ≤ 0 è un non rilevamento; il suo limite è il limite dichiarato o, se
     manca, il valore assoluto. Il caricamento è stato interrotto senza conseguenze: lo script ricrea la
     collezione da capo. **È l'esempio più chiaro di validazione dello schema come controllo di qualità dei dati,
     da mostrare nella relazione.**
- **Verifica prima del carico (anni 2019–2020, MongoDB simulato):** 29.274 documenti, tutti conformi allo schema,
  nessun `_id` doppio, nessuna sostanza ripetuta nello stesso documento; dimensione media circa 9 KB; ~6 secondi
  per anno. 4.100 stazioni-anno hanno almeno un superamento della MAC, 6.800 almeno una sostanza sopra la AA-EQS.
- **Verifica della versione corretta (2012–2023 intero, MongoDB simulato):** 165.860 documenti (Waterbase
  109.238, WQP 56.622), tutti conformi allo schema, `_id` tutti univoci; 10.060.281 sotto-documenti sostanza-anno,
  2.965.801 campioni con rilevamento; circa 2 minuti senza i tempi di scrittura in MongoDB.
- **Esito sul PC (04/11), dopo la correzione:**
  - **`$group` su due campi (area, anno):** stazioni-anno in Europa 8.275 nel 2012, 5.852 nel 2013, 6.056 nel 2014…
    Il numero di stazioni cambia molto da un anno all'altro: per i confronti si usano frequenze e quote, mai
    conteggi assoluti;
  - **`$elemMatch` contro condizioni separate**, sull'imidacloprid:
    - `{sostanze: {$elemMatch: {id: "CAS_138261-41-3", rilevate: {$gt: 0}}}}` → **14.028**;
    - `{"sostanze.id": "CAS_138261-41-3", "sostanze.rilevate": {$gt: 0}}` → **47.459**.

    Senza `$elemMatch` le due condizioni possono essere soddisfatte da elementi diversi dello stesso array: conta
    ogni stazione-anno in cui l'imidacloprid è stato cercato e *qualunque* sostanza è stata rilevata. Il risultato
    è più di tre volte quello corretto. È l'errore tipico delle query sugli array di sotto-documenti;
  - **`$unwind` + `$group` con `$cond`:** imidacloprid in Europa, stazioni nel perimetro: nel 2012 cercato in 261
    stazioni, rilevato in 125, sopra la soglia di media annua (AA-EQS 0,0083 µg/L) in 82; nel 2013 cercato in 2.486,
    rilevato in 173, sopra soglia in 128. Il monitoraggio cresce di quasi dieci volte in un anno: un altro motivo per
    usare le frequenze;
  - **`explain()`:** il piano vincente è `IXSCAN` sull'indice `sostanze.id_1_anno_1` (`isMultiKey: true`) seguito
    da `FETCH`. MongoDB usa l'indice multikey invece di leggere tutta la collezione (`COLLSCAN`).
- **Cautela emersa:** la soglia AA-EQS dell'imidacloprid (0,0083 µg/L) è molto bassa. Se il limite di
  quantificazione del laboratorio è più alto, LOQ/2 può superare la soglia anche quando la sostanza non c'è.
  Per questo `supera_eqs_media` vale solo se la sostanza è stata rilevata almeno una volta; il campo
  `loq_mediano_ug_l` permette di misurare quanti casi sono dubbi (query in preparazione).
- **Limiti di laboratorio e soglia (imidacloprid):** il limite di quantificazione mediano supera la soglia
  AA-EQS in **13.633 stazioni-anno su 19.313 negli USA (71%)** e in **35.593 su 50.831 in Europa (70%)**. In sette
  casi su dieci il laboratorio non può dire se la soglia è rispettata: i superamenti dell'imidacloprid vanno
  presentati solo per i casi con limite sotto soglia, e la frequenza di rilevamento dipende dalla sensibilità
  dei laboratori (un limite più basso trova più spesso la sostanza). Vale per tutti i confronti tra continenti.
- **`$lookup` dopo `$limit`:** classifica delle sostanze più rilevate nel 2018–2023 (almeno 1.000 campioni),
  con nome e classe presi da `sostanze`. Europa: AMPA (metabolita del glifosato) 39,8%, desetilatrazina
  (metabolita dell'atrazina) 28,9%…
- **Seconda anomalia, scoperta dalla classifica USA:** al primo posto c'erano il fluazifop-P-butile al 100% e il
  carbofenotion (insetticida ormai fuori uso) al 94,8%, risultati non plausibili. Il controllo ha mostrato che:
  - **il Florida** (agenzia ambientale statale, 21FL…) riporta un valore per ogni campione: quando la sostanza
    non c'è scrive il limite strumentale e mette il codice `**U**` (undetected) nel campo dei commenti, che la
    pulizia (script 09) non leggeva; il valore riportato è sotto il limite di quantificazione nel 92% dei casi
    (406.991 su 442.498 nel 2020–2025);
  - **nel complesso**, dei campioni USA segnati come rilevati solo 812.897 erano quantificati almeno al limite del
    laboratorio; 765.256 avevano un valore sotto il limite, 660.782 un valore ≤ 0 (corretti prima), 500.390 un
    valore senza limite dichiarato, 458.815 nessun valore (presenza segnalata ma non quantificata);
  - **l'Oregon**, sospetto per una frequenza di rilevamento apparente del 100%, è invece corretto: scrive i non
    rilevati come testo ("<4.35"), che la pulizia trattava già come sotto il limite. L'apparente 100% veniva da
    una media calcolata ignorando i valori vuoti del flag.
- **Definizione armonizzata (04/11):** *rilevata* = **quantificata**, cioè valore > 0, non segnato sotto il limite,
  e almeno pari al limite del laboratorio quando il limite è noto. È la stessa definizione per Europa e USA (in
  Waterbase cambia appena 438 misure su 1,87 milioni). I campioni USA segnalati come presenti ma non quantificati
  non spariscono: sono contati nel campo `tracce` (673.732 in tutto), utile per un'analisi di sensibilità.
  Va riportata nella relazione: con una definizione più larga gli USA avrebbero frequenze più alte per ragioni
  di codifica, non ambientali.
- **Verifica dopo la correzione (MongoDB simulato):** 165.860 documenti, tutti conformi allo schema; rilevamenti
  Europa 1.704.524, USA 586.971 (prima della correzione circa 1,9 milioni). Classifica 2018–2023 (almeno 1.000 campioni):
  - **Europa:** AMPA 39,8%, desetilatrazina 28,9%, metolachlor 24,1%, glifosato 23,8%, diflufenican 20,2%,
    atrazina 18,8%…
  - **USA:** 2,6-diclorobenzammide 49,4%, atrazina 43,5%, metolachlor 42,2%, AMPA 39,9%, glifosato 36,0%, 2,4-D 29,9%,
    desetilatrazina 29,2%, imidacloprid 27,8%, captan 27,3%, dicofol 25,5%.

  L'atrazina, vietata in UE dal 2004–2007, è ancora rilevata nel 18,8% dei campioni europei (falde) contro il
  43,5% negli USA, dove è in uso. Captan e dicofol negli USA restano da verificare (dicofol non è più registrato
  negli USA dal 2013).
- **Esito sul PC dopo la ricarica:** classifica USA identica a quella della prova (2,6-diclorobenzammide 49,4%,
  atrazina 43,5%, metolachlor 42,2%…).
- **Terza anomalia: captan e dicofol (04/11).** I rilevamenti di entrambi venivano da una sola agenzia, il
  Dipartimento dell'agricoltura dello stato di Washington (WSDANRAS). Quell'agenzia scrive come valore il limite
  di laboratorio e mette il codice `U` (o `J;U`) nel campo `MeasureQualifierCode`, che la pulizia non estraeva:
  90.208 delle sue 106.953 "rilevazioni" dal 2018 avevano un valore identico al limite. Qui non bastava
  correggere il caricamento, perché l'informazione mancava nei file puliti.
- **Correzione della pulizia (script 09).** Ora riconosce tutti i modi trovati per scrivere "non rilevato":
  - **testo nel campo condizione** ("Not Detected", …), già gestito;
  - **valore come testo con "<"** (Oregon, "<4.35"), già gestito;
  - **codice `U`, `UJ`, `ND` o `<`** nel qualificatore (Washington) o **`**U**`** all'inizio dei commenti (Florida), nuovo;
  - **valore zero o negativo** (SRA, INSTOR, CEDEN), nuovo.

  In tutti questi casi la misura è segnata sotto il limite e non rilevata, il valore resta vuoto e il limite va in
  `loq_ug_l`. La nuova colonna `qualificatore` conserva il codice originale, e il report conta i non rilevati
  riconosciuti dalla codifica.
- **Prova della pulizia corretta** su 4 file (Florida, Washington e Oregon 2020–2025, California 2010–2019):
  - 1.568.532 misure; 552.131 non rilevati riconosciuti dal codice U e 30.640 dal valore ≤ 0;
  - captan nello stato di Washington: dal 61% allo 0% di rilevamenti; dicofol: dal 62% allo 0,4%;
  - frequenze di rilevamento 2018+ per agenzia ora plausibili (Oregon 2,4%, Washington 10,9%, Florida 18–23%,
    dove la regola "quantificata" dello script 32 toglie poi i valori sotto il limite pratico).
- **Lezione per la relazione:** un portale che aggrega centinaia di agenzie non ha una sola convenzione per
  "non rilevato". Le tre anomalie sono state scoperte dalla validazione dello schema e da risultati implausibili
  delle query, non dalla pulizia iniziale: anche MongoDB ha fatto da strumento di controllo della qualità.
- **Pulizia 09 rieseguita sul PC (04/11):** le misure finali restano 19.666.799 (nessuna riga persa o aggiunta);
  cambia solo la loro classificazione:

  | | Prima | Dopo |
  |---|---|---|
  | Sotto il limite di quantificazione | 16.910.647 | 18.059.709 |
  | Con sostanza rilevata | 3.198.140 | 2.038.689 |
  | Non rilevati riconosciuti dal codice U (qualificatore o commenti) | — | 2.118.445 |
  | Non rilevati riconosciuti da un valore ≤ 0 | — | 661.025 |

  Oltre un terzo dei "rilevamenti" USA della prima pulizia (1,16 milioni) era in realtà un non rilevamento.
- **Ricaricamento completo dopo la pulizia corretta (04/11):** 30, 31 e 32 rieseguiti sul PC. Classifica USA
  2018–2023 (almeno 1.000 campioni; i primi due verificati sul PC, il resto con lo stesso calcolo in prova):
  2,6-diclorobenzammide 47,4%, atrazina 43,0%, metolachlor 41,6%, AMPA 39,9%, glifosato 36,0%, 2,4-D 29,3%,
  desetilatrazina 27,9%, imidacloprid 26,7%, desisopropilatrazina 23,6%, diuron 21,0%. **Captan e dicofol: 0%**
  (2.593 e 3.610 campioni). In entrambi i continenti in cima ci sono erbicidi e i loro metaboliti (glifosato/AMPA,
  atrazina e derivati, metolachlor); l'unico insetticida tra i primi dieci negli USA è l'imidacloprid.

## 04/11/2026 — Decisioni e manutenzione

- **Perimetro USA:** solo i 48 stati contigui e il Distretto di Columbia (decisione D4 in `docs/decisioni_aperte.md`).
  In `stazioni` era già pronto il campo `nel_perimetro`, quindi non serve ricaricare nulla.
- **Pulizia della cartella:** eliminata `_da_eliminare/` (file temporanei di DuckDB lasciati da una prova).
- **GitHub:** script 09 (corretto), 30, 31, 32, il diario e le decisioni caricati sul ramo `ordine-nuovo`.
- **Schemi e query salvati come file** (cartella `mongodb/`): gli schemi `$jsonSchema` delle tre collezioni
  esportati in JSON (`mongodb/schemi/`); le query eseguite finora in tre script mongosh commentati
  (`mongodb/query/01_sostanze.mongodb.js` S1–S6, `02_stazioni.mongodb.js` T1–T6, `03_misure_annuali.mongodb.js` M1–M6), ciascuna con domanda,
  concetti del corso e risultato ottenuto; un README con le tabelle dei campi di ogni collezione.
  Le query di `misure_annuali` sugli USA segnate con (*) vanno rieseguite: sono state ottenute prima della
  correzione della pulizia del Water Quality Portal.

- **Analisi delle chiavi nei report di pulizia:** sezione "Chiavi dei dati" aggiunta ai report di Waterbase e del
  WQP. La generano gli script 05 e 09, quindi resta anche se si rieseguono; per non rielaborare tutto, questa volta
  i report sono stati aggiornati con le stesse funzioni degli script.
  - **Waterbase:** misure con chiave artificiale EEA univoca; stazioni con chiave composta (codice, schema).
  - **WQP:** misure senza chiave propria e con la sostanza indicata per nome. Su tutto il dataset la chiave naturale
    (campione, sostanza) si ripete per 840.883 righe (4,3%), di cui circa 216.700 righe in eccesso sono duplicati
    identici: questione aperta 10, poi decisa come D5 (vedi sotto).

- **Decisione D5 applicata (duplicati WQP).**
  - **Script 09:** tiene una sola copia delle analisi identiche. Su un campione di 4 file (Florida, Washington,
    Oregon, California) toglie 691 righe su 1.568.532; sull'intero dataset se ne attendono circa 216.700.
  - **Script 32:** per gli USA conta per campione (`ActivityIdentifier`) e non per riga. Un campione è rilevato
    se almeno una sua analisi ha quantificato la sostanza.
  - **Prova sul 2018–2023 (MongoDB simulato, prima di rieseguire la pulizia):** 88.173 documenti, tutti
    conformi allo schema. La classifica USA resta praticamente uguale (atrazina 43,2%, metolachlor 41,6%,
    imidacloprid 26,7%…). Nel 2012–2023 i campioni WQP sono 9.558.348 contro 9.638.951 righe (−0,8%).
  - **Ordine di esecuzione:** 09 → 31 → 32. Va rieseguito anche 31, perché il riepilogo delle misure di ogni
    stazione conta le righe.
- **Pulizia 09 rieseguita con D5 (04/11):** rimosse **281.862** copie identiche della stessa analisi (più delle
  ~216.700 stimate: la stima contava solo i gruppi fatti interamente di copie, la pulizia toglie le copie anche
  nei gruppi che contengono pure analisi diverse). Misure finali 19.384.937 (erano 19.666.799); rilevate
  2.027.047. Le combinazioni (campione, sostanza) ripetute scendono da 840.883 a 500.756 righe (2,6%):
  restano le analisi diverse dello stesso campione, che il caricamento 32 conta per campione.
- **File delle query rinominati** in `.mongodb.js` (es. `01_sostanze.mongodb.js`): così l'estensione *MongoDB for
  VS Code* li apre come playground eseguibili. Ogni file comincia con `db = db.getSiblingDB("lucciole")` e
  funziona allo stesso modo da VS Code, con `mongosh` e nella shell di Compass.
- **Caricamenti 31 e 32 rieseguiti con D5, e `03_misure_annuali.mongodb.js` eseguito per intero da VS Code
  (04/11).** Risultati definitivi:
  - **M1:** stazioni-anno in Europa da 5.852 (2013) a 11.742 (2019); negli USA da 3.212 (2020) a 6.199 (2012);
  - **M2:** imidacloprid con `$elemMatch` **11.406**, senza **46.122** (prima delle correzioni 14.028 e 47.459):
    senza `$elemMatch` la risposta sbagliata è quattro volte quella giusta;
  - **M3:** quota di stazioni con almeno un rilevamento di imidacloprid in un anno: Europa tra il 5% e il 27%
    (picco nel 2019: 1.918 su 7.185), USA tra l'11% e il 37% (2018: 516 su 1.396). Negli USA quasi tutte le
    stazioni con rilevamento superano la soglia di media annua. Il dato va letto con M5: il limite dei laboratori
    è spesso sopra la soglia, e le reti di monitoraggio dei due continenti sono progettate diversamente;
  - **M4:** `IXSCAN` sull'indice multikey `sostanze.id_1_anno_1`;
  - **M5:** limite di laboratorio sopra la soglia dell'imidacloprid nel 71% delle stazioni-anno USA (13.628 su
    19.313) e nel 70% di quelle europee (35.593 su 50.831);
  - **M6:** classifiche 2018–2023 confermate (Europa: AMPA 39,8%, desetilatrazina 28,9%, metolachlor 24,1%…;
    USA: 2,6-diclorobenzammide 47,4%, atrazina 43,2%, metolachlor 41,6%, …, imidacloprid 26,7%).
- **Commenti dei file delle query aggiornati** con questi valori, compresi quelli precedenti alle correzioni.
- **Query di confronto sulle acque (04/11), file `mongodb/query/04_confronti_acque.mongodb.js`.** Le prime
  classifiche mescolavano acque diverse e soglie non giudicabili; tre query le rendono confrontabili, per otto
  sostanze di riferimento (imidacloprid, clorpirifos, atrazina, desetilatrazina, metolachlor, glifosato, diuron, 2,4-D):
  - **M7:** frequenza di rilevamento 2018–2023 per categoria d'acqua (fiumi, laghi, falde) e area;
  - **M8:** superamenti della soglia di media annua contati solo nelle stazioni-anno in cui il limite di
    laboratorio è sotto la soglia ("giudicabili");
  - **M9:** frequenza 2012–2017 e 2018–2023 sulle stesse stazioni (almeno 3 campioni per periodo, gruppi con
    almeno 20 stazioni), con il numero di stazioni in aumento e in calo.

  Tecniche nuove: join lato applicazione (soglie e nomi letti una volta da `sostanze` in un oggetto JavaScript)
  accanto a `$lookup`; `$ifNull` dentro `$cond`; `$group` in due passaggi con `$push`, `$size` e `$filter`;
  `allowDiskUse`.
- **Selezione generica delle sostanze (04/11), stesso file, prima di essere eseguito.** L'elenco fisso di otto
  sostanze era una scelta a mano, difficile da giustificare nella relazione. Ora la query **M0** sceglie dal database
  le sostanze confrontabili con un criterio che non guarda i risultati: almeno 1.000 campioni sia in Europa sia
  negli USA, 2012–2023, stazioni nel perimetro. Il risultato si salva nella collezione `sostanze_confrontabili`
  con `$out`, insieme al testo del criterio e alla data (`$$NOW`): una vista materializzata. Stima fatta con DuckDB sui
  file puliti: circa 156 sostanze, di cui 59 insetticidi e 95 con soglia di media annua.
  - Con 156 sostanze le tabelle per sostanza diventano illeggibili, quindi M7, M8 e M9 producono due uscite con `$facet`:
    un **riepilogo per classe** di sostanza (insetticidi, erbicidi, fungicidi, metaboliti…) e il **dettaglio dei soli
    insetticidi**, che sono l'oggetto del progetto.
  - M7 confronta le frequenze in modo appaiato: per ogni classe e categoria d'acqua conta in quante sostanze la
    frequenza è più alta negli USA o in Europa e ne dà la mediana (`$median`).
  - M8 non usa più l'oggetto JavaScript delle soglie: prima comprime le righe per (sostanza, area, limite, esito) e
    solo dopo fa il `$lookup` della soglia sui pochi gruppi rimasti.
  - Gli insetticidi selezionati comprendono molti composti storici vietati da decenni (DDT e metaboliti, aldrin,
    dieldrin, HCH, endosulfan) accanto ai moderni (imidacloprid, tiametoxam, clothianidin, clorpirifos, fipronil).
- **`04_confronti_acque.mongodb.js` eseguito da VS Code (04/11).** M0: **156** sostanze confrontabili (59 insetticidi,
  55 erbicidi, 29 fungicidi, 12 metaboliti, 1 nematicida), 95 con soglia di media annua: la stima era esatta.
  Primi risultati, **prima della correzione descritta sotto**:
  - **M7:** in falde e fiumi la frequenza è più alta in Europa per quasi tutte le sostanze (insetticidi in falda: 40
    su 47). Fanno eccezione i neonicotinoidi e il fipronil, più frequenti negli USA (imidacloprid nei fiumi 30,1% contro
    15,3%; clothianidin in falda 39,6% contro 3,1%);
  - **M8:** tra le stazioni-anno giudicabili, imidacloprid sopra soglia nel 28,6% negli USA e nel 4,8% in Europa;
    clothianidin 11,2% e 0,8%; tiametoxam 7,6% e 1,7%. Per alcuni insetticidi (deltametrina, mevinfos, azinfos-etile,
    fention) nessuna stazione-anno è giudicabile: i laboratori non arrivano alla soglia;
  - **M9:** sulle stesse stazioni l'Europa cala per tutte le classi (insetticidi da 7,3% a 2,1%), gli USA restano
    stabili o salgono. I neonicotinoidi salgono negli USA (imidacloprid da 22,3% a 25,4%, clothianidin da 9,6% a 17,2%,
    tiametoxam da 10,9% a 16,3%) e calano in Europa (imidacloprid da 18,3% a 10,8%, tiacloprid da 16,1% a 5,2%).
- **Anomalia trovata dai risultati: valori uguali al limite di quantificazione in Waterbase (04/11).** Due segnali
  insospettiscono: frequenze europee implausibili per sostanze vietate da decenni (aldrin 4,1% in falda, lindano 21,4% nei
  laghi) e un calo uniforme in M9 per tutte le classi. Controllo con DuckDB sui file puliti: delle 1.704.524 misure
  europee "rilevate" nel 2012–2023, **971.361 (57%) hanno valore esattamente uguale al limite di quantificazione**.
  - 870.454 sono italiane (86% dei rilevamenti italiani; 510.771 nel 2012–2017). Seguono Francia (84.529), Croazia
    (5.857), Irlanda (2.136), Germania (2.089).
  - Per aldrin, dieldrin, endrin, 1,4-diclorobenzene, azinfos-metile e lindano, 52.028 dei 53.277 rilevamenti italiani
    sono uguali al limite.
  - È lo stesso schema della Florida nel WQP (non rilevati scritti con il valore del limite), ma qui senza alcun codice.
    Nel WQP i valori uguali al limite sono solo 7.182 su 505.886 quantificati (1,4%).
  - Effetto stimato su Europa 2018–2023 (frequenza per misura) se il valore uguale al limite non conta come rilevato:
    aldrin da 2,1% a 0,1%; clothianidin da 4,1% a 0,5%; atrazina da 18,6% a 12,2%; imidacloprid da 11,2% a 7,4%;
    AMPA da 39,6% a 36,1%; glifosato da 23,5% a 21,0%. Le sostanze davvero diffuse cambiano poco, quelle vietate crollano:
    conferma che si tratta di una codifica e non di contaminazione.
  - **Decisione D6 (04/11):** in entrambe le fonti "rilevata" significa valore strettamente sopra il limite. Modificato
    `scripts/32_mongo_misure_annuali.py` (condizione `>` invece di `>=`); i file puliti non cambiano.
- **Caricamento 32 rieseguito con D6, query 03 e 04 rieseguite (04/11).** Risultati definitivi, riportati anche nei
  commenti dei file delle query:
  - **03:** M1, M4, M5 invariati (non dipendono dalla definizione di rilevata). M2: imidacloprid con `$elemMatch`
    **9.258**, senza **41.030**. M3: in Europa la quota di stazioni con imidacloprid rilevato scende al 6–13% (dal
    2013). M6 Europa: AMPA 36,3%, glifosato 21,3%, desetilatrazina 20,2%, metolachlor 19,3%, diflufenican 17,1%,
    atrazina scende al 12,3% (era 18,8%). M6 USA: cambia di pochi decimi (2,6-diclorobenzammide 47,2%, atrazina 42,8%).
  - **M7:** il quadro si rovescia nei fiumi: frequenza più alta negli USA per 36 insetticidi su 56 e 33 erbicidi su 54.
    Nelle falde resta più alta in Europa (insetticidi 28 su 47, erbicidi 34 su 51). Neonicotinoidi molto più frequenti
    negli USA: imidacloprid nei fiumi 30,0% contro 10,8%; clothianidin in falda 39,6% contro 0,5%; tiametoxam in falda
    19,9% contro 0,2%. Gli insetticidi storici sono quasi a zero ovunque, come ci si aspetta. Restano alti gli HCH nei
    laghi europei (lindano 20,9%, beta-HCH 18,8%, alfa-HCH 12,6%), su circa 4.400 campioni: da controllare paese per
    paese.
  - **M8:** praticamente invariato (i superamenti richiedono valori sopra la soglia, quasi mai uguali al limite).
    Imidacloprid sopra soglia nel 28,6% delle stazioni-anno giudicabili USA e nel 4,7% di quelle europee.
  - **M9:** l'Europa non cala più in blocco. Erbicidi stabili (3,8% → 3,6%), fungicidi stabili (2,7%), insetticidi
    1,1% → 0,6%; USA in leggero aumento (erbicidi 11,2% → 12,5%, insetticidi 2,1% → 2,8%). Neonicotinoidi in direzioni
    opposte: negli USA salgono (imidacloprid 22,2% → 25,3%, clothianidin 9,6% → 17,1%, tiametoxam 10,9% → 16,1%), in
    Europa calano (imidacloprid 11,1% → 7,8%, tiametoxam 2,7% → 1,6%), in accordo con il divieto UE all'aperto del 2018.
  - **Lezione per la relazione:** la prima versione dei risultati era coerente e "raccontabile" (Europa più contaminata
    ma in miglioramento), ed era sbagliata. Due controlli di plausibilità (sostanze vietate trovate spesso, calo
    uniforme di tutte le classi) hanno portato alla codifica errata.
## 04/11/2026 — Chiusura della parte sulle acque

- **Controllo degli HCH nei laghi europei** (lindano 20,9%, beta-HCH 18,8%, alfa-HCH 12,6% in M7, 2018–2023, circa
  4.400 campioni). Il segnale viene quasi tutto dai **Paesi Bassi**: lindano 47,6%, beta-HCH 43,8%, alfa-HCH 28,1%,
  su circa 70 stazioni. Negli altri paesi siamo tra lo 0 e il 5%; lo stesso nelle acque di transizione (lindano
  18,1%, Paesi Bassi 77%).
  - **Non è un errore di codifica:** i valori olandesi sono vari (578 valori diversi per il lindano) e mai uguali al
    limite.
  - **Sono tracce minime:** mediana 0,00014 µg/L, circa cento volte sotto la soglia di media annua.
  - **La causa è la sensibilità:** il limite mediano dei Paesi Bassi per il lindano è 0,00008 µg/L, contro 0,001 della
    Francia, 0,006 dell'Italia e 0,025 della Slovacchia. Con una soglia di 0,001 µg/L, uguale per tutti, il lindano nei
    laghi scende dal 20,9% allo 0,9%.
  - **Lezione:** la frequenza di rilevamento misura anche la sensibilità del laboratorio (già visto con M5).
    Confrontare due paesi o due continenti senza una soglia comune può confrontare i laboratori invece delle acque.
- **Anomalia trovata nello stesso controllo: limiti uguali a zero.** 33.631 misure Waterbase (31.417 olandesi) e 8.087
  del WQP hanno limite di quantificazione 0. Nei campioni olandesi che le contengono le righe con limite 0 sono tutte
  rilevate (58.804) e quelle con limite positivo quasi mai (267 su 552.324): l'Olanda lascia il limite a 0 quando il
  valore è quantificato. Con la regola di D6 (`valore > limite`) un limite 0 non cambia i rilevamenti, ma:
  - `loq_mediano_ug_l` scendeva a 0 in 5.685 sostanze-stazioni-anno, che in M8 risultavano giudicabili;
  - 120 medie annue valevano 0 (LOQ/2 con LOQ = 0), contro la regola "mai zero". La validazione non poteva accorgersene,
    perché lo schema ammette `minimum: 0`.
- **Decisione D7:** un limite ≤ 0 è un limite non dichiarato e si tratta come mancante. Modificato lo script 32
  (`select * replace (case when loq_ug_l > 0 then loq_ug_l end as loq_ug_l)` sulle due fonti). Verifica con DuckDB sul
  2012–2023, prima e dopo: rilevamenti invariati (1.228.515), limiti mediani a 0 da 5.685 a 0, medie a 0 da 120 a 0,
  sostanze-stazioni-anno giudicabili sopra soglia da 21.622 a 20.976 (−3%).
- **Decisione D8: soglia comune di rilevamento.** Per ogni sostanza misurata in entrambe le aree la soglia è il più alto
  dei due limiti mediani (Europa, USA). Esempi (2012–2023): lindano 0,022 µg/L (Europa 0,002, USA 0,022), imidacloprid
  0,016, atrazina 0,010, clothianidin 0,020.
  - **Modello:** le soglie vanno in una collezione di riferimento nuova, `soglie_comuni` (179 documenti, uno per sostanza,
    con i due limiti, la soglia, il periodo e il criterio), scritta dallo script 32. Ogni sotto-documento sostanza di
    `misure_annuali` ha due campi in più, `n_sc` (campioni con limite non superiore alla soglia, o senza limite ma
    quantificati) e `rilevate_sc` (quantificati sopra la soglia). La soglia non si ripete nei 10 milioni di sotto-documenti:
    si legge con `$lookup` quando serve.
  - **Perché nel caricamento e non in una query:** `misure_annuali` conserva per ogni sostanza conteggi, media e massimo,
    non i singoli valori. Contare i campioni sopra una soglia scelta dopo non è più possibile. È il prezzo del pattern
    *bucket*: le domande future sui singoli valori vanno previste al momento del caricamento.
  - **Query M7b** in `04_confronti_acque.mongodb.js`: stessa pipeline di M7 su `n_sc` e `rilevate_sc`.
  - **Prova (2018, DuckDB):** imidacloprid Europa 11,9% → 6,4%, USA 34,7% → 40,3%; atrazina Europa 13,2% → 4,7%, USA
    45,6% → 52,8%; clothianidin Europa 1,2% → 0,5%, USA 22,2% → 42,7%; lindano Europa 2,6% → 0,0%. Negli USA la frequenza
    sale: i campioni esclusi (limite sopra la soglia) erano quasi tutti non rilevati. Il divario tra i continenti si
    allarga.
- **Questioni aperte chiuse** in `docs/decisioni_aperte.md`:
  - D9: misure singole sì, medie annuali no; indicatori (ex 3 e 4);
  - D10: categorie d'acqua nei confronti (ex 2 e parte della 7);
  - D11: stazioni senza coordinate (ex 1). Nel 2012–2023 sono il 25,4% delle misure Waterbase e il 63,5% di quelle in
    falda. Restano nei confronti per area, escono dall'aggregazione per cella; il corpo idrico è l'estensione prevista;
  - D12: Water Quality Portal (ex 6 e 7). Il buco dei dati USGS dopo marzo 2024 è fuori dal periodo di studio.
- **Caricamento 32 rieseguito con D7 e D8, query 03 e 04 rieseguite da VS Code (04/11).** Risultati riportati anche nei
  commenti dei file delle query.
  - **Invariati, come previsto** (D7 non cambia i rilevamenti): M1, M2 (9.258 e 41.030), M3, M4, M6, M7, M9. È un
    controllo utile: la correzione tocca solo ciò che doveva toccare.
  - **M5:** limite sopra la soglia dell'imidacloprid in Europa 35.636 stazioni-anno su 50.831 (erano 35.593); USA
    invariato (13.628 su 19.313).
  - **M8:** insetticidi sopra soglia tra i giudicabili, Europa 0,2% (era 0,3%), USA 1,7%. Imidacloprid 28,5% negli USA
    contro 4,3% in Europa (era 4,7%); tiametoxam 7,6% contro 1,3% (era 1,7%); clothianidin 11,2% contro 0,8%.
  - **M7b**, confronto sopra la soglia comune: le conclusioni di M7 si dividono in tre gruppi.
    - **Solide** (stesso segno, divario più ampio): nei fiumi la frequenza è più alta negli USA per 33 insetticidi su
      55, 39 erbicidi su 54 e tutti i 12 metaboliti (in M7: 36 su 56, 33 su 54, 8 su 12). Neonicotinoidi molto più
      frequenti negli USA in ogni categoria: imidacloprid nei fiumi 30,3% contro 7,4%, in falda 12,9% contro 0,7%;
      clothianidin in falda 60,5% contro 0,1%; tiametoxam in falda 31,8% contro 0,1%.
    - **Deboli:** nelle falde l'Europa resta più alta (insetticidi 22 su 47, erbicidi 27 su 49; in M7 28 e 34), ma per
      differenze di pochi millesimi, con mediane a 0 in entrambe le aree.
    - **Non solide:** nei laghi l'Europa era più alta per 22 insetticidi su 37, ora per 6 contro 8 degli USA. Era la
      sensibilità dei laboratori: HCH dal 12,6–20,9% allo 0–0,1%, diazinon dal 9,9% allo 0,6%, imidacloprid dal 16,6%
      al 2,8%.
  - **Lezione per la relazione:** una differenza tra continenti va presentata solo se resiste alla soglia comune. Il
    risultato principale sulle acque è quindi doppio: più pesticidi nei fiumi USA, e neonicotinoidi molto più diffusi
    negli USA che in Europa (dove sono vietati all'aperto dal 2018), in tutte le categorie d'acqua.

## 04/11/2026 — Collezione `osservazioni`

- **Pulizia unica prima del modello** (`scripts/11_lucciole_pulizia.py`, decisioni D13–D16): GBIF e Firefly Watch
  in una tabella, 193.610 righe. Nel 2012–2023, nel perimetro: GBIF Europa 45.958 presenze (45.260 usabili nelle
  celle, 32.737 eventi), GBIF USA 21.571 (19.386; 17.457), Firefly Watch 29.722 rilievi con esito; in tutto il periodo
  7.836 rilievi senza lucciole.
- **Script:** `scripts/33_mongo_osservazioni.py` (opzione `--prova`, che qui non richiede il database).
- **Un documento = un record di lucciola.** 193.610 documenti, uno per riga della pulizia.
- **Scelte di modello:**
  - **documenti eterogenei**: campi comuni più un sotto-documento proprio della fonte, `gbif` (specie, dataset,
    osservatore pseudonimo) o `rilievo` (protocollo, sito, conteggio, habitat, pratiche del giardino). La validazione
    controlla entrambe le forme;
  - **`uso`** raccoglie le regole di conteggio (`risoluzione_5`, `evento`, `m2`): ogni query le legge da un campo,
    invece di ripetere i filtri su incertezza, doppioni e filtri del cubo;
  - **`doppione`** solo per i record in un gruppo (14.000 gruppi circa): un sotto-documento facoltativo, con indice
    *sparse*;
  - **`data`** di tipo `date` solo se nota al giorno; `anno` e `mese` restano anche senza giorno;
  - **posizione** GeoJSON con indice 2dsphere, come per le stazioni: le due collezioni si incontrano nello spazio
    (`$geoNear`, query O5), in attesa delle celle H3.
- **Verifica prima del carico (senza MongoDB):** 193.610 `_id` distinti; schema simulato con `jsonschema` e controllo
  dei tipi BSON (double, int, date). Al primo controllo 10 documenti non validi: 7 record europei senza codice paese
  e 3 esemplari di museo anteriori al 1700. Il paese è diventato facoltativo (un valore sconosciuto non si scrive) e il
  limite dell'anno è sceso a 1500. Dopo la correzione tutti validi; circa 800 byte per documento.
- **Correzioni alla pulizia nate dal modello:** l'esempio stampato da `--prova` aveva come data un intervallo
  ("giugno 2003") ed era in un gruppo di doppioni. I gruppi ora si fanno solo con date note al giorno (eventi in
  eccesso USA dal 13% al 10%). Lo stato di Firefly Watch era una sigla ("MA"): ora è il nome, come in GBIF.
- **Primo caricamento sul PC: l'indice 2dsphere rifiuta un documento.** I documenti erano entrati tutti, ma la
  costruzione dell'indice si è fermata su `FFW2:308`: longitudine -432,7 (`GeoKeyExtractionFailed`). Sono 16 rilievi
  Firefly Watch 2018–2023 con longitudini fuori scala (fino a -1.169,9), segnate da una mappa web fatta scorrere oltre
  il bordo del mondo: lo stesso punto spostato di giri interi. Riportati in [-180, 180] cadono in Massachusetts,
  Michigan e Illinois (14 nel perimetro). La pulizia ora li normalizza e li segnala (`longitudine_normalizzata`);
  lo script 33 non scrive mai una posizione fuori scala. La validazione `$jsonSchema` non poteva accorgersene (controlla
  il tipo delle coordinate, non l'intervallo): è stato l'indice geografico a fare da controllo di qualità.
- **Query:** `mongodb/query/05_osservazioni.mongodb.js`, O1–O6. Esito sul PC (04/11):
  - **O1:** conteggi identici al report della pulizia (GBIF Europa 45.958 / 45.260 / 32.737 eventi; USA 21.571 /
    19.386 / 17.457);
  - **O2:** la Svizzera ha il 72,5% di righe in eccesso (6.341 su 8.752): la doppia pubblicazione di InfoSpecies,
    vista ora dal database. Gli altri paesi tra il 5% e il 23%;
  - **O3:** Europa dominata da *Lampyris noctiluca* (23.865 eventi su 32.737); negli USA *Photinus pyralis*,
    *Photinus corruscus* e *Lucidota atra*. Le ultime due sono diurne: nuova questione aperta 12;
  - **O4, prima esecuzione:** lucciole nel 92–95% dei rilievi, e mancava la categoria "nessuna luce". **Terza anomalia
    trovata da una query:** pandas legge la parola "None" di Excel come cella vuota. Nel protocollo 2018–2023 "None"
    è una risposta (zero lucciole, nessuna luce): 3.069 conteggi e 2.526 risposte sulla luce perse. Corretta la
    lettura (`keep_default_na=False`): i rilievi senza lucciole 2018–2023 passano da 1.011 a 3.068, e la quota con
    lucciole scende al 79–83% in tutte le categorie di luce (nessuna 82,2%, luce dentro l'habitat 78,6%). Nessun
    effetto evidente a questo livello descrittivo;
  - **O5:** nessuna lucciola entro 10 km dalla stazione di Bologna; la query ora usa Zurigo (`WB:CHNTG35`), la
    stazione europea con più lucciole vicine: 316 eventi (*Lampyris noctiluca* 182, *Phosphaenus hemipterus* 78,
    *Luciola italica* 33, *Lamprohiza splendidula* 23), a circa 5 km in media;
  - **O6:** `GEO_NEAR_2DSPHERE` sull'indice `posizione_2dsphere`.
- **Lezione per la relazione:** anche qui i difetti sono emersi dal database, non dalla pulizia: l'indice
  geografico ha rifiutato le longitudini fuori scala, e una query con un risultato troppo bello (95% di rilievi con
  lucciole) ha portato alla lettura sbagliata di "None".
- **Ricaricamento dopo la correzione (04/11):** 33 e 05 rieseguiti sul PC; O1 con Firefly Watch a 29.722 rilievi,
  O4 e O5 come sopra.

---

## Punti aperti

- Poi: griglia H3 e collezione `celle` (fase F3).
