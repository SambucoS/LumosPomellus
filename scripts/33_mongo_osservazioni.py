"""
Carica in MongoDB la collezione `osservazioni` (database `lucciole`).

Un documento per record di lucciola: le presenze GBIF (Lampyridae, USA ed Europa) e i rilievi di Firefly Watch
(USA), dalla tabella prodotta dalla pulizia unica (scripts/11_lucciole_pulizia.py, decisioni D13-D16).

Fonte: processed/lucciole/osservazioni.parquet

Scelte di modello:
  - una sola collezione per due fonti con struttura diversa: campi comuni (fonte, tipo, area, paese, posizione,
    data, presente, nel_perimetro, uso) piu' un sotto-documento proprio della fonte: `gbif` (taxon, dataset,
    osservatore pseudonimo) oppure `rilievo` (protocollo, sito, conteggio, habitat e pratiche del giardino).
    La validazione controlla i campi comuni e la forma dei due sotto-documenti (documenti eterogenei);
  - _id leggibile: "GBIF:<gbifID>", "FFW1:<sito>:<data>:<n>", "FFW2:<observationID>";
  - posizione GeoJSON (Point, [lon, lat]) con indice 2dsphere; assente se le coordinate mancano;
  - celle H3 (D24): `cella_h3` di risoluzione 5 solo con incertezza fino a 10 km (D15), `cella_h3_r3` di risoluzione 3
    per ogni record con posizione. MongoDB non calcola H3: il codice scritto qui permette di costruire le celle
    con $group e $lookup dentro il database, come per `stazioni` e `pixel`;
  - data come tipo `date` solo se nota al giorno; anno e mese restano anche quando il giorno manca;
  - `uso` riassume le regole di conteggio, per non ripeterle in ogni query:
      * risoluzione_5: entra nelle celle H3 di risoluzione 5 (incertezza fino a 10 km, D15);
      * evento: conta come un evento di osservazione (rappresentante del suo gruppo di doppioni, D14);
      * m2: conta nella quota di lucciole sugli insetti, con gli stessi filtri del cubo dello sforzo (D14) e
        incertezza fino a 10 km, la stessa soglia dello script 23 (D15);
  - doppioni: `doppione` = {gruppo, rappresentante} solo per i record che fanno parte di un gruppo;
  - un valore sconosciuto non si scrive (niente null); `problemi` solo se ce ne sono;
  - nessun record nel perimetro viene scartato: i casi dubbi si escludono nelle query con `problemi` e `uso`.
    I record fuori perimetro (Alaska, Hawaii, Russia, Ucraina, Bielorussia, Georgia, Canada per Firefly Watch)
    restano con nel_perimetro: false, come nelle stazioni (D4).

Uso (dalla cartella del progetto):
  python scripts/33_mongo_osservazioni.py --prova    # conteggi, verifica dello schema e due esempi, senza database
  python scripts/33_mongo_osservazioni.py            # ricrea la collezione e la carica
"""
import argparse
import math
from datetime import datetime

import h3
import pandas as pd

from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
COLLEZIONE = "osservazioni"
FILE = ROOT / "processed" / "lucciole" / "osservazioni.parquet"
LOTTO = 10_000

PUNTO = {
    "bsonType": "object",
    "description": "Punto in GeoJSON: coordinates = [longitudine, latitudine], gradi WGS84",
    "required": ["type", "coordinates"],
    "properties": {
        "type": {"enum": ["Point"], "description": "Tipo di geometria GeoJSON: sempre Point"},
        "coordinates": {"bsonType": "array", "minItems": 2, "maxItems": 2, "items": {"bsonType": "double"},
                                    "description": "[longitudine, latitudine] in gradi"},
    },
}
SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "title": "Osservazione di lucciole: presenza GBIF o rilievo Firefly Watch (pulizia unica, script 11)",
        "required": ["_id", "fonte", "tipo", "area", "nel_perimetro", "uso"],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^(GBIF|FFW1|FFW2):",
                    "description": "Codice unico: GBIF: e il codice GBIF, oppure FFW1:/FFW2: e sito, data e ora del rilievo"},
            "fonte": {"enum": ["GBIF", "Firefly Watch"],
                      "description": "Banca dati di provenienza; dice quale sotto-documento c'e' (gbif o rilievo)"},
            "tipo": {"enum": ["presenza", "rilievo"],
                     "description": "presenza: lucciola vista (GBIF); rilievo: serata di osservazione con o senza lucciole (D16)"},
            "area": {"enum": ["Europa", "USA"], "description": "Area di studio (D3, D4, D13)"},
            "paese": {"bsonType": "string", "minLength": 2, "maxLength": 2,
                      "description": "Paese, codice ISO a due lettere (Grecia GR, Regno Unito GB, come in GBIF)"},
            "stato": {"bsonType": "string", "description": "Stato USA o regione europea, come indicato dalla fonte"},
            "contea": {"bsonType": "object", "description": "Contea o provincia",
                       "properties": {"nome": {"bsonType": "string", "description": "Nome"},
                                      "gadm": {"bsonType": "string", "description": "Codice GADM dell'unita' amministrativa"}}},
            "posizione": PUNTO,
            "cella_h3": {"bsonType": "string", "pattern": "^85[0-9a-f]{13}$",
                         "description": "Esagono H3 di risoluzione 5 (circa 250 km2); solo con incertezza fino a 10 km (D15)"},
            "cella_h3_r3": {"bsonType": "string", "pattern": "^83[0-9a-f]{13}$",
                            "description": "Esagono H3 di risoluzione 3 (circa 12.000 km2), per ogni record con posizione"},
            "pixel": {"bsonType": "string",
                      "description": "Pixel Black Marble che contiene l'osservazione (_id in pixel); scritto dallo script 34"},
            "incertezza_m": {"bsonType": "double", "minimum": 0,
                             "description": "Incertezza della posizione dichiarata dalla fonte, in metri"},
            "data": {"bsonType": "date", "description": "Data dell'osservazione, solo se nota al giorno"},
            "anno": {"bsonType": "int", "minimum": 1500, "maximum": 2026,
                     "description": "Anno dell'osservazione (gli esemplari di museo arrivano al 1600)"},
            "mese": {"bsonType": "int", "minimum": 1, "maximum": 12, "description": "Mese, se noto"},
            "presente": {"bsonType": "bool",
                         "description": "Vero se sono state viste lucciole (per i rilievi puo' essere falso)"},
            "nel_perimetro": {"bsonType": "bool", "description": "Vero se l'osservazione e' nell'area di studio"},
            "uso": {
                "bsonType": "object",
                "description": "In quali analisi conta il record",
                "required": ["risoluzione_5", "evento", "m2"],
                "properties": {
                    "risoluzione_5": {"bsonType": "bool",
                                      "description": "Entra nelle celle di risoluzione 5 (incertezza fino a 10 km, D15)"},
                    "evento": {"bsonType": "bool",
                               "description": "Conta come evento: non e' un doppione, o ne e' il rappresentante (D14)"},
                    "m2": {"bsonType": "bool",
                           "description": "Conta per la quota di lucciole sugli insetti (stessi filtri del cubo, D14, D15)"},
                },
            },
            "coordinate_generalizzate": {"bsonType": "bool",
                                         "description": "Vero se la posizione e' stata spostata o arrotondata dall'editore"},
            "doppione": {"bsonType": "object",
                         "description": "Solo se il record ha doppioni (stesso taxon, giorno e luogo, D14)",
                         "required": ["gruppo", "rappresentante"],
                         "properties": {"gruppo": {"bsonType": "string", "pattern": "^GBIF:",
                                                   "description": "Codice del gruppo di doppioni"},
                                        "rappresentante": {"bsonType": "bool",
                                                           "description": "Vero per il record che rappresenta il gruppo"}}},
            "problemi": {"bsonType": "array", "minItems": 1, "items": {"bsonType": "string"},
                         "description": "Anomalie trovate nella pulizia (incertezza_alta, data_senza_giorno, ...)"},
            "gbif": {
                "bsonType": "object",
                "description": "Solo GBIF: tassonomia, provenienza e licenza del record",
                "required": ["tipo_record", "dataset"],
                "properties": {
                    "specie": {"bsonType": "string", "description": "Specie"},
                    "genere": {"bsonType": "string", "description": "Genere"},
                    "rango": {"bsonType": "string", "description": "Livello di identificazione (SPECIES, GENUS, ...)"},
                    "taxon": {"bsonType": "string", "description": "Codice del taxon in GBIF"},
                    "nome_accettato": {"bsonType": "string", "description": "Nome scientifico accettato, con autore"},
                    "tipo_record": {"bsonType": "string",
                                    "description": "Tipo di record (HUMAN_OBSERVATION, PRESERVED_SPECIMEN, ...)"},
                    "individui": {"bsonType": "double", "minimum": 0, "description": "Numero di individui, se dichiarato"},
                    "stadio": {"bsonType": "string", "description": "Stadio di vita (Adult, Larva, ...)"},
                    "dataset": {"bsonType": "string", "description": "Codice del dataset di origine"},
                    "nome_dataset": {"bsonType": "string", "description": "Nome del dataset"},
                    "editore": {"bsonType": "string", "description": "Ente che pubblica il dataset"},
                    "licenza": {"bsonType": "string", "description": "Licenza del record (CC0, CC BY, ...)"},
                    "osservatore": {"bsonType": "string", "pattern": "^oss_[0-9a-f]{12}$",
                                    "description": "Pseudonimo dell'osservatore (il nome non e' conservato)"},
                },
            },
            "rilievo": {
                "bsonType": "object",
                "description": "Solo Firefly Watch: protocollo, sito e condizioni della serata",
                "required": ["protocollo", "sito"],
                "properties": {
                    "protocollo": {"enum": ["FFW 2008-2016", "FFW 2018-2023"],
                                   "description": "Versione del protocollo Firefly Watch"},
                    "sito": {"bsonType": "string", "pattern": "^FFW[12]:", "description": "Codice del sito del volontario"},
                    "conteggio_codice": {"bsonType": "int", "minimum": 0, "maximum": 5,
                                         "description": "Classe di lucciole contate, come codice da 0 a 5"},
                    "conteggio_classe": {"enum": ["0", "1-5", "6-10", "11-25", ">25"],
                                         "description": "Lucciole contate nella serata, per classi"},
                    "temperatura_f": {"bsonType": "double", "description": "Temperatura della serata, in gradi Fahrenheit"},
                    "habitat": {"bsonType": "string", "description": "Habitat del sito dichiarato dal volontario"},
                    "sfalcio": {"bsonType": "string", "description": "Frequenza dello sfalcio dell'erba"},
                    "fertilizzanti": {"bsonType": "string", "description": "Uso di fertilizzanti nel sito"},
                    "diserbanti": {"bsonType": "string", "description": "Uso di diserbanti nel sito"},
                    "pesticidi": {"bsonType": "string", "description": "Uso di pesticidi nel sito"},
                    "luce_artificiale": {"bsonType": "string",
                                         "description": "Luce artificiale dichiarata dal volontario (Nessuna, lontana, vicina, dentro l'habitat)"},
                },
            },
        },
    }
}


def valore(x):
    """None per i valori mancanti (NaN, NA, stringa vuota), altrimenti il valore in un tipo nativo."""
    if x is None or x is pd.NA:
        return None
    if isinstance(x, float) and math.isnan(x):
        return None
    if isinstance(x, str) and not x.strip():
        return None
    if hasattr(x, "item"):
        return x.item()
    return x


def compatto(d):
    """Toglie le chiavi senza valore: un valore sconosciuto non si scrive."""
    return {k: v for k, v in d.items() if v is not None and v != {} and v != []}


def documento(r):
    lat, lon = valore(r["lat"]), valore(r["lon"])
    anno, mese, giorno = valore(r["anno"]), valore(r["mese"]), valore(r["giorno"])
    data = None
    if anno and mese and giorno:
        try:
            data = datetime(int(anno), int(mese), int(giorno))
        except ValueError:
            data = None
    presente = valore(r["presente"])
    ha_posizione = lat is not None and lon is not None and -180 <= lon <= 180 and -90 <= lat <= 90
    doc = {
        "_id": r["id"], "fonte": r["fonte"], "tipo": r["tipo"], "area": r["area"],
        "paese": valore(r["paese"]), "stato": valore(r["stato"]),
        "contea": compatto({"nome": valore(r["contea"]), "gadm": valore(r["contea_gadm"])}) or None,
        "posizione": ({"type": "Point", "coordinates": [float(lon), float(lat)]}
                      if ha_posizione else None),
        "cella_h3": (h3.latlng_to_cell(lat, lon, 5)
                     if ha_posizione and not valore(r["incertezza_alta"]) else None),
        "cella_h3_r3": h3.latlng_to_cell(lat, lon, 3) if ha_posizione else None,
        "incertezza_m": float(valore(r["incertezza_m"])) if valore(r["incertezza_m"]) is not None else None,
        "data": data,
        "anno": int(anno) if anno is not None else None,
        "mese": int(mese) if mese is not None else None,
        "presente": bool(presente) if presente is not None else None,
        "nel_perimetro": bool(r["nel_perimetro"]),
        "uso": {
            "risoluzione_5": bool(r["nel_perimetro"] and lat is not None and not valore(r["incertezza_alta"])),
            "evento": bool(r["rappresentante"]),
            "m2": bool(r["conta_come_cubo"]) and not valore(r["incertezza_alta"]),   # stessa soglia del cubo (D15)
        },
        "coordinate_generalizzate": True if valore(r["coordinate_generalizzate"]) else None,
        "doppione": ({"gruppo": r["gruppo_doppione"], "rappresentante": bool(r["rappresentante"])}
                     if valore(r["gruppo_doppione"]) else None),
        "problemi": list(r["problemi"]) if r["problemi"] is not None and len(r["problemi"]) else None,
    }
    if r["fonte"] == "GBIF":
        ind = valore(r["individui"])
        doc["gbif"] = compatto({
            "specie": valore(r["specie"]), "genere": valore(r["genere"]), "rango": valore(r["rango"]),
            "taxon": valore(r["taxon_gbif"]), "nome_accettato": valore(r["nome_accettato"]),
            "tipo_record": valore(r["tipo_record"]),
            "individui": float(ind) if ind is not None and ind >= 0 else None,
            "stadio": valore(r["stadio"]), "dataset": valore(r["dataset"]),
            "nome_dataset": valore(r["nome_dataset"]), "editore": valore(r["editore"]),
            "licenza": valore(r["licenza"]), "osservatore": valore(r["osservatore"]),
        })
    else:
        cod = valore(r["conteggio_codice"])
        doc["rilievo"] = compatto({
            "protocollo": r["protocollo"], "sito": r["sito"],
            "conteggio_codice": int(cod) if cod is not None else None,
            "conteggio_classe": valore(r["conteggio_classe"]),
            "temperatura_f": float(valore(r["temperatura_f"])) if valore(r["temperatura_f"]) is not None else None,
            "habitat": valore(r["habitat"]), "sfalcio": valore(r["sfalcio"]),
            "fertilizzanti": valore(r["fertilizzanti"]), "diserbanti": valore(r["diserbanti"]),
            "pesticidi": valore(r["pesticidi"]), "luce_artificiale": valore(r["luce_artificiale"]),
        })
    return compatto(doc)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prova", action="store_true", help="conteggi ed esempi, senza scrivere nel database")
    a = p.parse_args()

    df = pd.read_parquet(FILE)
    print(f"Lette {len(df):,} righe da {FILE.relative_to(ROOT)}")
    documenti = [documento(r) for r in df.to_dict("records")]
    ids = [d["_id"] for d in documenti]
    print(f"  {len(documenti):,} documenti, {len(set(ids)):,} _id distinti")
    if len(set(ids)) != len(ids):
        raise SystemExit("Ci sono _id ripetuti: controllare la pulizia (script 11)")
    conta = pd.Series([f"{d['fonte']} {d['area']}" for d in documenti]).value_counts().to_dict()
    print("  per fonte e area:", conta)
    print("  con posizione:", sum("posizione" in d for d in documenti),
          "| nel perimetro:", sum(d["nel_perimetro"] for d in documenti))

    if a.prova:
        from pprint import pprint
        pprint(next(d for d in documenti if d["fonte"] == "GBIF" and "doppione" in d), sort_dicts=False)
        pprint(next(d for d in documenti if d["fonte"] == "Firefly Watch" and d.get("presente") is False),
               sort_dicts=False)
        print("Prova: nulla scritto nel database.")
        return

    from pymongo import MongoClient, ASCENDING, GEOSPHERE
    db = MongoClient(URI)[DATABASE]
    db.drop_collection(COLLEZIONE)
    db.create_collection(COLLEZIONE, validator=SCHEMA, validationLevel="strict", validationAction="error")
    for i in range(0, len(documenti), LOTTO):
        db[COLLEZIONE].insert_many(documenti[i:i + LOTTO], ordered=False)
    c = db[COLLEZIONE]
    c.create_index([("posizione", GEOSPHERE)])
    c.create_index([("cella_h3", ASCENDING), ("anno", ASCENDING)], sparse=True)
    c.create_index([("cella_h3_r3", ASCENDING), ("anno", ASCENDING)], sparse=True)
    c.create_index([("area", ASCENDING), ("anno", ASCENDING)])
    c.create_index([("fonte", ASCENDING), ("anno", ASCENDING)])
    c.create_index([("gbif.specie", ASCENDING)])
    c.create_index([("rilievo.sito", ASCENDING), ("data", ASCENDING)])
    c.create_index([("doppione.gruppo", ASCENDING)], sparse=True)
    print(f"Caricati {c.count_documents({}):,} documenti in {DATABASE}.{COLLEZIONE}")


if __name__ == "__main__":
    main()
