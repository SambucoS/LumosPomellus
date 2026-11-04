"""
Carica in MongoDB il turismo (database `lucciole`), dalle tabelle di processed/turismo/ (script 13):

  - `zone_turistiche`: un documento per parco NPS (circa 400) e per zona nota per le lucciole. I parchi hanno le
    visite annuali; le zone con lucciole hanno in piu' la fonte che lo dice, la posizione, l'esagono H3 e il pixel
    Black Marble. Un parco con lucciole e' un documento solo, con entrambe le parti;
  - `regioni_turismo`: un documento per regione NUTS 2, con le notti nelle strutture ricettive per anno (Eurostat).
    Il collegamento con gli esagoni si aggiunge quando ci saranno i confini delle regioni.

Scelte di modello:
  - _id leggibili: il nome del parco come lo scrive l'NPS (con il nome attuale per i parchi rinominati) e il codice
    NUTS 2 della regione;
  - visite e notti incorporate come array per anno (insieme piccolo e limitato: al massimo 12 anni);
  - documenti non uniformi: solo le zone con lucciole hanno `lucciole`, `posizione`, `cella_h3` e `pixel`; solo i
    parchi NPS hanno `visite` e `tipo_unita`;
  - validazione condizionale: se `nota_per_lucciole` e' vero, fonte, link e posizione sono obbligatori (anyOf).
    Una zona senza fonte non puo' entrare: e' la regola dell'elenco fatto a mano;
  - un valore sconosciuto non si scrive; per Eurostat il codice del valore (stimato, poco affidabile, interruzione
    di serie, riservato) resta accanto al numero, e un valore mancante non diventa zero;
  - le regioni "extra-regio" (codici che finiscono in ZZ) non sono luoghi e non entrano.

Uso (dalla cartella del progetto):
  python scripts/35_mongo_turismo.py --prova     # conteggi ed esempi, senza scrivere
  python scripts/35_mongo_turismo.py             # ricrea le due collezioni e le carica (2012-2023)
"""
import argparse
import json

import pandas as pd

from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
TUR = ROOT / "processed" / "turismo"

PUNTO = {
    "bsonType": "object",
    "required": ["type", "coordinates"],
    "properties": {
        "type": {"enum": ["Point"]},
        "coordinates": {"bsonType": "array", "minItems": 2, "maxItems": 2, "items": {"bsonType": "double"}},
    },
}
SCHEMA_ZONE = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "paese", "nota_per_lucciole"],
        "properties": {
            "_id": {"bsonType": "string", "minLength": 2},
            "paese": {"bsonType": "string"},
            "nota_per_lucciole": {"bsonType": "bool"},
            "tipo_unita": {"bsonType": "string"},                  # NP, NS, NRA, PKWY... (solo parchi NPS)
            "posizione": PUNTO,
            "cella_h3": {"bsonType": "string", "pattern": "^85[0-9a-f]{13}$"},
            "pixel": {"bsonType": "string", "pattern": "^h[0-3][0-9]v[01][0-9]_[0-9]{4}_[0-9]{4}$"},
            "lucciole": {
                "bsonType": "object",
                "required": ["fonte", "url_fonte"],
                "properties": {"fonte": {"bsonType": "string", "minLength": 3},
                               "url_fonte": {"bsonType": "string", "pattern": "^https?://"}},
            },
            "visite": {
                "bsonType": "array", "minItems": 1, "maxItems": 30,
                "items": {
                    "bsonType": "object",
                    "required": ["anno", "visite"],
                    "properties": {
                        "anno": {"bsonType": "int", "minimum": 2000, "maximum": 2030},
                        "visite": {"bsonType": ["int", "long"], "minimum": 0},
                        "posizione_classifica": {"bsonType": "int", "minimum": 1},
                    },
                },
            },
        },
        # se la zona e' dichiarata nota per le lucciole, fonte e posizione sono obbligatorie
        "anyOf": [
            {"properties": {"nota_per_lucciole": {"enum": [False]}}},
            {"properties": {"nota_per_lucciole": {"enum": [True]}}, "required": ["lucciole", "posizione"]},
        ],
    }
}
SCHEMA_REGIONI = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "paese", "notti"],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^[A-Z]{2}[A-Z0-9]{2}$"},
            "paese": {"bsonType": "string", "minLength": 2, "maxLength": 2},
            "notti": {
                "bsonType": "array", "minItems": 1, "maxItems": 30,
                "items": {
                    "bsonType": "object",
                    "required": ["anno"],
                    "properties": {
                        "anno": {"bsonType": "int", "minimum": 1990, "maximum": 2030},
                        "notti": {"bsonType": ["int", "long"], "minimum": 0},
                        "codice": {"bsonType": "string", "pattern": "^[a-z:]{1,4}$"},   # OBS_FLAG di Eurostat
                    },
                },
            },
        },
    }
}


def tipo_unita(nome):
    """La sigla finale del nome NPS (es. 'NP', 'NRA', 'NP & PRES')."""
    parti = nome.split()
    coda = []
    while parti and (parti[-1].isupper() or parti[-1] == "&"):
        coda.insert(0, parti.pop())
    return " ".join(coda) or None


def compatto(d):
    return {k: v for k, v in d.items() if v is not None and v != [] and v != {}}


def documenti_zone(da, a):
    nps = pd.read_parquet(TUR / "nps_visite.parquet")
    zone = pd.read_parquet(TUR / "zone_lucciole.parquet")
    docs = {}
    for nome, g in nps.groupby("zona"):                      # "zona" = nome attuale del parco (alias risolti)
        g = g[g.anno.between(da, a)].sort_values("anno")
        docs[nome] = compatto({
            "_id": nome, "paese": "USA", "nota_per_lucciole": False, "tipo_unita": tipo_unita(nome),
            "visite": [compatto({"anno": int(r.anno), "visite": int(r.visite),
                                 "posizione_classifica": int(r.posizione_classifica)})
                       for r in g.itertuples() if pd.notna(r.visite)],
        })
    for r in zone.itertuples():
        d = docs.setdefault(r.zona, {"_id": r.zona, "paese": r.paese})
        d.update({
            "paese": r.paese, "nota_per_lucciole": True,
            "lucciole": {"fonte": r.fonte, "url_fonte": r.url_fonte},
            "posizione": {"type": "Point", "coordinates": [float(r.lon), float(r.lat)]},
            "cella_h3": r.cella_h3, "pixel": r.pixel,
        })
    return list(docs.values())


def documenti_regioni(da, a):
    eu = pd.read_parquet(TUR / "eurostat_notti_nuts2.parquet")
    eu = eu[eu.anno.between(da, a) & ~eu.nuts2.str.endswith("ZZ")]
    docs = []
    for nuts2, g in eu.sort_values("anno").groupby("nuts2"):
        notti = [compatto({"anno": int(r.anno),
                           "notti": int(r.notti) if pd.notna(r.notti) else None,
                           "codice": r.codice if isinstance(r.codice, str) else None})
                 for r in g.itertuples()]
        docs.append({"_id": nuts2, "paese": g.paese.iloc[0], "notti": notti})
    return docs


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--da", type=int, default=2012)
    p.add_argument("--a", type=int, default=2023)
    p.add_argument("--prova", action="store_true", help="conteggi ed esempi, senza scrivere nel database")
    a = p.parse_args()

    zone, regioni = documenti_zone(a.da, a.a), documenti_regioni(a.da, a.a)
    note = [d for d in zone if d["nota_per_lucciole"]]
    print(f"zone_turistiche: {len(zone)} documenti ({len(note)} note per le lucciole, "
          f"{sum('visite' in d for d in zone)} con visite NPS)")
    print(f"regioni_turismo: {len(regioni)} regioni NUTS 2 in {len({d['paese'] for d in regioni})} paesi")
    if a.prova:
        from pprint import pprint
        for d in note[:1] + [d for d in zone if not d["nota_per_lucciole"]][:1] + regioni[:1]:
            d = dict(d)
            for k in ("visite", "notti"):
                if k in d and len(d[k]) > 3:
                    d[k] = d[k][:3] + [f"... altri {len(d[k]) - 3} anni"]
            pprint(d, sort_dicts=False, width=110)
        print("Prova: nulla scritto nel database.")
        return

    from pymongo import MongoClient, ASCENDING, GEOSPHERE
    db = MongoClient(URI)[DATABASE]
    for nome, schema, docs in (("zone_turistiche", SCHEMA_ZONE, zone), ("regioni_turismo", SCHEMA_REGIONI, regioni)):
        db.drop_collection(nome)
        db.create_collection(nome, validator=schema, validationLevel="strict", validationAction="error")
        db[nome].insert_many(docs, ordered=False)
        f = ROOT / "mongodb" / "schemi" / f"{nome}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"collezione": nome, "script": "scripts/35_mongo_turismo.py",
                                 "validationLevel": "strict", "validationAction": "error", "validator": schema},
                                indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Caricati {db[nome].count_documents({}):,} documenti in {DATABASE}.{nome}; schema in "
              f"{f.relative_to(ROOT)}")
    db.zone_turistiche.create_index([("posizione", GEOSPHERE)])
    db.zone_turistiche.create_index([("nota_per_lucciole", ASCENDING)])
    db.zone_turistiche.create_index([("cella_h3", ASCENDING)], sparse=True)
    db.regioni_turismo.create_index([("paese", ASCENDING)])


if __name__ == "__main__":
    main()