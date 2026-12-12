# LumosPomellus — Lucciole e pressioni ambientali

Progetto di Data Management Systems: presenza delle lucciole (famiglia Lampyridae)
negli **USA** e in **Europa** e relazione con inquinamento luminoso, pesticidi e uso del suolo,
modellata con MongoDB (homework 1) e Neo4j (homework 2).

Componenti: Salvatore Sambuco, Gioia Iannuzzi (matricole nelle relazioni).

- Periodo di analisi: **2012–2023**, solo dati reali.
- Perimetro: **48 stati contigui degli USA** (più il Distretto di Columbia) ed **Europa**. Il Canada è stato
  escluso il 22/10/2026 per mancanza di dati; Alaska e Hawaii il 04/11/2026.

## Struttura

```
LumosPomellus/
├── README.md               questo file
├── homework1/              MongoDB: acquisizione, pulizia, schema, indici, query
│   ├── README.md           fonti acquisite e come riprodurre i dati
│   └── RELAZIONE.md        relazione dell'homework 1
└── homework2/              Neo4j e confronto con MongoDB
    ├── README.md           come caricare il campione e lanciare query e misure
    └── RELAZIONE_HW2.md    relazione dell'homework 2
```

L'homework 2 usa i dati dell'homework 1: lo script di import in Neo4j legge da MongoDB, quindi prima si
carica il campione con `homework1/sample/carica_sample.py` (vedi `homework2/README.md`).

## Requisiti

- Python 3
- MongoDB su `localhost:27017` e `mongosh`
- Neo4j 5.23 o successivo (OP1 usa la sintassi `CALL (…) { }`), raggiungibile via Bolt
  (default `bolt://localhost:7687`), con un database vuoto

Per provare il campione bastano le librerie di `homework2/requirements.txt`. Quelle di
`homework1/requirements.txt` servono solo a rigenerare i dati completi dalle fonti.

## Prova rapida sul campione

Il campione (`homework1/sample/*.json`) e i validatori (`homework1/schema/*.json`) sono nel repository: non
serve scaricare nulla oltre al repository stesso. Dalla cartella principale, con MongoDB e Neo4j accesi:

```bash
pip install -r homework2/requirements.txt
export NEO4J_PASSWORD=la_password        # solo se l'istanza Neo4j ha l'autenticazione attiva
export NEO4J_URI=bolt://localhost:7687   # solo se la porta è diversa da 7687

# 1. campione in MongoDB (database lucciole_sample)
python homework1/sample/carica_sample.py

# 2. stesso campione in Neo4j, letto da MongoDB
python homework2/neo4j/import/40_neo4j_carica.py --db lucciole_sample

# 3. query in Neo4j
python homework2/neo4j/esegui.py homework2/neo4j/queries/*.cypher

# 4. stesse query in MongoDB
mongosh "mongodb://localhost:27017/lucciole_sample" --file homework1/queries/P2_scheda_area.js         # OP1
mongosh "mongodb://localhost:27017/lucciole_sample" --file homework1/queries/P1_profilo_sostanza.js    # OP3
mongosh "mongodb://localhost:27017/lucciole_sample" --file homework1/queries/P3_pressioni_confronto.js # OP4
python homework2/mongodb/OP8.py                                                                         # OP8

# 5. (facoltativo) misure di PROFILE prima e dopo gli indici
bash homework2/neo4j/profile.sh

# 6. (facoltativo) tempi della sezione 6 della relazione, lato server, nei due database
python homework2/misure_tempi.py                 # scrive homework2/misure_tempi.txt

# 7. (facoltativo) le quattro formulazioni del cammino minimo di OP8b (sezioni 6 e 7)
python homework2/neo4j/indaga_op8b.py            # scrive homework2/neo4j/profile/indagine_op8b.txt
```

Se Neo4j contiene già dati, aggiungere `--svuota` al passo 2. Dettagli e opzioni: `homework2/README.md`.
