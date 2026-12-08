"""Carica il campione di sample/*.json in MongoDB, con i validatori di schema/.

Uso (con MongoDB acceso, dalla cartella del repository):
  python sample/carica_sample.py                  # carica nel database `lucciole_sample`
  python sample/carica_sample.py --db lucciole    # carica nel database che gli script crud/ si aspettano

Per ogni collezione di sample/: la ricrea da zero, applica il validatore di
schema/<collezione>.json (se esiste), inserisce i documenti e ricrea gli indici elencati in
sample/indici.json (gli stessi del database completo, scritti da genera_campione.py).
Si puo' rilanciare: ogni volta riparte da zero.

Per sicurezza rifiuta di toccare una collezione con piu' di 5000 documenti:
vuol dire che il database di destinazione e' quello completo e non il campione.
(Il limite supera il campione perche' `pixel` ha i pixel in piu' delle celle di P3 e le prove delle CRUD aggiungono qualche documento;
il database completo ha centinaia di migliaia di pixel.)

Si usa Python e non `mongoimport` perche' il JSON viene letto con bson.json_util:
i tipi restano quelli originali (per esempio `peso` resta double anche quando
vale 1.0, mentre mongoimport lo leggerebbe come intero e il validatore lo rifiuterebbe).
"""
import argparse
import sys
from pathlib import Path

from bson import json_util
from pymongo import MongoClient
from pymongo.errors import BulkWriteError

RADICE = Path(__file__).resolve().parent.parent
CAMPIONE = RADICE / "sample"
SCHEMA = RADICE / "schema"
MAX_DOCUMENTI = 5000  # lascia spazio ai pixel in piu' del campione e alle prove delle CRUD, ma ferma il DB completo


def leggi_validatore(nome):
    """Restituisce il validatore di schema/<nome>.json, o None se il file non c'e'.

    Il file puo' contenere: {"validator": {...}}, un validatore completo
    ({"$jsonSchema": ...}, eventualmente con $expr / $and) oppure il solo schema
    ({"bsonType": "object", ...}).
    """
    percorso = SCHEMA / f"{nome}.json"
    if not percorso.exists():
        return None
    contenuto = json_util.loads(percorso.read_text(encoding="utf-8"))
    if "validator" in contenuto:
        return contenuto["validator"]
    if "bsonType" in contenuto or "properties" in contenuto:
        return {"$jsonSchema": contenuto}
    return contenuto


def crea_indici(db, collezioni):
    """Ricrea gli indici di sample/indici.json sulle collezioni appena caricate."""
    percorso = CAMPIONE / "indici.json"
    if not percorso.exists():
        print("Nessun sample/indici.json: indici non creati (rilancia sample/genera_campione.py).")
        return
    indici = json_util.loads(percorso.read_text(encoding="utf-8"))
    for nome, lista in indici.items():
        if nome not in collezioni:
            continue
        for ix in lista:
            chiave = [(campo, verso) for campo, verso in ix["key"]]
            try:
                db[nome].create_index(chiave, name=ix["name"], **ix.get("options", {}))
                print(f"  indice {nome}.{ix['name']}")
            except Exception as e:  # per esempio un indice unico violato dal campione
                print(f"  indice {nome}.{ix['name']} NON creato: {e}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", default="lucciole_sample", help="database di destinazione")
    parser.add_argument("--uri", default="mongodb://localhost:27017", help="connessione a MongoDB")
    args = parser.parse_args()

    # indici.json non e' una collezione: contiene gli indici, che si ricreano dopo il caricamento
    file_json = sorted(f for f in CAMPIONE.glob("*.json")
                       if not f.stem.startswith("system.") and f.stem != "indici")
    if not file_json:
        sys.exit("Nessun file in sample/: lancia prima sample/genera_campione.py")

    db = MongoClient(args.uri)[args.db]

    for f in file_json:
        presenti = db[f.stem].estimated_document_count()
        if presenti > MAX_DOCUMENTI:
            sys.exit(f"Mi fermo: {args.db}.{f.stem} ha {presenti} documenti, sembra il database "
                     f"completo e non il campione. Usa un altro nome con --db.")

    rifiutati = 0
    for f in file_json:
        nome = f.stem
        db[nome].drop()
        validatore = leggi_validatore(nome)
        if validatore:
            db.create_collection(nome, validator=validatore,
                                 validationLevel="strict", validationAction="error")
        else:
            db.create_collection(nome)

        documenti = json_util.loads(f.read_text(encoding="utf-8"))
        try:
            if documenti:
                db[nome].insert_many(documenti, ordered=False)
        except BulkWriteError as e:
            errori = e.details["writeErrors"]
            rifiutati += len(errori)
            print(f"  {nome}: {len(errori)} documenti rifiutati dal validatore, primo errore: "
                  f"{errori[0]['errmsg']}")

        note = "con validatore" if validatore else "senza validatore"
        print(f"{nome}: {db[nome].count_documents({})} documenti ({note})")

    crea_indici(db, [f.stem for f in file_json])

    print(f"\nCaricato in `{args.db}`.")
    if rifiutati:
        sys.exit(f"Attenzione: {rifiutati} documenti non sono stati inseriti.")


if __name__ == "__main__":
    main()