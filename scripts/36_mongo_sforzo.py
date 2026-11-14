"""
Carica in MongoDB la collezione `sforzo_insetti` (database `lucciole`): il denominatore di M2 (D14, D15, D24).

Un documento per esagono H3 di risoluzione 5 con osservazioni di insetti nel 2012-2023 (cubo GBIF, script 23: classe
Insecta, quadrati MGRS da 1 km con incertezza minima fino a 10 km, assegnati all'esagono che contiene il centro).

Fonte: processed/sforzo/sforzo_insetti_h3.parquet (su GitHub)

Scelte di modello:
  - _id = codice dell'esagono, lo stesso campo `cella_h3` di `osservazioni`, `stazioni` e `pixel`: le celle si
    costruiscono con $lookup sull'_id; `cella_h3_r3` (risoluzione 3) per la valutazione B;
  - anni incorporati come array (bucket, al massimo 12 elementi): {anno, osservazioni, quadrati_1km};
  - totale del periodo calcolato una volta (pattern "computed");
  - nessun perimetro: il cubo copre anche Canada e paesi europei fuori dal perimetro e non dice il paese. Il filtro
    si fa costruendo le celle (per ora: esagoni con lucciole o stazioni, D24); con i confini si aggiungera' qui
    un campo `nel_perimetro`.

Uso (dalla cartella del progetto):
  python scripts/36_mongo_sforzo.py --prova     # conteggi e un esempio, senza database
  python scripts/36_mongo_sforzo.py             # ricrea la collezione e la carica
"""
import argparse
import json
import sys
from pathlib import Path

import duckdb
import h3

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
COLLEZIONE = "sforzo_insetti"
FILE = ROOT / "processed" / "sforzo" / "sforzo_insetti_h3.parquet"

SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "title": "Sforzo di osservazione sugli insetti per esagono H3 (denominatore di M2, cubo GBIF)",
        "required": ["_id", "cella_h3_r3", "anni", "totale"],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^85[0-9a-f]{13}$",
                    "description": "Esagono H3 di risoluzione 5 (circa 250 km2): lo stesso codice di cella_h3 nelle altre collezioni"},
            "cella_h3_r3": {"bsonType": "string", "pattern": "^83[0-9a-f]{13}$",
                            "description": "Esagono madre di risoluzione 3 (circa 12.000 km2)"},
            "anni": {
                "bsonType": "array", "minItems": 1, "maxItems": 12,
                "description": "Un elemento per ogni anno 2012-2023 con osservazioni di insetti nell'esagono",
                "items": {
                    "bsonType": "object",
                    "required": ["anno", "osservazioni", "quadrati_1km"],
                    "properties": {
                        "anno": {"bsonType": "int", "minimum": 2012, "maximum": 2023, "description": "Anno"},
                        "osservazioni": {"bsonType": ["int", "long"], "minimum": 1,
                                         "description": "Osservazioni di insetti (classe Insecta) con incertezza fino a 10 km (D15)"},
                        "quadrati_1km": {"bsonType": "int", "minimum": 1,
                                         "description": "Quadrati MGRS da 1 km con osservazioni: dice quanto e' diffuso lo sforzo"},
                    },
                },
            },
            "totale": {
                "bsonType": "object",
                "description": "Totali del periodo, calcolati una volta (pattern computed)",
                "required": ["osservazioni", "anni_con_dati"],
                "properties": {"osservazioni": {"bsonType": ["int", "long"], "minimum": 1,
                                                "description": "Osservazioni di insetti nel 2012-2023"},
                               "anni_con_dati": {"bsonType": "int", "minimum": 1, "maximum": 12,
                                                 "description": "Anni con almeno un'osservazione"}},
            },
        },
    }
}


def documenti():
    righe = duckdb.sql(f"""
        select h3, anno::int anno, osservazioni_insetti::bigint n, quadrati_1km::int q
        from read_parquet('{FILE.as_posix()}') where anno between 2012 and 2023 order by h3, anno""").fetchall()
    docs, cur = [], None
    for cella, anno, n, q in righe:
        if cur is None or cur["_id"] != cella:
            cur = {"_id": cella, "cella_h3_r3": h3.cell_to_parent(cella, 3), "anni": []}
            docs.append(cur)
        cur["anni"].append({"anno": anno, "osservazioni": int(n), "quadrati_1km": q})
    for d in docs:
        d["totale"] = {"osservazioni": sum(x["osservazioni"] for x in d["anni"]), "anni_con_dati": len(d["anni"])}
    return docs


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prova", action="store_true", help="conteggi e un esempio, senza scrivere nel database")
    a = p.parse_args()
    docs = documenti()
    tot = sum(d["totale"]["osservazioni"] for d in docs)
    print(f"{len(docs):,} esagoni, {sum(len(d['anni']) for d in docs):,} esagono-anno, {tot:,} osservazioni di insetti")
    if a.prova:
        from pprint import pprint
        pprint(docs[0], sort_dicts=False, width=110)
        return

    from pymongo import MongoClient, ASCENDING
    db = MongoClient(URI)[DATABASE]
    db.drop_collection(COLLEZIONE)
    db.create_collection(COLLEZIONE, validator=SCHEMA, validationLevel="strict", validationAction="error")
    for i in range(0, len(docs), 10_000):
        db[COLLEZIONE].insert_many(docs[i:i + 10_000], ordered=False)
    db[COLLEZIONE].create_index([("cella_h3_r3", ASCENDING)])
    db[COLLEZIONE].create_index([("anni.anno", ASCENDING)])
    f = ROOT / "mongodb" / "schemi" / f"{COLLEZIONE}.json"
    f.write_text(json.dumps({"collezione": COLLEZIONE, "script": "scripts/36_mongo_sforzo.py",
                             "validationLevel": "strict", "validationAction": "error", "validator": SCHEMA},
                            indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Caricati {db[COLLEZIONE].count_documents({}):,} documenti in {DATABASE}.{COLLEZIONE}; "
          f"schema in {f.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
