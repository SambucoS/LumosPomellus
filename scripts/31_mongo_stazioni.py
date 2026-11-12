"""
Carica in MongoDB la collezione `stazioni` (database `lucciole`).

Un documento per stazione di misura delle acque con almeno una misura di pesticidi:
Europa da EEA Waterbase, USA dal Water Quality Portal. Le due fonti descrivono le stazioni
con campi diversi e finiscono nella stessa collezione: ogni documento ha i campi comuni
(fonte, area, paese, categoria d'acqua, posizione) piu' quelli propri della sua fonte.

Fonti (prodotte dagli script 05 e 09):
  processed/waterbase/stazioni.parquet, processed/waterbase/misure_pesticidi.parquet
  processed/wqp/stazioni.parquet,       processed/wqp/misure_pesticidi.parquet

Scelte di modello:
  - _id leggibile e univoco: "WB:<codice>" e "WQP:<codice>". Waterbase usa due schemi di codici
    (euMonitoringSiteCode ed eionetMonitoringSiteCode): 484 stazioni compaiono in entrambi, con lo stesso
    codice, la stessa posizione (entro pochi km) e anni di misura che non si sovrappongono mai. Sono la stessa
    stazione, che ha cambiato schema di trasmissione: qui diventano un solo documento, con i due schemi elencati
    in `schemi_codice`, cosi' la serie storica della stazione resta intera;
  - posizione in formato GeoJSON (Point, [lon, lat]) con indice 2dsphere; assente se la stazione
    non ha coordinate pubbliche o ha coordinate impossibili (0,0 o fuori dagli USA);
  - celle per l'analisi (D25): `celle` = elenco di celle H3 (ris. 5 e 3, gli stessi codici di `osservazioni`
    e `pixel`) con peso e origine, letto da processed/acque/celle_stazioni.parquet (script 14).
    Stazioni con coordinate: la cella del punto, peso 1; senza coordinate: le celle del loro corpo idrico.
    `celle_esito` dice per ogni stazione se ha celle o perche' no.
    Ordine dei passi la prima volta: 31, 14, di nuovo 31, poi 32 (il parquet e' su GitHub: di solito bastano 31 e 32);
  - nessuna stazione viene scartata: i casi da decidere sono segnalati da campi
    (riservata, nel_perimetro, problemi) e si filtrano nelle query;
  - riepilogo delle misure (numero, anni, sostanze) calcolato una volta al caricamento
    (pattern "computed"), per non dover rileggere milioni di misure.

Uso (dalla cartella del progetto):
  python scripts/31_mongo_stazioni.py --prova    # conteggi e due documenti di esempio, senza scrivere
  python scripts/31_mongo_stazioni.py            # ricrea la collezione e la carica
"""
import argparse
import math

import duckdb

from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
COLLEZIONE = "stazioni"
PROC = ROOT / "processed"

CATEGORIE = ["RW", "LW", "GW", "TW", "CW", "TeW", "WE", "altro"]
#  RW fiume, LW lago, GW falda, TW acque di transizione, CW costiere, TeW territoriali, WE zone umide
STATI_FUORI_CONTIGUI = {"02": "Alaska", "15": "Hawaii"}

SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "fonte", "area", "paese", "codice", "categoria_acqua", "nel_perimetro", "misure"],
        "properties": {
            "_id": {"bsonType": "string", "pattern": "^(WB|WQP):"},
            "fonte": {"enum": ["Waterbase", "WQP"]},
            "area": {"enum": ["Europa", "USA"]},
            "paese": {"bsonType": "string", "minLength": 2, "maxLength": 2},
            "codice": {"bsonType": "string"},
            "nome": {"bsonType": "string"},
            "schemi_codice": {"bsonType": "array", "items": {"enum": ["eu", "eionet"]}},
            "categoria_acqua": {"enum": CATEGORIE},
            "posizione": {
                "bsonType": "object",
                "required": ["type", "coordinates"],
                "properties": {
                    "type": {"enum": ["Point"]},
                    "coordinates": {"bsonType": "array", "minItems": 2, "maxItems": 2, "items": {"bsonType": "double"}},
                },
            },
            "celle": {"bsonType": "array", "minItems": 1, "items": {      # celle per l'analisi (D25)
                "bsonType": "object", "required": ["h3", "h3_r3", "peso", "origine"],
                "properties": {"h3": {"bsonType": "string", "pattern": "^85[0-9a-f]{13}$"},
                               "h3_r3": {"bsonType": "string", "pattern": "^83[0-9a-f]{13}$"},
                               "peso": {"bsonType": "double", "minimum": 0, "exclusiveMinimum": True, "maximum": 1},
                               "origine": {"enum": ["posizione", "corpo_idrico"]}}}},
            "celle_esito": {"enum": ["posizione", "corpo_idrico", "troppo_esteso", "non_trovato",
                                     "senza_corpo_idrico", "non_valutata"]},
            "nel_perimetro": {"bsonType": "bool"},
            "riservata": {"bsonType": "bool"},
            "problemi": {"bsonType": "array", "items": {"bsonType": "string"}},
            "misure": {
                "bsonType": "object",
                "required": ["n", "primo_anno", "ultimo_anno", "n_sostanze"],
                "properties": {
                    "n": {"bsonType": ["int", "long"], "minimum": 1},
                    "primo_anno": {"bsonType": "int"},
                    "ultimo_anno": {"bsonType": "int"},
                    "n_sostanze": {"bsonType": "int"},
                },
            },
        },
    },
    "$expr": {"$or": [{"$eq": [{"$type": "$celle"}, "missing"]},               # i pesi sommano a 1 (D25)
                      {"$lt": [{"$abs": {"$subtract": [{"$sum": "$celle.peso"}, 1]}}, 0.001]}]},
}


def valore(x):
    """None per i valori mancanti (NaN compresi), altrimenti il valore."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return x


def punto(lat, lon):
    return {"type": "Point", "coordinates": [float(lon), float(lat)]}


def stazioni_waterbase(con):
    # misure riassunte per codice (unendo i due schemi); anagrafica: si preferisce la riga dello schema "eu",
    # piu' recente, e si ripiega su "eionet" se manca o non ha coordinate
    righe = con.sql(f"""
        with m as (
            select stazione, count(*) n, min(anno) a0, max(anno) a1, count(distinct sostanza) ns,
                   mode(categoria_acqua) cat, list(distinct schema_id order by schema_id) schemi
            from '{PROC / "waterbase" / "misure_pesticidi.parquet"}' group by all),
        s as (
            select * from '{PROC / "waterbase" / "stazioni.parquet"}'
            qualify row_number() over (partition by stazione
                order by (lat is null), (schema_id <> 'euMonitoringSiteCode')) = 1)
        select m.*, s.paese, s.nome, s.corpo_idrico, s.nome_corpo_idrico, s.tipo_corpo_idrico,
               s.distretto_idrografico, s.lat, s.lon, s.riservatezza
        from m left join s using (stazione)
    """).fetchall()
    colonne = ["stazione", "n", "a0", "a1", "ns", "cat", "schemi", "paese", "nome", "corpo_idrico",
               "nome_corpo_idrico", "tipo_corpo_idrico", "distretto", "lat", "lon", "riservatezza"]
    for r in righe:
        r = dict(zip(colonne, map(valore, r)))
        schemi = ["eu" if x == "euMonitoringSiteCode" else "eionet" for x in r["schemi"]]
        paese = r["paese"] or r["stazione"][:2]
        doc = {"_id": f"WB:{r['stazione']}", "fonte": "Waterbase", "area": "Europa",
               "paese": paese, "codice": r["stazione"], "schemi_codice": sorted(schemi),
               "categoria_acqua": r["cat"] if r["cat"] in CATEGORIE else "altro"}
        if r["nome"]:
            doc["nome"] = r["nome"]
        problemi = []
        if r["lat"] is not None and r["lon"] is not None:
            doc["posizione"] = punto(r["lat"], r["lon"])
            # territori d'oltremare (es. Riunione, Guadalupa) e coordinate fuori dall'Europa
            doc["nel_perimetro"] = 34 <= r["lat"] <= 72 and -32 <= r["lon"] <= 45
            if not doc["nel_perimetro"]:
                problemi.append("fuori_europa")
        else:
            doc["nel_perimetro"] = True          # senza coordinate: si assume il paese (tutti europei)
            problemi.append("senza_coordinate")
        if r["riservatezza"] == "N":
            doc["riservata"] = True               # coordinate non pubbliche per scelta del paese
        if r["corpo_idrico"]:
            doc["corpo_idrico"] = {k: v for k, v in {
                "codice": r["corpo_idrico"], "nome": r["nome_corpo_idrico"],
                "tipo": r["tipo_corpo_idrico"], "distretto": r["distretto"]}.items() if v}
        if r["paese"] is None:
            problemi.append("assente_da_tabella_stazioni")
        if problemi:
            doc["problemi"] = problemi
        doc["misure"] = {"n": int(r["n"]), "primo_anno": int(r["a0"]), "ultimo_anno": int(r["a1"]),
                         "n_sostanze": int(r["ns"])}
        yield doc


def stazioni_wqp(con):
    righe = con.sql(f"""
        with m as (
            select stazione, count(*) n, min(anno) a0, max(anno) a1, count(distinct sostanza_nome) ns
            from '{PROC / "wqp" / "misure_pesticidi.parquet"}' group by all)
        select m.*, s.stato_fips, s.contea_fips, s.nome, s.tipo_stazione, s.categoria_acqua,
               s.bacino_huc8, s.lat, s.lon, s.datum, s.accuratezza, s.accuratezza_unita, s.organizzazione
        from m join '{PROC / "wqp" / "stazioni.parquet"}' s using (stazione)
    """).fetchall()
    colonne = ["stazione", "n", "a0", "a1", "ns", "stato", "contea", "nome", "tipo", "cat", "huc8",
               "lat", "lon", "datum", "acc", "acc_unita", "org"]
    for r in righe:
        r = dict(zip(colonne, map(valore, r)))
        doc = {"_id": f"WQP:{r['stazione']}", "fonte": "WQP", "area": "USA", "paese": "US",
               "codice": r["stazione"], "categoria_acqua": r["cat"] if r["cat"] in CATEGORIE else "altro"}
        if r["nome"]:
            doc["nome"] = r["nome"]
        problemi = []
        valide = (r["lat"] is not None and r["lon"] is not None
                  and 18 <= r["lat"] <= 72 and -180 <= r["lon"] <= -64)
        if valide:
            doc["posizione"] = punto(r["lat"], r["lon"])
            coordinate = {k: v for k, v in {"datum": r["datum"], "accuratezza": r["acc"],
                                            "unita_accuratezza": r["acc_unita"]}.items() if v is not None}
            if coordinate:
                doc["coordinate"] = coordinate
            if r["datum"] == "UNKWN":
                problemi.append("datum_sconosciuto")
        else:
            problemi.append("coordinate_non_valide")   # es. 0,0 o longitudine con il segno sbagliato
        doc["nel_perimetro"] = valide and r["stato"] not in STATI_FUORI_CONTIGUI
        if r["stato"] in STATI_FUORI_CONTIGUI:
            problemi.append(STATI_FUORI_CONTIGUI[r["stato"]].lower())
        amministrativo = {k: v for k, v in {"stato_fips": r["stato"], "contea_fips": r["contea"],
                                            "bacino_huc8": r["huc8"]}.items() if v}
        if amministrativo:
            doc["amministrativo"] = amministrativo
        for campo, chiave in (("tipo_stazione", "tipo"), ("organizzazione", "org")):
            if r[chiave]:
                doc[campo] = r[chiave]
        if problemi:
            doc["problemi"] = problemi
        doc["misure"] = {"n": int(r["n"]), "primo_anno": int(r["a0"]), "ultimo_anno": int(r["a1"]),
                         "n_sostanze": int(r["ns"])}
        yield doc


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prova", action="store_true", help="conteggi ed esempi, senza scrivere nel database")
    a = p.parse_args()

    con = duckdb.connect()
    print("Leggo le stazioni e riassumo le misure (un paio di minuti)...")
    documenti = list(stazioni_waterbase(con)) + list(stazioni_wqp(con))
    import h3

    from collections import Counter
    print(f"{len(documenti)} stazioni")
    print("  per fonte:", dict(Counter(d["fonte"] for d in documenti)))
    print("  con posizione:", sum("posizione" in d for d in documenti))
    print("  nel perimetro:", sum(d["nel_perimetro"] for d in documenti))
    print("  problemi:", dict(Counter(x for d in documenti for x in d.get("problemi", []))))
    celle_f = PROC / "acque" / "celle_stazioni.parquet"
    esiti_f = PROC / "acque" / "celle_stazioni_esiti.parquet"
    if celle_f.exists() and esiti_f.exists():            # celle per l'analisi dallo script 14 (D25)
        import pandas as pd
        celle = pd.read_parquet(celle_f)
        esiti = pd.read_parquet(esiti_f).set_index("stazione_id")["esito"].to_dict()
        per_staz = {sid: [{"h3": r.h3, "h3_r3": h3.cell_to_parent(r.h3, 3), "peso": float(r.peso),
                           "origine": r.origine} for r in g.itertuples()]
                    for sid, g in celle.groupby("stazione_id")}
        for d in documenti:
            if d["_id"] in per_staz:
                d["celle"] = per_staz[d["_id"]]
            d["celle_esito"] = esiti.get(d["_id"], "non_valutata")
        
        print("  celle (D25):", dict(Counter(d["celle_esito"] for d in documenti)))
        print("  esagoni H3 (ris. 5) con stazioni nel perimetro:",
        len({c["h3"] for d in documenti if d["nel_perimetro"] for c in d.get("celle", [])}))
    else:
        print("  ATTENZIONE: manca processed/acque/celle_stazioni.parquet: stazioni senza `celle` "
              "(eseguire lo script 14 e poi di nuovo questo)")
    if a.prova:
        from pprint import pprint
        pprint(next(d for d in documenti if d["fonte"] == "Waterbase" and "posizione" in d), sort_dicts=False)
        pprint(next(d for d in documenti if d["fonte"] == "WQP" and "posizione" in d), sort_dicts=False)
        return

    from pymongo import MongoClient, ASCENDING, GEOSPHERE
    db = MongoClient(URI)[DATABASE]
    db.drop_collection(COLLEZIONE)
    db.create_collection(COLLEZIONE, validator=SCHEMA, validationLevel="strict", validationAction="error")
    for i in range(0, len(documenti), 10_000):
        db[COLLEZIONE].insert_many(documenti[i:i + 10_000], ordered=False)
        db[COLLEZIONE].create_index([("posizione", GEOSPHERE)])
    db[COLLEZIONE].create_index([("area", ASCENDING), ("paese", ASCENDING), ("categoria_acqua", ASCENDING)])
    db[COLLEZIONE].create_index([("corpo_idrico.codice", ASCENDING)])
    db[COLLEZIONE].create_index([("celle.h3", ASCENDING)])
    db[COLLEZIONE].create_index([("celle.h3_r3", ASCENDING)])
    db[COLLEZIONE].create_index([("celle_esito", ASCENDING)])
    print(f"Caricate {db[COLLEZIONE].count_documents({})} stazioni in {DATABASE}.{COLLEZIONE}")


if __name__ == "__main__":
    main()
