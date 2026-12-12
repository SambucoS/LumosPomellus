"""OP8 in MongoDB: sostanze sopra soglia (dove giudicabili) vicino a una cella con lucciole.

Versione MongoDB delle query Cypher neo4j/queries/OP8a_entro_3_celle.cypher e OP8b_piu_vicina.cypher.
MongoDB non sa quali celle sono adiacenti: le calcola l'applicazione con la libreria H3 (anelli di celle
attorno alla cella di partenza) e le passa alla pipeline con $in sul campo indicizzato celle.h3.

  (a) entro 3 celle, distanza per distanza: un'unica pipeline sugli anelli 0..3;
  (b) la stazione piu' vicina: si allarga un anello alla volta (0, 1, 2, ...) finche' si trova qualcosa.

I tempi della relazione (sez. 6) sono presi con homework2/misure_tempi.py, che esegue questo script e legge il
profiler di MongoDB: contano solo le pipeline, non il calcolo degli anelli con H3 (i ms stampati qui sotto lo includono).

Parametri (tutti opzionali; i valori di default sono quelli usati per i confronti con Neo4j):
  --db         database MongoDB (default: lucciole_sample, lo stesso dataset di Neo4j)
  --anno       anno delle misure (default: 2019)
  --partenza-a cella di partenza di (a) (default: Firenze, 851ea20bfffffff)
  --partenza-b cella di partenza di (b) (default: Firenze; con Elkmont, 8544ca03fffffff, nel campione
               non c'e' nessuna stazione sopra soglia entro 15 celle)
  --max-anello numero massimo di anelli di (b) (default: 15)

Uso (dalla cartella principale del repository, con MongoDB acceso):
  python homework2/mongodb/OP8.py
  python homework2/mongodb/OP8.py --db lucciole --partenza-b 8544ca03fffffff
"""
import argparse
import time

import h3
from pymongo import MongoClient

FIRENZE = "851ea20bfffffff"   # partenza di default di (a) e (b), come in Cypher
ELKMONT = "8544ca03fffffff"

parser = argparse.ArgumentParser(description="OP8 in MongoDB (confronto con OP8a/OP8b di Neo4j)")
parser.add_argument("--uri", default="mongodb://localhost:27017")
parser.add_argument("--db", default="lucciole_sample")
parser.add_argument("--anno", type=int, default=2019)
parser.add_argument("--partenza-a", default=FIRENZE)
parser.add_argument("--partenza-b", default=FIRENZE)
parser.add_argument("--max-anello", type=int, default=15)
args = parser.parse_args()

db = MongoClient(args.uri)[args.db]
ANNO = args.anno
MAX_ANELLO = args.max_anello


def anello(cella, k):
    """Celle a distanza esattamente k (h3 v4: grid_ring; h3 v3: hex_ring)."""
    return list(h3.grid_ring(cella, k) if hasattr(h3, "grid_ring") else h3.hex_ring(cella, k))


def superamenti(distanze):
    """Pipeline comune: misure dell'anno nelle celle date, sostanze sopra soglia e giudicabili.

    distanze: {codice_cella: distanza}. Restituisce un documento per distanza con celle, stazioni e sostanze.
    """
    codici = list(distanze)
    return [
        {"$match": {"anno": ANNO, "celle.h3": {"$in": codici}, "sostanze.supera_eqs_media": True}},
        {"$unwind": "$celle"},
        {"$match": {"celle.h3": {"$in": codici}}},
        {"$unwind": "$sostanze"},
        {"$match": {"sostanze.supera_eqs_media": True}},
        {"$lookup": {"from": "sostanze", "localField": "sostanze.id", "foreignField": "_id", "as": "s"}},
        {"$set": {"s": {"$first": "$s"}}},
        # come in homework 1 (P1, P2): conta solo se il limite del laboratorio e' sotto la soglia
        {"$match": {"$expr": {"$lte": [{"$ifNull": ["$sostanze.loq_mediano_ug_l", 0]},
                                       "$s.eqs.media_annua_ug_l"]}}},
        {"$set": {"distanza": {"$arrayElemAt": [list(distanze.values()),
                                                {"$indexOfArray": [codici, "$celle.h3"]}]}}},
        {"$group": {"_id": "$distanza",
                    "celle": {"$addToSet": "$celle.h3"},
                    "stazioni": {"$addToSet": "$stazione_id"},
                    "sostanze": {"$addToSet": "$s.nome"}}},
        {"$project": {"_id": 0, "distanza": "$_id", "celle": {"$size": "$celle"},
                      "stazioni_elenco": "$stazioni", "stazioni": {"$size": "$stazioni"},
                      "celle_elenco": "$celle", "sostanze": 1}},
        {"$sort": {"distanza": 1}},
    ]


print(f"==== OP8 (a) - partenza {args.partenza_a}, entro 3 celle (db {args.db}, anno {ANNO})")
t0 = time.perf_counter()
distanze = {c: k for k in range(4) for c in anello(args.partenza_a, k)}
for r in db.misure_annuali.aggregate(superamenti(distanze)):
    print({"distanza": r["distanza"], "celle": r["celle"], "stazioni": r["stazioni"], "sostanze": sorted(r["sostanze"])})
print(f"-- {round((time.perf_counter() - t0) * 1000)} ms (anelli calcolati con H3 + pipeline)")

print(f"==== OP8 (b) - partenza {args.partenza_b}, la stazione piu' vicina (db {args.db}, anno {ANNO})")
t0 = time.perf_counter()
trovato = None
for k in range(MAX_ANELLO + 1):
    risultato = list(db.misure_annuali.aggregate(superamenti({c: k for c in anello(args.partenza_b, k)})))
    if risultato:
        trovato = (k, risultato[0])
        break
ms = round((time.perf_counter() - t0) * 1000)
if trovato:
    k, r = trovato
    for cella in r["celle_elenco"]:
        print({"cella_piu_vicina": cella, "distanza_in_celle": k,
               "percorso": list(h3.grid_path_cells(args.partenza_b, cella)),
               "stazioni": r["stazioni_elenco"], "sostanze": sorted(r["sostanze"])})
else:
    print(f"nessuna stazione entro {MAX_ANELLO} celle")
print(f"-- {ms} ms ({(trovato[0] if trovato else MAX_ANELLO) + 1} pipeline, una per anello)")