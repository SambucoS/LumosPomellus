"""OP8 in MongoDB: sostanze sopra soglia (dove giudicabili) vicino a una cella con lucciole.

Versione MongoDB delle query Cypher neo4j/queries/OP8a_entro_3_celle.cypher e OP8b_piu_vicina.cypher.
MongoDB non sa quali celle sono adiacenti: le calcola l'applicazione con la libreria H3 (anelli di celle
attorno alla cella di partenza) e le passa alla pipeline con $in sul campo indicizzato celle.h3.

  (a) entro 3 celle, distanza per distanza: un'unica pipeline sugli anelli 0..3;
  (b) la stazione piu' vicina: si allarga un anello alla volta (0, 1, 2, ...) finche' si trova qualcosa.

Uso (dalla cartella principale del repository, con MongoDB acceso):
  python homework2/mongodb/OP8.py
"""
import time

import h3
from pymongo import MongoClient

db = MongoClient("mongodb://localhost:27017")["lucciole"]
ANNO = 2019
FIRENZE = "851ea20bfffffff"   # OP8a, come in Cypher
ELKMONT = "8544ca03fffffff"   # OP8b, come in Cypher
MAX_ANELLO = 15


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
        # come in homework 1 (P1, P2, Q2): conta solo se il limite del laboratorio e' sotto la soglia
        {"$match": {"$expr": {"$lte": [{"$ifNull": ["$sostanze.loq_mediano_ug_l", 1e9]},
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


print("==== OP8 (a) — Firenze, entro 3 celle")
t0 = time.perf_counter()
distanze = {c: k for k in range(4) for c in anello(FIRENZE, k)}
for r in db.misure_annuali.aggregate(superamenti(distanze)):
    print({"distanza": r["distanza"], "celle": r["celle"], "stazioni": r["stazioni"], "sostanze": sorted(r["sostanze"])})
print(f"-- {round((time.perf_counter() - t0) * 1000)} ms (anelli calcolati con H3 + pipeline)")

print("==== OP8 (b) — Elkmont, la stazione piu' vicina")
t0 = time.perf_counter()
trovato = None
for k in range(MAX_ANELLO + 1):
    risultato = list(db.misure_annuali.aggregate(superamenti({c: k for c in anello(ELKMONT, k)})))
    if risultato:
        trovato = (k, risultato[0])
        break
ms = round((time.perf_counter() - t0) * 1000)
if trovato:
    k, r = trovato
    for cella in r["celle_elenco"]:
        print({"cella_piu_vicina": cella, "distanza_in_celle": k,
               "percorso": list(h3.grid_path_cells(ELKMONT, cella)),
               "stazioni": r["stazioni_elenco"], "sostanze": sorted(r["sostanze"])})
else:
    print(f"nessuna stazione entro {MAX_ANELLO} celle")
print(f"-- {ms} ms ({(trovato[0] if trovato else MAX_ANELLO) + 1} pipeline, una per anello)")
