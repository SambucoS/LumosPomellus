"""Estrae un campione casuale di 1000 documenti per collezione dal database `lucciole`.

Uso (con MongoDB acceso):
  python sample/genera_campione.py

Scrive sample/<collezione>.json (JSON esteso di MongoDB, leggibile con mongoimport).
Le collezioni con meno di 1000 documenti vengono esportate per intero.
Il campione e' casuale: a ogni esecuzione i documenti cambiano.
"""
from pathlib import Path

from bson import json_util
from pymongo import MongoClient

MONGO_URI = "mongodb://localhost:27017"
MONGO_DB = "lucciole"
N = 1000
CARTELLA = Path(__file__).resolve().parent

NOMI = ["sostanze", "stazioni", "misure_annuali", "osservazioni", "pixel",
        "zone_turistiche", "regioni_turismo", "sforzo_insetti", "soglie_comuni"]


def main():
    db = MongoClient(MONGO_URI)[MONGO_DB]
    for nome in NOMI:
        docs = list(db[nome].aggregate([{"$sample": {"size": N}}], allowDiskUse=True))
        (CARTELLA / f"{nome}.json").write_text(
            json_util.dumps(docs, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{nome}: {len(docs)} documenti")


if __name__ == "__main__":
    main()