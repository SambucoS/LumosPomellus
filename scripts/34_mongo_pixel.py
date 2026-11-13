"""
Carica in MongoDB la collezione `pixel` (database `lucciole`): luce notturna e ambiente dei pixel Black Marble
(circa 500 m), sia quelli con osservazioni di lucciole sia i pixel di controllo (decisioni D17-D21).

Un documento per pixel, con le misure annuali incorporate (al massimo 12 anni, 2012-2023):
  - tipo "osservazione": i pixel con almeno un'osservazione GBIF buona o un rilievo Firefly Watch (script 21, D18, D23);
  - tipo "controllo": 20 pixel a caso per esagono H3 (processed/controllo/celle_controllo.csv, script 24).

Fonti: le tabelle Parquet di processed/luce_suolo/ (script 25), cioe' i risultati degli script 20-24 gia' filtrati
(perimetro, anni 2012-2023, misure riuscite). Chi riceve quella cartella carica MongoDB senza rieseguire i download.
I pixel con osservazioni e i collegamenti osservazione -> pixel vengono dalla pulizia unica delle lucciole
(script 11, poi 21: disallineamento 2), quindi coincidono con la collezione `osservazioni`.
Richiede in MongoDB la collezione `stazioni` (script 31), per sapere quali esagoni hanno stazioni nel perimetro.

Regole:
  - anni 2012-2023 (D1): le righe di altri anni nei file non entrano;
  - pixel con osservazioni: solo quelli della lista del perimetro (D18); gli altri pixel misurati dallo script 20
    (fuori perimetro o con coordinate incerte) restano nei file ma non entrano nel database;
  - pixel di controllo: si caricano solo quelli utili ai confronti (D21). Restano fuori, solo nei Parquet, quelli:
      * il cui esagono non contiene piu' pixel con osservazioni o stazioni dell'acqua nel perimetro (D13, D17);
      * con piu' del 50% d'acqua (luce quasi nulla, nessun habitat: farebbero sembrare la zona piu' buia);
      * senza dato di uso del suolo (non si puo' sapere se sono in acqua).
    I pixel con osservazioni si caricano sempre, anche in acqua: l'osservazione e' un dato vero. Quindi nella
    collezione ogni documento e' nel perimetro e utilizzabile: non servono campi di perimetro o di esclusione;
  - la qualita' della luce si conserva per ogni anno, non filtra nulla (i filtri si fanno nelle query, D22);
  - chioma nel 2000 sul pixel e non sulle misure annuali: non cambia negli anni;
  - un valore sconosciuto non si scrive (come negli script 30-33).

Scelte di modello:
  - _id = cella_id (codice del pixel Black Marble, es. h18v04_0473_1183): chiave naturale;
  - misure annuali incorporate come array `anni` (pattern "bucket" su un insieme piccolo e limitato: 12 elementi);
  - riferimento alla cella H3 con `cella_h3` (risoluzione 5), lo stesso codice che collega stazioni e osservazioni;
  - posizione GeoJSON del centro del pixel, con indice 2dsphere;
  - `lucciole`, solo nei pixel con osservazioni: quante volte sono state viste lucciole nel pixel, cioe'
    osservazioni GBIF (doppioni compresi, come per M2 in D14) piu' rilievi Firefly Watch con lucciole.
    > 0 presenti; 0 = solo rilievi senza lucciole, assenze vere (D23); campo assente = controllo, non osservato.
    Gli altri conteggi (eventi senza doppioni, rilievi totali) restano nei Parquet e nella collezione `osservazioni`;
  - uso del suolo: solo gli 8 gruppi, calcolati dalle 11 classi WorldCover (che restano nei Parquet);
    prati e arbusti separati, perche' per le lucciole sono habitat diversi;
  - con --collega-osservazioni: scrive `pixel` nei documenti della collezione `osservazioni` (script 33),
    GBIF e Firefly Watch, cioe' il riferimento dal lato "molti" della relazione osservazione -> pixel.

Uso (dalla cartella del progetto):
  python scripts/34_mongo_pixel.py --prova                    # conteggi e due esempi, senza scrivere
  python scripts/34_mongo_pixel.py                            # ricrea la collezione e la carica
  python scripts/34_mongo_pixel.py --collega-osservazioni     # ... e collega osservazioni e rilievi ai pixel
"""
import argparse
import json
import time

import duckdb
import h3
import pandas as pd

from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
COLLEZIONE = "pixel"
LS = ROOT / "processed" / "luce_suolo"
ANNI = (2012, 2023)
RIS_H3 = 5
LOTTO = 5_000

# gruppi di uso del suolo, calcolati dalle 11 classi WorldCover; prati e arbusti separati (habitat diversi per le lucciole)
GRUPPI = {"bosco": ["alberi"], "prati": ["prati", "muschi_licheni"], "arbusti": ["arbusti"],
          "agricolo": ["coltivi"], "urbano": ["urbano"], "suolo_nudo_neve": ["suolo_nudo", "neve_ghiaccio"],
          "acqua": ["acqua"], "zone_umide": ["zone_umide", "mangrovie"]}
CLASSI = ["alberi", "arbusti", "prati", "coltivi", "urbano", "suolo_nudo", "neve_ghiaccio", "acqua",
          "zone_umide", "mangrovie", "muschi_licheni"]
DESCRIZIONE_GRUPPI = {
    "bosco": "Alberi (classe WorldCover 10)",
    "prati": "Prati e pascoli, compresi muschi e licheni (classi 30 e 100)",
    "arbusti": "Arbusteti (classe 20)",
    "agricolo": "Coltivi (classe 40)",
    "urbano": "Edificato (classe 50)",
    "suolo_nudo_neve": "Suolo nudo o con vegetazione rada, neve e ghiaccio (classi 60 e 70)",
    "acqua": "Acque permanenti (classe 80)",
    "zone_umide": "Zone umide erbacee e mangrovie (classi 90 e 95)",
}


def percentuale(descrizione):
    return {"bsonType": "double", "minimum": 0, "maximum": 100, "description": descrizione}


PUNTO = {
    "bsonType": "object",
    "required": ["type", "coordinates"],
    "description": "Centro del pixel in GeoJSON: coordinates = [longitudine, latitudine], gradi WGS84",
    "properties": {
        "type": {"enum": ["Point"]},
        "coordinates": {"bsonType": "array", "minItems": 2, "maxItems": 2, "items": {"bsonType": "double"}},
    },
}
SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "title": "Pixel NASA Black Marble (circa 500 m) con luce notturna, uso del suolo e perdita di alberi",
        "required": ["_id", "tipo", "area", "cella_h3", "posizione", "anni"],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^h[0-3][0-9]v[01][0-9]_[0-9]{4}_[0-9]{4}$",
                    "description": "Codice del pixel in Black Marble: tessera (hXXvYY), riga e colonna del pixel "
                                   "nella tessera"},
            "tipo": {"enum": ["osservazione", "controllo"],
                     "description": "osservazione: pixel con osservazioni GBIF o rilievi Firefly Watch (D18, D23); "
                                    "controllo: pixel scelto a caso nel suo esagono H3, che contiene osservazioni "
                                    "o stazioni dell'acqua, come termine di confronto (D17); i controlli in acqua, "
                                    "senza uso del suolo o fuori perimetro non sono caricati (D21)"},
            "area": {"enum": ["Europa", "USA"], "description": "Area di studio (D3, D4, D13)"},
            "cella_h3": {"bsonType": "string", "pattern": "^85[0-9a-f]{13}$",
                         "description": "Esagono H3 di risoluzione 5 (circa 250 km2) che contiene il centro del pixel"},
            "posizione": PUNTO,
            "motivo": {"enum": ["lucciole", "stazioni", "entrambi"],
                       "description": "Solo controlli: perche' l'esagono e' stato scelto (osservazioni, stazioni "
                                      "dell'acqua o entrambe)"},
            "lucciole": {"bsonType": "int", "minimum": 0,
                         "description": "Solo pixel con osservazioni: quante volte sono state viste lucciole, cioe' "
                                        "osservazioni GBIF (doppioni compresi, D14) piu' rilievi Firefly Watch con "
                                        "lucciole. 0 = solo rilievi Firefly Watch, tutti senza lucciole (assenze "
                                        "vere, D23). I controlli non hanno il campo: sono non osservati, non assenze"},
            "chioma_2000_pct": percentuale("Quota del pixel con chioma di alberi almeno al 30% nel 2000 "
                                           "(Hansen Global Forest Change); base della perdita di alberi"),
            "copertura": {
                "bsonType": "object",
                "required": ["fonte", "gruppi"],
                "description": "Uso del suolo nel 2021: quota della superficie del pixel per gruppo di classi. "
                               "Le 11 classi originali restano nei Parquet di processed/luce_suolo/",
                "properties": {
                    "fonte": {"enum": ["ESA WorldCover 2021 v200"]},
                    "gruppi": {"bsonType": "object",
                               "properties": {g: percentuale(DESCRIZIONE_GRUPPI[g]) for g in GRUPPI}},
                },
            },
            "anni": {
                "bsonType": "array", "minItems": 1, "maxItems": 12,
                "description": "Misure annuali (2012-2023): luce (nei controlli solo 2012, 2017 e 2023, D19) e "
                               "perdita di alberi in tutti gli anni",
                "items": {
                    "bsonType": "object",
                    "required": ["anno"],
                    "properties": {
                        "anno": {"bsonType": "int", "minimum": ANNI[0], "maximum": ANNI[1]},
                        "luce_nw_cm2_sr": {"bsonType": "double", "minimum": 0,
                                           "description": "Luce notturna media dell'anno in nW/cm2/sr "
                                                          "(Black Marble VNP46A4, senza neve, vicino al nadir)"},
                        "qualita_luce": {"bsonType": "int", "minimum": 0, "maximum": 2,
                                         "description": "Qualita' della luce: 0 buona, 1 piu' bassa, 2 scarsa "
                                                        "(nei confronti solo 0, D22)"},
                        "passaggi": {"bsonType": "int", "minimum": 0,
                                     "description": "Notti senza nuvole usate per la media dell'anno "
                                                    "(nei confronti almeno 10, D22)"},
                        "perdita_pct": percentuale("Quota del pixel in cui gli alberi presenti nel 2000 sono "
                                                   "stati persi in quell'anno"),
                        "perdita_cumulata_pct": percentuale("Perdita di alberi dal 2001 fino a quell'anno, "
                                                            "sulla superficie del pixel"),
                    },
                },
            },
        },
    }
}


def num(x):
    """None per i valori mancanti, altrimenti float."""
    return None if x is None or pd.isna(x) else float(x)


def compatto(d):
    return {k: v for k, v in d.items() if v is not None and v != {} and v != []}


def celle_valide_stazioni(db):
    """Esagoni H3 con almeno una stazione dell'acqua nel perimetro e con posizione (script 31)."""
    celle = set()
    for s in db.stazioni.find({"nel_perimetro": True, "posizione": {"$exists": True}}, {"posizione": 1}):
        lon, lat = s["posizione"]["coordinates"]
        celle.add(h3.latlng_to_cell(lat, lon, RIS_H3))
    return celle


def pq(nome):
    f = LS / f"{nome}.parquet"
    if not f.exists():
        raise SystemExit(f"Manca {f.relative_to(ROOT)}: eseguire prima scripts/25_luce_suolo_parquet.py "
                         "(oppure copiare la cartella processed/luce_suolo ricevuta)")
    return f"read_parquet('{f.as_posix()}')"


def misure(con, sigla):
    """Una riga per pixel con l'elenco delle misure annuali (luce e perdita di alberi)."""
    return con.execute(f"""
        with luce as (
            select cella_id, anno, luce_nw_cm2_sr as luce, luce_qualita as qualita,
                   luce_n_osservazioni as passaggi
            from {pq('luce_' + sigla)}),
        perdita as (
            select cella_id, anno, pct_persa_anno as perdita, pct_persa_cumulata as cumulata,
                   pct_chioma_2000 as chioma
            from {pq('perdita_' + sigla)}),
        unite as (
            select coalesce(l.cella_id, p.cella_id) as cella_id, coalesce(l.anno, p.anno) as anno,
                   l.luce, l.qualita, l.passaggi, p.perdita, p.cumulata, p.chioma
            from luce l full outer join perdita p using (cella_id, anno))
        select cella_id, any_value(chioma) as chioma,
               list(struct_pack(anno := anno, luce := luce, qualita := qualita, passaggi := passaggi,
                                perdita := perdita, cumulata := cumulata) order by anno) as anni
        from unite
        group by cella_id
    """).df().set_index("cella_id")


def copertura(con, sigla):
    return con.execute(f"select * from {pq('copertura_' + sigla)}").df().set_index("cella_id")


def intero_positivo(x):
    """Un conteggio da scrivere solo se maggiore di zero (un valore assente o zero non si scrive)."""
    return int(x) if x is not None and not pd.isna(x) and int(x) > 0 else None


def documento(cella_id, info, mis, cop):
    """Il documento del pixel e, per i controlli da non caricare, il motivo dell'esclusione (altrimenti None)."""
    lat, lon = float(info["lat_centro"]), float(info["lon_centro"])
    doc = {
        "_id": cella_id, "tipo": info["tipo"], "area": info["zona"], "cella_h3": info["h3"],
        "posizione": {"type": "Point", "coordinates": [lon, lat]},
        "motivo": info.get("motivo"),
    }
    if info["tipo"] == "osservazione":                  # quante volte viste; 0 = assenza vera (D23)
        doc["lucciole"] = (intero_positivo(info.get("n_osservazioni")) or 0) \
                          + (intero_positivo(info.get("n_rilievi_lucciole")) or 0)
    if cella_id in mis.index:
        m = mis.loc[cella_id]
        doc["chioma_2000_pct"] = num(m["chioma"])
        doc["anni"] = [compatto({
            "anno": int(x["anno"]), "luce_nw_cm2_sr": num(x["luce"]),
            "qualita_luce": int(x["qualita"]) if num(x["qualita"]) is not None else None,
            "passaggi": int(x["passaggi"]) if num(x["passaggi"]) is not None else None,
            "perdita_pct": num(x["perdita"]), "perdita_cumulata_pct": num(x["cumulata"]),
        }) for x in m["anni"]]
    if cella_id in cop.index and cop.loc[cella_id, "stato"] == "ok":
        c = cop.loc[cella_id]
        doc["copertura"] = {"fonte": c["fonte"],         # solo i gruppi; le 11 classi restano nei Parquet
                            "gruppi": {g: float(round(sum(num(c[f"pct_{k}"]) or 0.0 for k in classi), 2))
                                       for g, classi in GRUPPI.items()}}
    esclusione = None
    if info["tipo"] == "controllo":                     # i controlli problematici non si caricano (D21)
        if not info["nel_perimetro"]:
            esclusione = "esagono fuori perimetro"
        elif "copertura" not in doc:
            esclusione = "senza uso del suolo"
        elif doc["copertura"]["gruppi"]["acqua"] > 50:
            esclusione = "in acqua (oltre il 50%)"
    return compatto(doc), esclusione


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prova", action="store_true", help="conteggi ed esempi, senza scrivere nel database")
    p.add_argument("--collega-osservazioni", action="store_true",
                   help="scrive il campo `pixel` nei documenti della collezione `osservazioni`")
    a = p.parse_args()
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false")

    # --- 1. pixel con osservazioni (lista del perimetro, script 21) ---------------------------------------
    oss = con.execute(f"select * from {pq('celle_osservazioni')}").df()
    oss["h3"] = [h3.latlng_to_cell(la, lo, RIS_H3) for la, lo in zip(oss.lat_centro, oss.lon_centro)]
    oss["tipo"], oss["nel_perimetro"] = "osservazione", True
    # collegamenti osservazione -> pixel della pulizia unica (script 11, poi 21; disallineamento 2)
    legami = con.execute(f"select * from {pq('legami_osservazioni')}").df()
    legami = legami[legami.cella_id.isin(set(oss.cella_id))]
    if "n_osservazioni" not in oss.columns:                     # Parquet di prima dello script 21 nuovo
        oss["n_osservazioni"] = oss.cella_id.map(legami.groupby("cella_id").size()).fillna(0).astype(int)
    print(f"Pixel con osservazioni nel perimetro: {len(oss):,} ({len(legami):,} osservazioni e rilievi collegati)")

    # --- 2. pixel di controllo (script 24) e perimetro degli esagoni (D17) --------------------------------
    ctrl = con.execute(f"select * from {pq('celle_controllo')}").df()
    doppi = ctrl.cella_id.isin(set(oss.cella_id))              # controlli che ora contengono osservazioni (D23)
    if doppi.any():
        print(f"Pixel di controllo che ora hanno osservazioni: {int(doppi.sum()):,} (caricati solo come osservazioni)")
        ctrl = ctrl[~doppi].copy()
    ctrl["tipo"] = "controllo"
    db = None
    try:
        from pymongo import MongoClient
        db = MongoClient(URI, serverSelectionTimeoutMS=3000)[DATABASE]
        celle_st = celle_valide_stazioni(db)
    except Exception as e:                                      # senza MongoDB solo la prova e' possibile
        if not a.prova:
            raise SystemExit(f"MongoDB non raggiungibile ({e}): avviare il server ed eseguire prima lo script 31")
        print("  (prova senza MongoDB: il perimetro degli esagoni con stazioni non viene controllato)")
        celle_st = set(ctrl.h3)
    valide = set(oss.h3) | celle_st
    ctrl["nel_perimetro"] = ctrl.h3.isin(valide)
    print(f"Pixel di controllo: {len(ctrl):,} in {ctrl.h3.nunique():,} esagoni; "
          f"nel perimetro {int(ctrl.nel_perimetro.sum()):,} "
          f"({ctrl[ctrl.nel_perimetro].h3.nunique():,} esagoni)")

    # --- 3. misure annuali e uso del suolo ----------------------------------------------------------------
    print("Leggo luce, perdita di alberi e uso del suolo (un paio di minuti)...")
    mis_o, cop_o = misure(con, "osservazioni"), copertura(con, "osservazioni")
    mis_c, cop_c = misure(con, "controllo"), copertura(con, "controllo")

    documenti, esclusi = [], []
    for tab, mis, cop in ((oss, mis_o, cop_o), (ctrl, mis_c, cop_c)):
        for info in tab.to_dict("records"):
            d, esclusione = documento(info["cella_id"], info, mis, cop)
            if esclusione:
                esclusi.append((d["area"], esclusione))
            elif "anni" not in d:                                 # senza nessuna misura il pixel non si carica
                esclusi.append((d["area"], "senza misure"))
            else:
                documenti.append(d)
    stato = lambda d: "-" if "lucciole" not in d else ("presenti" if d["lucciole"] > 0 else "assenti (0)")
    tabella = pd.DataFrame([(d["tipo"], stato(d), d["area"]) for d in documenti],
                           columns=["tipo", "lucciole", "area"])
    print(f"Documenti da caricare: {len(documenti):,}")
    print(tabella.groupby(["tipo", "lucciole", "area"]).size().to_string())
    if esclusi:
        print(f"Pixel non caricati (restano nei Parquet): {len(esclusi):,}")
        print(pd.DataFrame(esclusi, columns=["area", "motivo"]).value_counts().sort_index().to_string())

    if a.prova:
        from pprint import pprint
        for tipo in ("osservazione", "controllo"):
            pprint(next(d for d in documenti if d["tipo"] == tipo), sort_dicts=False, width=110)
        print(f"Prova: nulla scritto nel database ({time.time() - t0:.0f} s).")
        return

    from pymongo import ASCENDING, GEOSPHERE, UpdateOne
    db.drop_collection(COLLEZIONE)
    db.create_collection(COLLEZIONE, validator=SCHEMA, validationLevel="strict", validationAction="error")
    for i in range(0, len(documenti), LOTTO):
        db[COLLEZIONE].insert_many(documenti[i:i + LOTTO], ordered=False)
    c = db[COLLEZIONE]
    c.create_index([("cella_h3", ASCENDING), ("tipo", ASCENDING)])
    c.create_index([("area", ASCENDING), ("tipo", ASCENDING), ("lucciole", ASCENDING)])
    c.create_index([("posizione", GEOSPHERE)])
    print(f"Caricati {c.count_documents({}):,} documenti in {DATABASE}.{COLLEZIONE} ({time.time() - t0:.0f} s)")

    schema_file = ROOT / "mongodb" / "schemi" / "pixel.json"
    schema_file.parent.mkdir(parents=True, exist_ok=True)
    schema_file.write_text(json.dumps({"collezione": COLLEZIONE, "script": "scripts/34_mongo_pixel.py",
                                       "validationLevel": "strict", "validationAction": "error",
                                       "validator": SCHEMA}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Schema esportato in {schema_file.relative_to(ROOT)}")

    if a.collega_osservazioni:
        if "osservazioni" not in db.list_collection_names():
            raise SystemExit("Manca la collezione `osservazioni`: eseguire prima scripts/33_mongo_osservazioni.py")
        ops = [UpdateOne({"_id": r.oss_id}, {"$set": {"pixel": r.cella_id}}) for r in legami.itertuples()]
        trovati = 0
        for i in range(0, len(ops), LOTTO):
            trovati += db.osservazioni.bulk_write(ops[i:i + LOTTO], ordered=False).matched_count
        db.osservazioni.create_index([("pixel", ASCENDING)], sparse=True)
        print(f"Osservazioni collegate ai pixel: {trovati:,} su {len(ops):,} "
              "(le altre non sono nella collezione `osservazioni`, per esempio doppioni o fuori dalla pulizia 11)")


if __name__ == "__main__":
    main()