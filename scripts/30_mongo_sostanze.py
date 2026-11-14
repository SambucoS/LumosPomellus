"""
Carica in MongoDB la collezione `sostanze` (database `lucciole`).

Un documento per pesticida dell'elenco EEA (allegato 4 dell'indicatore sui pesticidi),
con i nomi con cui la stessa sostanza compare nel Water Quality Portal (USA).

Fonti (prodotte dagli script 05 e 09):
  processed/waterbase/sostanze_eea.csv   elenco EEA: codice CAS, nome, usi, approvazione UE, soglie EQS
  processed/wqp/sostanze_wqp.csv         abbinamento nomi WQP -> codice EEA

Scelte di modello:
  - _id = codice EEA (es. "CAS_1912-24-9"): chiave naturale e univoca, la useranno le misure come riferimento;
  - usi = array (una sostanza puo' essere insetticida e acaricida insieme);
  - ue ed eqs = sotto-documenti (dati letti sempre insieme alla sostanza: embedding);
  - un valore sconosciuto NON si scrive (niente null, niente zero): si interroga con $exists;
  - schema di validazione $jsonSchema: i documenti che non lo rispettano vengono rifiutati.

Uso (dalla cartella del progetto):
  python scripts/30_mongo_sostanze.py            # ricrea la collezione e la carica
  python scripts/30_mongo_sostanze.py --prova    # mostra due documenti senza toccare il database
"""
import argparse
import csv
from datetime import datetime

from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
COLLEZIONE = "sostanze"

# classe principale: il primo uso riconosciuto, in ordine di importanza per il progetto
CLASSI = [("insecticide", "insetticida"), ("herbicide", "erbicida"), ("fungicide", "fungicida"),
          ("acaricide", "acaricida"), ("nematicide", "nematicida"), ("metabolite", "metabolita")]
CORREZIONI_USO = {"Herbicicde": "Herbicide"}          # refusi presenti nell'allegato EEA

SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "title": "Sostanza pesticida dell'elenco EEA, con approvazione UE e soglie di qualita' delle acque",
        "required": ["_id", "nome", "usi", "classe", "insetticida"],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^(CAS|EEA)_",
                    "description": "Codice della sostanza in Waterbase: CAS_ seguito dal numero CAS, oppure codice EEA_"},
            "cas": {"bsonType": "string", "description": "Numero CAS (registro internazionale delle sostanze chimiche), se esiste"},
            "nome": {"bsonType": "string", "description": "Nome della sostanza (in inglese, come nell'elenco EEA)"},
            "usi": {"bsonType": "array", "minItems": 1, "items": {"bsonType": "string"},
                    "description": "Usi dichiarati dall'EEA (Insecticide, Herbicide, ...): una sostanza puo' averne piu' d'uno"},
            "classe": {"enum": ["insetticida", "erbicida", "fungicida", "acaricida", "nematicida", "metabolita", "altro"],
                       "description": "Classe principale usata nei confronti (insetticida se tra gli usi c'e' Insecticide)"},
            "insetticida": {"bsonType": "bool",
                            "description": "Vero se la sostanza e' usata anche come insetticida: la classe piu' rilevante per le lucciole"},
            "ue": {
                "bsonType": "object",
                "description": "Stato di approvazione nell'Unione europea (banca dati UE dei pesticidi)",
                "properties": {
                    "approvata": {"bsonType": "bool", "description": "Vero se oggi approvata nell'UE"},
                    "fino_a": {"bsonType": "date", "description": "Data di scadenza dell'approvazione"},
                },
            },
            "eqs": {
                "bsonType": "object",
                "description": "Soglie di qualita' ambientale UE (EQS), in microgrammi per litro",
                "properties": {
                    "media_annua_ug_l": {"bsonType": "double", "minimum": 0,
                                         "description": "Soglia per la media dell'anno (AA-EQS)"},
                    "massima_ug_l": {"bsonType": "double", "minimum": 0,
                                     "description": "Soglia per la singola misura (MAC-EQS)"},
                },
            },
            "nomi_usa": {"bsonType": "array", "items": {"bsonType": "string"},
                         "description": "Nomi della sostanza nel Water Quality Portal (USA), per collegare le misure WQP"},
        },
    }
}


def leggi_csv(percorso):
    with open(percorso, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def costruisci_documenti():
    sostanze = leggi_csv(ROOT / "processed" / "waterbase" / "sostanze_eea.csv")
    abbinamenti = leggi_csv(ROOT / "processed" / "wqp" / "sostanze_wqp.csv")

    nomi_usa = {}
    for r in abbinamenti:
        if r["sostanza_eea"]:
            nomi_usa.setdefault(r["sostanza_eea"], []).append(r["sostanza_nome"])

    documenti = []
    for r in sostanze:
        usi = [CORREZIONI_USO.get(u.strip(), u.strip()) for u in r["uso"].split(",") if u.strip()]
        usi_minuscolo = [u.lower() for u in usi]
        classe = next((it for en, it in CLASSI if en in usi_minuscolo), "altro")

        doc = {"_id": r["codice"], "nome": r["nome"], "usi": usi, "classe": classe,
               "insetticida": r["insetticida"] == "True"}
        if r["codice"].startswith("CAS_"):
            doc["cas"] = r["codice"][4:]

        ue = {}
        if r["approvata_ue"] in ("True", "False"):
            ue["approvata"] = r["approvata_ue"] == "True"
        if r["approvata_fino_a"]:
            ue["fino_a"] = datetime.strptime(r["approvata_fino_a"][:10], "%Y-%m-%d")   # alcune date hanno anche l'ora
        if ue:
            doc["ue"] = ue

        eqs = {}
        if r["aa_eqs_ug_l"]:
            eqs["media_annua_ug_l"] = float(r["aa_eqs_ug_l"])
        if r["mac_eqs_ug_l"]:
            eqs["massima_ug_l"] = float(r["mac_eqs_ug_l"])
        if eqs:
            doc["eqs"] = eqs

        if r["codice"] in nomi_usa:
            doc["nomi_usa"] = sorted(set(nomi_usa[r["codice"]]))
        documenti.append(doc)
    return documenti


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prova", action="store_true", help="mostra due documenti senza scrivere nel database")
    a = p.parse_args()

    documenti = costruisci_documenti()
    print(f"{len(documenti)} documenti preparati")
    if a.prova:
        from pprint import pprint
        for d in documenti:
            if d["_id"] in ("CAS_1912-24-9", "CAS_138261-41-3"):      # atrazina, imidacloprid
                pprint(d, sort_dicts=False)
        return

    from pymongo import MongoClient, ASCENDING
    db = MongoClient(URI)[DATABASE]
    db.drop_collection(COLLEZIONE)                       # lo script si puo' rieseguire da capo
    db.create_collection(COLLEZIONE, validator=SCHEMA, validationLevel="strict", validationAction="error")
    db[COLLEZIONE].insert_many(documenti)
    db[COLLEZIONE].create_index([("nome", ASCENDING)])
    db[COLLEZIONE].create_index([("nomi_usa", ASCENDING)])   # indice su array (multikey)
    print(f"Caricati {db[COLLEZIONE].count_documents({})} documenti in {DATABASE}.{COLLEZIONE}")


if __name__ == "__main__":
    main()
