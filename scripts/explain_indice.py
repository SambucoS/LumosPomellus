"""Esegue un explain("executionStats") di una find e lo salva in un file JSON.

Uso: python scripts/explain_indice.py <collezione> '<filtro JSON>' <file_di_uscita>
"""
import json
import sys

from pymongo import MongoClient

collezione, filtro, uscita = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3]
db = MongoClient("mongodb://localhost:27017")["lucciole"]
r = db.command({"explain": {"find": collezione, "filter": filtro}, "verbosity": "executionStats"})
with open(uscita, "w", encoding="utf-8") as f:
    json.dump(r, f, indent=2, default=str)

es = r["executionStats"]
s = es["executionStages"]
while "inputStage" in s:          # scende fino allo stage che legge davvero (IXSCAN o COLLSCAN)
    s = s["inputStage"]
print(s["stage"], "| documenti letti:", es["totalDocsExamined"], "| chiavi:", es["totalKeysExamined"],
      "| restituiti:", es["nReturned"], "|", es["executionTimeMicros"] / 1000, "ms")