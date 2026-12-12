"""Tempi di OP1, OP3, OP4, OP8a e OP8b in MongoDB e in Neo4j, misurati allo stesso modo.

Per ogni operazione: un'esecuzione di riscaldamento, poi --ripeti esecuzioni (default 5); si riporta la mediana,
con minimo e massimo. In entrambi i database il tempo e' quello del SERVER, cosi' i due numeri sono confrontabili
e non dipendono dal client (Compass, Browser, avvio di mongosh):

  MongoDB: profiler del database (livello 2), campo `millis` delle aggregate eseguite. Si lanciano le stesse
           query consegnate: homework1/queries/P2, P1, P3 con mongosh e homework2/mongodb/OP8.py con Python.
           In OP8.py la prima aggregate e' OP8a, le successive (un anello per pipeline) sono OP8b; il calcolo
           degli anelli con H3 avviene nel client e quindi non e' contato.
  Neo4j:   result_available_after + result_consumed_after riportati dal driver per i file .cypher consegnati.
           Una volta, a parte, si esegue PROFILE per i db hits.

Il profiler di MongoDB viene riportato al livello che aveva prima. Le operazioni si leggono dal profiler per
ordine di esecuzione: durante la misura non lanciare altre query sullo stesso database.

Requisiti: MongoDB e Neo4j accesi con lo stesso dataset (di default lucciole_sample in entrambi), mongosh nel
PATH, librerie di homework2/requirements.txt, variabile NEO4J_PASSWORD (e, se serve, NEO4J_URI).

Uso (dalla cartella principale del repository):
  python homework2/misure_tempi.py
  python homework2/misure_tempi.py --db lucciole --ripeti 5 --uscita homework2/misure_tempi_completo.txt
"""
import argparse
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

from neo4j import GraphDatabase
from pymongo import MongoClient

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE / "homework2" / "neo4j"))
from esegui import db_hits_totali, istruzioni  # noqa: E402  (stesse funzioni di esegui.py)

OPERAZIONI = [
    # (nome, comando MongoDB, quale aggregate del run, file Cypher)
    ("OP1", ["mongosh", "{uri}/{db}", "--quiet", "--file", "homework1/queries/P2_scheda_area.js"], "tutte",
     "homework2/neo4j/queries/OP1.cypher"),
    ("OP3", ["mongosh", "{uri}/{db}", "--quiet", "--file", "homework1/queries/P1_profilo_sostanza.js"], "tutte",
     "homework2/neo4j/queries/OP3.cypher"),
    ("OP4", ["mongosh", "{uri}/{db}", "--quiet", "--file", "homework1/queries/P3_pressioni_confronto.js"], "tutte",
     "homework2/neo4j/queries/OP4.cypher"),
    ("OP8a", [sys.executable, "homework2/mongodb/OP8.py", "--uri", "{uri}", "--db", "{db}"], "prima",
     "homework2/neo4j/queries/OP8a_entro_3_celle.cypher"),
    ("OP8b", [sys.executable, "homework2/mongodb/OP8.py", "--uri", "{uri}", "--db", "{db}"], "successive",
     "homework2/neo4j/queries/OP8b_piu_vicina.cypher"),
]


def riepilogo(valori):
    return {"mediana": statistics.median(valori), "min": min(valori), "max": max(valori), "tutti": valori}


# ---------------------------------------------------------------- MongoDB ----
def ultimo_ts(db):
    doc = db.system.profile.find_one(sort=[("ts", -1)])
    return doc["ts"] if doc else None


def aggregate_dopo(db, ts):
    filtro = {"op": "command", "command.aggregate": {"$exists": True}, "ns": {"$regex": f"^{db.name}\\."}}
    if ts is not None:
        filtro["ts"] = {"$gt": ts}
    return list(db.system.profile.find(filtro).sort("ts", 1))


def misura_mongo(db, comando, quali, ripeti):
    tempi, esaminati = [], None
    for i in range(ripeti + 1):                       # la prima e' di riscaldamento
        ts = ultimo_ts(db)
        esito = subprocess.run(comando, cwd=RADICE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if esito.returncode != 0:
            sys.exit(f"Errore eseguendo {' '.join(comando)}:\n{esito.stderr}")
        time.sleep(0.2)                               # il profiler scrive in modo asincrono
        voci = aggregate_dopo(db, ts)
        if quali == "prima":
            voci = voci[:1]
        elif quali == "successive":
            voci = voci[1:]
        if not voci:
            sys.exit(f"Il profiler non ha registrato aggregate per {' '.join(comando)}")
        if i == 0:
            continue
        tempi.append(sum(v.get("millis", 0) for v in voci))
        if esaminati is None:
            esaminati = (sum(v.get("docsExamined", 0) for v in voci), sum(v.get("keysExamined", 0) for v in voci),
                         len(voci))
    return riepilogo(tempi), esaminati


# ------------------------------------------------------------------ Neo4j ----
def misura_neo4j(sessione, file_cypher, ripeti):
    query = istruzioni((RADICE / file_cypher).read_text(encoding="utf-8"))
    if len(query) != 1:
        sys.exit(f"{file_cypher}: attesa una sola istruzione, trovate {len(query)}")
    query = query[0]
    tempi = []
    for i in range(ripeti + 1):
        s = sessione.run(query).consume()
        if i > 0:
            tempi.append(s.result_available_after + s.result_consumed_after)
    profilo = sessione.run("PROFILE " + query).consume().profile
    return riepilogo(tempi), db_hits_totali(profilo)


# ------------------------------------------------------------------- main ----
def main():
    p = argparse.ArgumentParser(description="Tempi lato server di OP1, OP3, OP4, OP8a, OP8b in MongoDB e Neo4j")
    p.add_argument("--uri", default="mongodb://localhost:27017", help="MongoDB")
    p.add_argument("--db", default="lucciole_sample", help="database MongoDB (stesso dataset caricato in Neo4j)")
    p.add_argument("--neo4j-db", default=None, help="database Neo4j (default: quello predefinito)")
    p.add_argument("--ripeti", type=int, default=5)
    p.add_argument("--uscita", default="homework2/misure_tempi.txt")
    a = p.parse_args()

    password = os.environ.get("NEO4J_PASSWORD")
    if not password:
        sys.exit("Impostare NEO4J_PASSWORD")
    db = MongoClient(a.uri)[a.db]
    livello_prima = db.command("profile", -1)["was"]
    driver = GraphDatabase.driver(os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
                                  auth=(os.environ.get("NEO4J_USER", "neo4j"), password))
    righe = []
    try:
        db.command("profile", 2)
        with driver.session(database=a.neo4j_db) as sessione:
            for nome, comando, quali, cypher in OPERAZIONI:
                cmd = [c.format(uri=a.uri, db=a.db) for c in comando]
                print(f"{nome}: MongoDB...", flush=True)
                mongo, esam = misura_mongo(db, cmd, quali, a.ripeti)
                print(f"{nome}: Neo4j...", flush=True)
                neo, hits = misura_neo4j(sessione, cypher, a.ripeti)
                righe.append((nome, mongo, esam, neo, hits))
    finally:
        db.command("profile", livello_prima)
        driver.close()

    testo = [f"Database: MongoDB {a.db}, Neo4j {a.neo4j_db or 'predefinito'}. "
             f"Tempi lato server in ms: mediana di {a.ripeti} esecuzioni dopo una di riscaldamento (min-max).",
             "MongoDB: profiler (millis delle aggregate). Neo4j: result_available_after + result_consumed_after.",
             "",
             f"{'Query':6} {'MongoDB ms':>16} {'Neo4j ms':>16} {'MongoDB doc/chiavi esaminati':>30} {'Neo4j db hits':>14}"]
    for nome, mongo, esam, neo, hits in righe:
        m = f"{mongo['mediana']:g} ({mongo['min']}-{mongo['max']})"
        n = f"{neo['mediana']:g} ({neo['min']}-{neo['max']})"
        e = f"{esam[0]} / {esam[1]}" + (f" in {esam[2]} pipeline" if esam[2] > 1 else "")
        testo.append(f"{nome:6} {m:>16} {n:>16} {e:>30} {hits:>14}")
    testo += ["", "Tutte le esecuzioni (ms):"]
    for nome, mongo, _, neo, _ in righe:
        testo.append(f"  {nome}: MongoDB {mongo['tutti']}  Neo4j {neo['tutti']}")
    uscita = "\n".join(testo) + "\n"
    print("\n" + uscita)
    (RADICE / a.uscita).write_text(uscita, encoding="utf-8")
    print(f"Scritto {a.uscita}")


if __name__ == "__main__":
    main()
