"""
Schemi di validazione delle collezioni MongoDB: controllo, aggiornamento senza ricaricare, esportazione.

Ogni script di caricamento (30-36) definisce lo schema della sua collezione ($jsonSchema, con title e description
per ogni campo, piu' eventuali controlli $expr tra campi diversi). Questo script li raccoglie tutti e:
  - controlla quanti documenti gia' caricati NON rispettano lo schema (query con $nor sul validatore);
  - con --applica, sostituisce lo schema nelle collezioni esistenti con collMod: i dati non si ricaricano
    (utile quando cambiano solo descrizioni o vincoli compatibili con i documenti presenti);
  - esporta ogni schema in mongodb/schemi/<collezione>.json, la copia leggibile per la relazione;
  - con --dizionario, scrive docs/dizionario_dati.md: per ogni collezione una tabella campo, tipo, obbligatorio,
    descrizione, generata dalle description degli schemi.

Uso (dalla cartella del progetto, MongoDB acceso):
  python scripts/37_mongo_schemi.py                  # controllo ed esportazione, senza toccare le collezioni
  python scripts/37_mongo_schemi.py --applica        # anche collMod sulle collezioni
  python scripts/37_mongo_schemi.py --dizionario     # anche il dizionario dei dati
  python scripts/37_mongo_schemi.py --senza-mongo --dizionario   # solo file, senza database
"""
import argparse
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"

# collezione -> (script, nome della variabile con lo schema)
SCHEMI = {
    "sostanze": ("30_mongo_sostanze", "SCHEMA"),
    "stazioni": ("31_mongo_stazioni", "SCHEMA"),
    "misure_annuali": ("32_mongo_misure_annuali", "SCHEMA"),
    "osservazioni": ("33_mongo_osservazioni", "SCHEMA"),
    "pixel": ("34_mongo_pixel", "SCHEMA"),
    "zone_turistiche": ("35_mongo_turismo", "SCHEMA_ZONE"),
    "regioni_turismo": ("35_mongo_turismo", "SCHEMA_REGIONI"),
    "sforzo_insetti": ("36_mongo_sforzo", "SCHEMA"),
}


def carica_schemi():
    out = {}
    for coll, (modulo, var) in SCHEMI.items():
        try:
            out[coll] = (modulo, getattr(importlib.import_module(modulo), var))
        except Exception as e:                       # una dipendenza mancante non deve fermare le altre
            print(f"  {coll}: schema non letto da {modulo}.py ({type(e).__name__}: {e})")
    return out


def tipo(p):
    if "enum" in p:
        return "uno tra: " + ", ".join(str(x) for x in p["enum"])
    t = p.get("bsonType", p.get("type", ""))
    return " o ".join(t) if isinstance(t, list) else str(t)


def righe(props, richiesti, prefisso=""):
    for nome, p in props.items():
        yield (prefisso + nome, tipo(p), "sì" if nome in richiesti else "", p.get("description", ""))
        if "properties" in p:
            yield from righe(p["properties"], p.get("required", []), prefisso + nome + ".")
        items = p.get("items")
        if isinstance(items, dict) and "properties" in items:
            yield from righe(items["properties"], items.get("required", []), prefisso + nome + "[].")


def dizionario(schemi):
    md = ["# Dizionario dei dati (database `lucciole`)", "",
          "Generato da `scripts/37_mongo_schemi.py` dalle `description` degli schemi di validazione: per cambiare "
          "un testo si modifica lo schema nello script di caricamento, non questo file.", ""]
    for coll, (modulo, schema) in schemi.items():
        js = schema["$jsonSchema"]
        md += [f"## `{coll}`", "", js.get("title", ""), "", f"Script: `scripts/{modulo}.py`", "",
               "| Campo | Tipo | Obbligatorio | Descrizione |", "|---|---|---|---|"]
        for campo, t, obbl, descr in righe(js["properties"], js.get("required", [])):
            md.append(f"| `{campo}` | {t} | {obbl} | {descr.replace('|', '/')} |")
        if "$expr" in schema:
            md += ["", "Controllo aggiuntivo con `$expr` (rapporti tra campi diversi dello stesso documento): "
                       "vedi lo script."]
        md.append("")
    f = ROOT / "docs" / "dizionario_dati.md"
    f.write_text("\n".join(md), encoding="utf-8")
    print(f"Scritto {f.relative_to(ROOT)}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--applica", action="store_true", help="aggiorna lo schema delle collezioni con collMod")
    p.add_argument("--dizionario", action="store_true", help="scrive docs/dizionario_dati.md")
    p.add_argument("--senza-mongo", action="store_true", help="solo esportazione e dizionario")
    a = p.parse_args()
    schemi = carica_schemi()

    db = None
    if not a.senza_mongo:
        from pymongo import MongoClient
        db = MongoClient(URI, serverSelectionTimeoutMS=3000)[DATABASE]
        presenti = set(db.list_collection_names())
    for coll, (modulo, schema) in schemi.items():
        if db is not None:
            if coll not in presenti:
                print(f"  {coll}: collezione assente, salto il controllo")
            else:
                non_validi = db[coll].count_documents({"$nor": [schema]})
                print(f"  {coll}: {db[coll].estimated_document_count():,} documenti, non conformi allo schema: "
                      f"{non_validi:,}")
                if a.applica:
                    if non_validi:
                        print(f"    collMod NON eseguito: prima correggere i documenti o lo schema")
                    else:
                        db.command({"collMod": coll, "validator": schema,
                                    "validationLevel": "strict", "validationAction": "error"})
                        print("    schema aggiornato (collMod)")
        f = ROOT / "mongodb" / "schemi" / f"{coll}.json"
        f.write_text(json.dumps({"collezione": coll, "script": f"scripts/{modulo}.py", "validationLevel": "strict",
                                 "validationAction": "error", "validator": schema},
                                indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    print(f"Schemi esportati in mongodb/schemi/ ({len(schemi)})")
    if a.dizionario:
        dizionario(schemi)


if __name__ == "__main__":
    main()
