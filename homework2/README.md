# Homework 2 — Neo4j e confronto con MongoDB

Relazione: `RELAZIONE_HW2.md`. Perimetro, periodo e autori: `README.md` nella radice.

Tutti i comandi si lanciano dalla **cartella principale del repository** (`LumosPomellus/`).

## Struttura

```
homework2/
├── README.md                    questo file
├── RELAZIONE_HW2.md             relazione
├── diagramma.png                modello del grafo (da CALL db.schema.visualization())
├── misure_tempi.py              tempi lato server di OP1, OP3, OP4, OP8a, OP8b nei due database
├── misure_tempi.txt             risultati di misure_tempi.py (sezione 6 della relazione)
├── requirements.txt             librerie Python (neo4j, pymongo, h3)
├── slides.pptx                  presentazione (12 slide)
├── mongodb/
│   └── OP8.py                   OP8 in MongoDB (anelli H3 calcolati in Python, poi $in)
└── neo4j/
    ├── import/
    │   └── 40_neo4j_carica.py   carica in Neo4j i dati di un database MongoDB
    ├── schema/
    │   └── vincoli.cypher       vincoli di unicità (li crea anche lo script di import)
    ├── queries/
    │   ├── OP1.cypher           scheda di un'area
    │   ├── OP3.cypher           profilo di una sostanza
    │   ├── OP4.cypher           pressioni a confronto (cella e 6 vicine)
    │   ├── OP8a_entro_3_celle.cypher   stazioni sopra soglia entro 3 celle
    │   └── OP8b_piu_vicina.cypher      stazione sopra soglia più vicina
    ├── esegui.py                esegue file .cypher o istruzioni singole; con --profile salva il piano
    ├── indaga_op8b.py           quattro formulazioni del cammino minimo di OP8b, con limite di 30 s
    ├── profile.sh               misure di PROFILE prima e dopo ogni indice
    └── profile/                 piani salvati da profile.sh e indagine_op8b.txt
```

Le versioni MongoDB di OP1, OP3 e OP4 sono quelle dell'homework 1:
`homework1/queries/P2_scheda_area.js`, `homework1/queries/P1_profilo_sostanza.js`,
`homework1/queries/P3_pressioni_confronto.js`.

## Preparazione

```bash
pip install -r homework2/requirements.txt
export NEO4J_PASSWORD=la_password      # solo se l'istanza ha l'autenticazione attiva
export NEO4J_URI=bolt://localhost:7687 # solo se la porta è diversa da 7687
```

`esegui.py` e `40_neo4j_carica.py` leggono `NEO4J_URI` e `NEO4J_PASSWORD` dall'ambiente; senza password
si collegano senza autenticazione. L'utente è `neo4j`.

## Caricare il campione in Neo4j

Lo script di import legge da MongoDB. Prima si carica il campione dell'homework 1 nel database
`lucciole_sample`, poi lo si copia in Neo4j:

```bash
python homework1/sample/carica_sample.py
python homework2/neo4j/import/40_neo4j_carica.py --db lucciole_sample
```

Opzioni di `40_neo4j_carica.py`:

- `--db NOME`: database MongoDB da leggere (default `lucciole`, il database completo);
- `--svuota`: cancella tutto il grafo prima di caricare;
- `--senza-vicine`: non crea le relazioni `VICINA` tra celle;
- `--prova N`: legge solo N documenti per collezione.

Lo script usa `MERGE` sulle chiavi con vincolo di unicità: si può rilanciare senza creare duplicati.
I vincoli si possono creare anche a parte:

```bash
python homework2/neo4j/esegui.py homework2/neo4j/schema/vincoli.cypher
```

## Query Cypher

```bash
python homework2/neo4j/esegui.py homework2/neo4j/queries/OP1.cypher
python homework2/neo4j/esegui.py homework2/neo4j/queries/*.cypher
```

I parametri (cella, anno, sostanza) sono nella prima riga `WITH` di ogni file. Per un'istruzione al volo:
`python homework2/neo4j/esegui.py -c "SHOW INDEXES"`.

## Query MongoDB

OP1, OP3 e OP4 con `mongosh`, sul campione (senza database nell'URI si usa `lucciole`, il database completo):

```bash
mongosh "mongodb://localhost:27017/lucciole_sample" --file homework1/queries/P2_scheda_area.js
mongosh "mongodb://localhost:27017/lucciole_sample" --file homework1/queries/P1_profilo_sostanza.js
mongosh "mongodb://localhost:27017/lucciole_sample" --file homework1/queries/P3_pressioni_confronto.js
```

OP8 (con MongoDB acceso; default: database `lucciole_sample`, gli stessi parametri delle query Cypher):

```bash
python homework2/mongodb/OP8.py
python homework2/mongodb/OP8.py --db lucciole --anno 2019 --partenza-a 851ea20bfffffff --partenza-b 8544ca03fffffff --max-anello 15
```

Parametri: `--uri`, `--db`, `--anno`, `--partenza-a`, `--partenza-b`, `--max-anello`; i default sono
descritti in testa a `OP8.py`.

## Misure di PROFILE

Con Neo4j acceso e il campione caricato, nello stesso terminale in cui sono state esportate `NEO4J_PASSWORD` e
`NEO4J_URI` (se servono):

```bash
bash homework2/neo4j/profile.sh
```

Lo script misura ogni query prima e dopo il relativo indice (tre esecuzioni, si riporta l'ultima), poi
elimina gli indici scartati e stampa un riepilogo. Modifica lo schema del database: toglie e ricrea il vincolo
`cella_h3` e crea e poi elimina gli indici `misura_anno`, `osservazione_anno`, `contiene_supera`.

I risultati sono in `homework2/neo4j/profile/`, un file per misura, con nome
`<operazione>_<indice>_<prima|dopo>.txt`. Ogni file riporta righe restituite, db hits totali, operatori di
accesso, tempi delle esecuzioni e il piano completo. La sintesi è nella sezione 4 della relazione.

Per una misura singola:

```bash
python homework2/neo4j/esegui.py homework2/neo4j/queries/OP3.cypher --profile homework2/neo4j/profile/OP3_prova.txt
```

## Tempi delle query nei due database

Con MongoDB e Neo4j accesi e il campione caricato in entrambi:

```bash
python homework2/misure_tempi.py
```

Per ogni operazione: un'esecuzione di riscaldamento e cinque misurate (`--ripeti` per cambiarle), di cui si
riporta la mediana con minimo e massimo. MongoDB: tempo del profiler (`system.profile.millis`, risoluzione 1 ms)
e documenti/chiavi esaminati, eseguendo i file consegnati (`homework1/queries/P*.js` con `mongosh`, `OP8.py`;
il calcolo H3 di `OP8.py` è fuori dal tempo). Neo4j: tempo del server (`result_available_after` +
`result_consumed_after`) e db hits da un'esecuzione con `PROFILE`. Il livello del profiler viene ripristinato alla
fine. Risultati in `homework2/misure_tempi.txt`; la sintesi è nella sezione 6 della relazione.

## Indagine sul cammino minimo di OP8b

```bash
python homework2/neo4j/indaga_op8b.py
```

Confronta quattro formulazioni (`SHORTEST 1` con la condizione nel pattern, `SHORTEST 1` verso arrivi già raccolti,
`shortestPath` verso ogni arrivo, distanze con `VICINA*0..15` e minimo) da Firenze e da Elkmont, anno 2019: per
ognuna stampa gli operatori di espansione dell'`EXPLAIN` e la esegue con un limite di 30 s. Risultati in
`homework2/neo4j/profile/indagine_op8b.txt`; sono citati nelle sezioni 6 e 7 della relazione.
