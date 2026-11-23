"""
Carica in MongoDB il turismo (database `lucciole`), dalle tabelle di processed/turismo/ (script 13):

  - `zone_turistiche`: un documento per unita' del National Park System (circa 400: parchi, ma anche siti storici,
    memoriali, strade panoramiche, sentieri) e per zona nota per le lucciole. Le unita' NPS hanno le visite
    annuali, il tipo (sigla, nome per esteso, categoria) e le celle H3 del loro confine; le zone con lucciole hanno
    in piu' la fonte che lo dice, il punto, l'esagono H3 e il pixel Black Marble del punto. Un'unita' con lucciole
    e' un documento solo, con entrambe le parti;
  - `regioni_turismo`: un documento per regione NUTS 2, con le notti nelle strutture ricettive per anno (Eurostat)
    e le celle H3 del confine.

Celle (script 15, stesso metodo dei corpi idrici dello script 14): `celle` = esagoni H3 di risoluzione 5 coperti
dal confine, con il peso = quota della superficie. Visite o notti di una cella = valore dell'anno x peso. Le zone
note per le lucciole senza confine NPS hanno una cella sola, quella del punto, con peso 1. Si collega con `pixel`,
`stazioni` e `misure_annuali` su `celle.h3` (o `celle.h3_r3`).

Scelte di modello:
  - _id leggibili: il nome del parco come lo scrive l'NPS (con il nome attuale per i parchi rinominati) e il codice
    NUTS 2 della regione;
  - visite e notti incorporate come array per anno (insieme piccolo e limitato: al massimo 12 anni);
  - documenti non uniformi: solo le zone con lucciole hanno `lucciole`, `cella_h3` e `pixel`; solo le unita' NPS
    hanno `visite`, `codice_nps` e `tipo_unita`; `posizione` e' il punto della fonte per le zone con lucciole, un
    punto interno al confine per le altre;
  - `tipo_unita.categoria` (naturale, storico, lineare, misto) serve a filtrare l'analisi: le visite a un memoriale
    in citta' non sono la stessa pressione delle visite a un parco naturale;
  - validazione condizionale: se `nota_per_lucciole` e' vero, fonte, link e posizione sono obbligatori (anyOf).
    Una zona senza fonte non puo' entrare: e' la regola dell'elenco fatto a mano;
  - un valore sconosciuto non si scrive; per Eurostat il codice del valore (stimato, poco affidabile, interruzione
    di serie, riservato) resta accanto al numero, e un valore mancante non diventa zero;
  - le regioni "extra-regio" (codici che finiscono in ZZ) non sono luoghi e non entrano;
  - ogni campo dello schema ha la sua `description`: MongoDB la mostra negli errori di validazione, e lo script 37
    la usa per il dizionario dei dati (docs/dizionario_dati.md).

Uso (dalla cartella del progetto):
  python scripts/15_celle_turismo.py             # prima: celle dei confini (processed/turismo/)
  python scripts/35_mongo_turismo.py --prova     # conteggi ed esempi, senza scrivere
  python scripts/35_mongo_turismo.py             # ricrea le due collezioni e le carica (2012-2023)
"""
import argparse
import json

import h3
import pandas as pd

from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
TUR = ROOT / "processed" / "turismo"
# sigle NPS (le stesse di TIPI_UNITA nello script 15, che scrive nome e categoria in unita_nps.parquet)
TIPI_UNITA = ["NP", "NP & PRES", "NPRES", "NM", "NM & PRES", "NM & HS", "NHP", "NHP & PRES", "NHP & EPRES", "NHS",
              "IHS", "EHP", "NMEM", "MEM", "MEM PKWY", "PKWY", "NB", "NBP", "NMP", "NL", "NS", "NR", "NRA", "NRRA",
              "NRR", "NSR", "S&RR", "W&SR", "WR", "NRES", "NST"]

PUNTO = {
    "bsonType": "object",
    "required": ["type", "coordinates"],
    "description": "Punto della zona in GeoJSON: coordinates = [longitudine, latitudine], gradi WGS84",
    "properties": {
        "type": {"enum": ["Point"], "description": "Tipo di geometria GeoJSON: sempre Point"},
        "coordinates": {"bsonType": "array", "minItems": 2, "maxItems": 2, "items": {"bsonType": "double"},
                        "description": "[longitudine, latitudine] in gradi decimali (WGS84)"},
    },
}
CELLE = {
    "bsonType": "array", "minItems": 1,
    "description": "Esagoni H3 coperti dal confine (script 15), con la quota di superficie in ciascuno; i pesi "
                   "sommano a 1. Visite o notti attribuite a una cella = valore annuale x peso",
    "items": {
        "bsonType": "object",
        "required": ["h3", "h3_r3", "peso"],
        "properties": {
            "h3": {"bsonType": "string", "pattern": "^85[0-9a-f]{13}$",
                   "description": "Esagono H3 di risoluzione 5 (circa 250 km2)"},
            "h3_r3": {"bsonType": "string", "pattern": "^83[0-9a-f]{13}$",
                      "description": "Esagono H3 di risoluzione 3 che contiene h3 (circa 12.400 km2)"},
            "peso": {"bsonType": "double", "minimum": 0, "exclusiveMinimum": True, "maximum": 1,
                     "description": "Quota della superficie della zona in questa cella (celle sotto lo 0,1% "
                                    "scartate e pesi ridistribuiti)"},
        },
    },
}
ORIGINE_CELLE = {"enum": ["confine", "posizione"],
                 "description": "confine: celle dal confine (NPS o NUTS); posizione: una sola cella, quella del "
                                "punto della zona (zone con lucciole senza confine NPS)"}
CONFINE = {
    "bsonType": "object",
    "required": ["type", "coordinates"],
    "description": "Confine semplificato in GeoJSON (circa 100 m per le unita' NPS, 1 km per le regioni; script "
                   "15), con indice 2dsphere: serve a dire in quale zona cade un punto ($geoIntersects) o quali "
                   "osservazioni stanno dentro una zona ($geoWithin). Assente se MongoDB non ha accettato la geometria",
    "properties": {
        "type": {"enum": ["Polygon", "MultiPolygon"], "description": "Tipo di geometria GeoJSON"},
        "coordinates": {"bsonType": "array", "description": "Anelli di [longitudine, latitudine] in gradi WGS84"},
    },
}
AREA = {"bsonType": "double", "minimum": 0, "description": "Superficie del confine in km2 (EPSG:6933)"}
# i pesi delle celle sommano a 1, se le celle ci sono (stessa regola di `stazioni`)
PESI_A_UNO = {"$or": [{"$eq": [{"$type": "$celle"}, "missing"]},
                      {"$lte": [{"$abs": {"$subtract": [{"$sum": "$celle.peso"}, 1]}}, 0.001]}]}

SCHEMA_ZONE = {
    "$jsonSchema": {
        "bsonType": "object",
        "title": "Unita' del National Park System e zone note per le lucciole",
        "description": "Un documento per unita' NPS nei 48 stati (parchi, siti storici, memoriali, strade, "
                       "sentieri) con le visite annuali, e per zona nota per le lucciole. Le celle H3 vengono dal "
                       "confine (script 15): visite di una cella = visite x peso. Per l'analisi del turismo "
                       "naturale si usano solo le unita' con tipo_unita.categoria = naturale",
        "required": ["_id", "paese", "nota_per_lucciole"],
        "properties": {
            "_id": {"bsonType": "string", "minLength": 2,
                    "description": "Nome dell'unita' come lo scrive il report NPS (nome attuale per quelle "
                                   "rinominate, es. Indiana Dunes NP, prima Indiana Dunes NL), o nome della zona"},
            "paese": {"bsonType": "string", "description": "Paese della zona (per i parchi NPS: USA)"},
            "nota_per_lucciole": {"bsonType": "bool",
                                  "description": "Vero per le zone dell'elenco compilato a mano, con una fonte che "
                                                 "documenta la presenza di lucciole"},
            "codice_nps": {"bsonType": "string", "pattern": "^[A-Z]{4}(\\+[A-Z]{4})*$",
                           "description": "Codice di quattro lettere dell'unita' nei confini NPS (es. GRSM); due "
                                          "codici uniti da + per le unita' doppie (es. CRMO+CRMP)"},
            "tipo_unita": {
                "bsonType": "object",
                "required": ["sigla", "nome", "categoria"],
                "description": "Tipo di unita' NPS, dalla sigla in fondo al nome",
                "properties": {
                    "sigla": {"enum": list(TIPI_UNITA), "description": "Sigla NPS (es. NP, NHS, PKWY)"},
                    "nome": {"bsonType": "string", "description": "Sigla per esteso (es. National Historic Site)"},
                    "categoria": {"enum": ["naturale", "storico", "lineare", "misto"],
                                  "description": "Per filtrare l'analisi: naturale (parchi, coste, fiumi, aree "
                                                 "ricreative), storico (siti storici, memoriali, campi di "
                                                 "battaglia), lineare (strade e sentieri), misto (tipo che "
                                                 "comprende entrambi, es. National Monument)"},
                },
            },
            "posizione": PUNTO,
            "confine": CONFINE,
            "area_km2": AREA,
            "celle": CELLE,
            "celle_origine": ORIGINE_CELLE,
            "cella_h3": {"bsonType": "string", "pattern": "^85[0-9a-f]{13}$",
                         "description": "Esagono H3 di risoluzione 5 che contiene il punto della zona"},
            "pixel": {"bsonType": "string", "pattern": "^h[0-3][0-9]v[01][0-9]_[0-9]{4}_[0-9]{4}$",
                      "description": "Codice del pixel Black Marble che contiene il punto (non sempre presente "
                                     "nella collezione pixel)"},
            "lucciole": {
                "bsonType": "object",
                "required": ["fonte", "url_fonte"],
                "description": "Fonte che documenta le lucciole nella zona (obbligatoria se nota_per_lucciole)",
                "properties": {"fonte": {"bsonType": "string", "minLength": 3,
                                         "description": "Ente o pubblicazione"},
                               "url_fonte": {"bsonType": "string", "pattern": "^https?://",
                                             "description": "Indirizzo della pagina della fonte"}},
            },
            "visite": {
                "bsonType": "array", "minItems": 1, "maxItems": 30,
                "description": "Visite ricreative annuali (NPS Annual Park Ranking Report), 2012-2023",
                "items": {
                    "bsonType": "object",
                    "required": ["anno", "visite"],
                    "properties": {
                        "anno": {"bsonType": "int", "minimum": 2000, "maximum": 2030,
                                 "description": "Anno delle visite"},
                        "visite": {"bsonType": ["int", "long"], "minimum": 0,
                                   "description": "Visite ricreative registrate nell'anno"},
                        "posizione_classifica": {"bsonType": "int", "minimum": 1,
                                                 "description": "Posizione del parco nella classifica NPS "
                                                                "dell'anno per numero di visite"},
                    },
                },
            },
        },
        # se la zona e' dichiarata nota per le lucciole, fonte e posizione sono obbligatorie
        "anyOf": [
            {"properties": {"nota_per_lucciole": {"enum": [False]}}},
            {"properties": {"nota_per_lucciole": {"enum": [True]}}, "required": ["lucciole", "posizione"]},
        ],
    },
    "$expr": PESI_A_UNO,
}
SCHEMA_REGIONI = {
    "$jsonSchema": {
        "bsonType": "object",
        "title": "Regioni NUTS 2 con le notti nelle strutture ricettive (Eurostat tour_occ_nin2)",
        "description": "Le notti di una regione grande con una citta' sono soprattutto turismo urbano: la "
                       "ripartizione per superficie e' uniforme, ed e' un limite da dichiarare",
        "required": ["_id", "paese", "notti"],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^[A-Z]{2}[A-Z0-9]{2}$",
                    "description": "Codice NUTS 2 della regione (le prime due lettere sono il paese, codici "
                                   "Eurostat: EL per la Grecia)"},
            "paese": {"bsonType": "string", "minLength": 2, "maxLength": 2,
                      "description": "Codice Eurostat del paese"},
            "nome": {"bsonType": "string", "description": "Nome della regione (GISCO, in caratteri latini)"},
            "versione_nuts": {"enum": ["2010", "2013", "2016", "2021", "2024"],
                              "description": "Versione NUTS del confine usato per le celle: la piu' recente che "
                                             "contiene il codice. I codici vecchi (es. le regioni francesi prima del "
                                             "2016) hanno le notti solo degli anni in cui Eurostat le dava con loro"},
            "posizione": PUNTO,
            "confine": CONFINE,
            "area_km2": AREA,
            "celle": CELLE,
            "celle_origine": ORIGINE_CELLE,
            "notti": {
                "bsonType": "array", "minItems": 1, "maxItems": 30,
                "description": "Notti trascorse in tutte le strutture ricettive (hotel, case vacanza, campeggi) "
                               "da residenti e non residenti, per anno, 2012-2023",
                "items": {
                    "bsonType": "object",
                    "required": ["anno"],
                    "properties": {
                        "anno": {"bsonType": "int", "minimum": 1990, "maximum": 2030,
                                 "description": "Anno delle notti"},
                        "notti": {"bsonType": ["int", "long"], "minimum": 0,
                                  "description": "Numero di notti; assente se il valore manca (mai zero al "
                                                 "posto di un dato mancante)"},
                        "codice": {"bsonType": "string", "pattern": "^[a-z:]{1,4}$",
                                   "description": "Nota di Eurostat sul valore (OBS_FLAG): e stimato, u poco "
                                                  "affidabile, b interruzione della serie, c riservato"},
                    },
                },
            },
        },
    },
    "$expr": PESI_A_UNO,
}


def celle_per_id(collezione):
    f = TUR / "celle_turismo.parquet"
    if not f.exists():
        raise SystemExit(f"Manca {f.relative_to(ROOT)}: lanciare prima scripts/15_celle_turismo.py")
    c = pd.read_parquet(f)
    c = c[c.collezione == collezione]
    return {i: [{"h3": r.h3, "h3_r3": r.h3_r3, "peso": float(r.peso)} for r in g.itertuples()]
            for i, g in c.groupby("id")}


def confini(collezione):
    """{id: geometria GeoJSON} dai confini semplificati dello script 15."""
    import geopandas as gpd
    from shapely.geometry import mapping
    c = gpd.read_parquet(TUR / "confini_turismo.parquet")
    c = c[c.collezione == collezione]
    return {i: json.loads(json.dumps(mapping(g))) for i, g in zip(c.id, c.geometry)}   # tuple -> liste


def punto(lon, lat):
    return {"type": "Point", "coordinates": [float(lon), float(lat)]}


def compatto(d):
    return {k: v for k, v in d.items() if v is not None and v != [] and v != {}}


def documenti_zone(da, a):
    nps = pd.read_parquet(TUR / "nps_visite.parquet")
    zone = pd.read_parquet(TUR / "zone_lucciole.parquet")
    unita = pd.read_parquet(TUR / "unita_nps.parquet").set_index("zona")
    celle = celle_per_id("zone_turistiche")
    geo = confini("zone_turistiche")
    docs = {}
    for nome, g in nps.groupby("zona"):                      # "zona" = nome attuale dell'unita' (alias risolti)
        g = g[g.anno.between(da, a)].sort_values("anno")
        u = unita.loc[nome] if nome in unita.index else None
        con_confine = u is not None and u.esito == "confine" and nome in celle
        docs[nome] = compatto({
            "_id": nome, "paese": "USA", "nota_per_lucciole": False,
            "codice_nps": u.codice_nps if u is not None and isinstance(u.codice_nps, str) else None,
            "tipo_unita": {"sigla": u.sigla, "nome": u.tipo, "categoria": u.categoria}
                          if u is not None and isinstance(u.sigla, str) else None,
            "posizione": punto(u.lon, u.lat) if con_confine else None,
            "confine": geo.get(nome) if con_confine else None,
            "area_km2": float(u.area_km2) if con_confine else None,
            "celle": celle[nome] if con_confine else None,
            "celle_origine": "confine" if con_confine else None,
            "visite": [compatto({"anno": int(r.anno), "visite": int(r.visite),
                                 "posizione_classifica": int(r.posizione_classifica)})
                       for r in g.itertuples() if pd.notna(r.visite)],
        })
    for r in zone.itertuples():
        d = docs.setdefault(r.zona, {"_id": r.zona, "paese": r.paese})
        d.update({
            "paese": r.paese, "nota_per_lucciole": True,
            "lucciole": {"fonte": r.fonte, "url_fonte": r.url_fonte},
            "posizione": punto(r.lon, r.lat),                   # il punto della fonte vince su quello interno
            "cella_h3": r.cella_h3, "pixel": r.pixel,
        })
        if "celle" not in d:                                   # nessun confine NPS: la cella del punto
            d["celle"] = [{"h3": r.cella_h3, "h3_r3": h3.cell_to_parent(r.cella_h3, 3), "peso": 1.0}]
            d["celle_origine"] = "posizione"
    # senza celle un'unita' non si collega a nessun esagono: resta in processed/turismo/, non nel database
    fuori = sorted(z for z, d in docs.items() if "celle" not in d)
    perim = set(unita.index[unita.esito == "fuori_perimetro"])
    if fuori:
        print(f"  unita' NPS non caricate: {len([z for z in fuori if z in perim])} fuori perimetro (Alaska, "
              f"Hawaii, territori), {len([z for z in fuori if z not in perim])} senza confine: "
              + "; ".join(z for z in fuori if z not in perim))
    return [d for d in docs.values() if "celle" in d]


def documenti_regioni(da, a):
    eu = pd.read_parquet(TUR / "eurostat_notti_nuts2.parquet")
    eu = eu[eu.anno.between(da, a) & ~eu.nuts2.str.endswith("ZZ") & ~eu.nuts2.str.startswith(("EU", "EA"))]
    reg = pd.read_parquet(TUR / "regioni_nuts2.parquet").set_index("nuts2")
    celle = celle_per_id("regioni_turismo")
    geo = confini("regioni_turismo")
    # anni usati (script 15): in un anno con codici vecchi e nuovi della stessa zona si tiene solo il piu' recente
    # un valore mancante resta (con il suo codice Eurostat) solo dentro gli anni in cui la regione e' usata
    ua = pd.read_parquet(TUR / "regioni_nuts2_anni.parquet")
    ua = ua[ua.usata]
    usati = set(zip(ua.nuts2, ua.anno))
    arco = ua.groupby("nuts2").anno.agg(["min", "max"])
    eu = eu[[(c, int(y)) in usati or (pd.isna(n) and c in arco.index and arco.at[c, "min"] <= y <= arco.at[c, "max"])
             for c, y, n in zip(eu.nuts2, eu.anno, eu.notti)]]
    docs, esclusi = [], []
    for nuts2, g in eu.sort_values("anno").groupby("nuts2"):
        notti = [compatto({"anno": int(r.anno),
                           "notti": int(r.notti) if pd.notna(r.notti) else None,
                           "codice": r.codice if isinstance(r.codice, str) else None})
                 for r in g.itertuples()]
        r = reg.loc[nuts2] if nuts2 in reg.index else None
        ok = r is not None and r.esito == "confine" and nuts2 in celle
        if not ok:                       # fuori perimetro, o codice di un'altra versione NUTS
            esclusi.append(nuts2)
            continue
        docs.append(compatto({
            "_id": nuts2, "paese": g.paese.iloc[0],
            "nome": r.nome if r is not None and isinstance(r.nome, str) else None,
            "versione_nuts": r.versione_nuts if ok else None,
            "posizione": punto(r.lon, r.lat) if ok else None,
            "confine": geo.get(nuts2) if ok else None,
            "area_km2": float(r.area_km2) if ok else None,
            "celle": celle[nuts2] if ok else None, "celle_origine": "confine" if ok else None,
            "notti": notti}))
    if esclusi:
        print(f"  regioni non caricate ({len(esclusi)}: fuori perimetro o codici di altre versioni NUTS): "
              + ", ".join(esclusi))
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
          f"{sum('visite' in d for d in zone)} con visite NPS, {sum('celle' in d for d in zone)} con celle)")
    print(f"regioni_turismo: {len(regioni)} regioni NUTS 2 in {len({d['paese'] for d in regioni})} paesi, "
          f"{sum('celle' in d for d in regioni)} con celle")
    if a.prova:
        from pprint import pprint
        for d in note[:1] + [d for d in zone if not d["nota_per_lucciole"]][:1] + regioni[:1]:
            d = dict(d)
            if "confine" in d:
                d["confine"] = f"{d['confine']['type']} ({len(json.dumps(d['confine'])) / 1e3:.0f} kB)"
            for k in ("visite", "notti", "celle"):
                if k in d and len(d[k]) > 3:
                    d[k] = d[k][:3] + [f"... altri {len(d[k]) - 3}"]
            pprint(d, sort_dicts=False, width=110)
        print("Prova: nulla scritto nel database.")
        return

    from pymongo import MongoClient, ASCENDING, GEOSPHERE
    from pymongo.errors import BulkWriteError
    db = MongoClient(URI)[DATABASE]
    for nome, schema, docs in (("zone_turistiche", SCHEMA_ZONE, zone), ("regioni_turismo", SCHEMA_REGIONI, regioni)):
        db.drop_collection(nome)
        db.create_collection(nome, validator=schema, validationLevel="strict", validationAction="error")
        # l'indice 2dsphere prima dei dati: cosi' MongoDB controlla ogni confine all'inserimento e rifiuta solo
        # quelli che non accetta (lati che si incrociano sulla sfera), invece di far fallire l'indice alla fine
        db[nome].create_index([("confine", GEOSPHERE)], sparse=True)
        try:
            db[nome].insert_many(docs, ordered=False)
        except BulkWriteError as e:
            rifiutati = [docs[w["index"]] for w in e.details["writeErrors"]]
            for d in rifiutati:
                d.pop("confine", None)
            db[nome].insert_many(rifiutati, ordered=False)
            print(f"  {nome}: {len(rifiutati)} confini rifiutati da MongoDB, documenti caricati senza confine: "
                  + ", ".join(str(d["_id"]) for d in rifiutati) + " (primo errore: "
                  + e.details["writeErrors"][0]["errmsg"][:150] + ")")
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
    db.zone_turistiche.create_index([("tipo_unita.categoria", ASCENDING)], sparse=True)
    db.regioni_turismo.create_index([("paese", ASCENDING)])
    for nome in ("zone_turistiche", "regioni_turismo"):
        db[nome].create_index([("celle.h3", ASCENDING)])
        db[nome].create_index([("celle.h3_r3", ASCENDING)])


if __name__ == "__main__":
    main()