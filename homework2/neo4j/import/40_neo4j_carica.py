"""
Carica in Neo4j i dati gia' presenti in MongoDB (database lucciole), cosi' i due database hanno gli stessi dati.

Modello del grafo:
  (:Cella {h3})-[:VICINA]->(:Cella)
  (:ZonaTuristica {id, ...})-[:COPRE {peso}]->(:Cella)      (:ZonaTuristica)-[:HA_VISITE]->(:Visite {anno, visite, ...})
  (:RegioneTurismo {id, ...})-[:COPRE {peso}]->(:Cella)     (:RegioneTurismo)-[:HA_NOTTI]->(:Notti {anno, notti, codice})
  (:Pixel {id, ...})-[:IN_CELLA]->(:Cella)
  (:Osservazione {id, ...})-[:IN_CELLA]->(:Cella)
  (:Osservazione)-[:SU_PIXEL]->(:Pixel)
  (:Stazione {id, ...})-[:COPRE {peso, origine}]->(:Cella)
  (:Stazione)-[:HA_MISURA]->(:Misura {id, anno, ...})
  (:Misura)-[:CONTIENE {...}]->(:Sostanza {id})
  (:Cella)-[:HA_SFORZO]->(:Sforzo {anno, osservazioni, quadrati_1km})
  le soglie di soglie_comuni diventano proprieta' di (:Sostanza): soglia_ug_l, loq_mediano_europa_ug_l, ...

Le proprieta' semplici (numeri, testi, date) dei documenti vengono copiate cosi' come sono con SET n += props:
non serve elencare i campi uno per uno. Gli oggetti annidati e gli array diventano nodi o relazioni.

Uso (con MongoDB e Neo4j accesi):
  pip install neo4j pymongo h3
  export NEO4J_PASSWORD=la_tua_password
  python import/40_neo4j_carica.py
  python import/40_neo4j_carica.py --senza-vicine      # salta le relazioni VICINA tra celle
  python import/40_neo4j_carica.py --db lucciole_sample #caricamento del sample 
       - export NEO4J_PASSWORD=la_password_del_sample
       - export NEO4J_URI=bolt://localhost:LA_PORTA
Lo script si puo' rilanciare: usa MERGE sulle chiavi con vincolo di unicita', quindi non crea duplicati.
"""
import argparse
import os

from bson import Decimal128, ObjectId
from pymongo import MongoClient
from neo4j import GraphDatabase

MONGO_URI = "mongodb://localhost:27017"
MONGO_DB = "lucciole"
NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = "neo4j"
BATCH = 5000
LIMITE = None   # con --prova N si leggono solo N documenti per collezione

VINCOLI = [
    "CREATE CONSTRAINT cella_h3 IF NOT EXISTS FOR (c:Cella) REQUIRE c.h3 IS UNIQUE",
    "CREATE CONSTRAINT pixel_id IF NOT EXISTS FOR (p:Pixel) REQUIRE p.id IS UNIQUE",
    "CREATE CONSTRAINT osservazione_id IF NOT EXISTS FOR (o:Osservazione) REQUIRE o.id IS UNIQUE",
    "CREATE CONSTRAINT sforzo_id IF NOT EXISTS FOR (f:Sforzo) REQUIRE f.id IS UNIQUE",
    "CREATE CONSTRAINT zona_id IF NOT EXISTS FOR (z:ZonaTuristica) REQUIRE z.id IS UNIQUE",
    "CREATE CONSTRAINT regione_id IF NOT EXISTS FOR (r:RegioneTurismo) REQUIRE r.id IS UNIQUE",
    "CREATE CONSTRAINT visite_id IF NOT EXISTS FOR (v:Visite) REQUIRE v.id IS UNIQUE",
    "CREATE CONSTRAINT notti_id IF NOT EXISTS FOR (n:Notti) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT stazione_id IF NOT EXISTS FOR (s:Stazione) REQUIRE s.id IS UNIQUE",
    "CREATE CONSTRAINT misura_id IF NOT EXISTS FOR (m:Misura) REQUIRE m.id IS UNIQUE",
    "CREATE CONSTRAINT sostanza_id IF NOT EXISTS FOR (x:Sostanza) REQUIRE x.id IS UNIQUE",
]


def pulisci(v):
    """Rende il valore accettabile da Neo4j: ObjectId -> testo, Decimal128 -> numero, niente nulli nelle liste."""
    if isinstance(v, ObjectId):
        return str(v)
    if isinstance(v, Decimal128):
        return float(v.to_decimal())
    if isinstance(v, list):
        return [pulisci(x) for x in v if x is not None]
    return v


def semplici(doc, escludi=()):
    """Tiene solo i campi che Neo4j accetta come proprieta' (no oggetti, no array di oggetti)."""
    out = {}
    for k, v in doc.items():
        if k in escludi or k == "_id":
            continue
        if isinstance(v, (dict,)) or (isinstance(v, list) and any(isinstance(x, (dict, list)) for x in v)):
            continue
        out[k] = pulisci(v)
    return out


def piatti(doc, campo):
    """Appiattisce un oggetto annidato di valori semplici: eqs.media_annua_ug_l -> eqs_media_annua_ug_l."""
    return {f"{campo}_{k}": pulisci(v) for k, v in (doc.get(campo) or {}).items()
            if v is not None and not isinstance(v, (dict, list))}


def punto(doc):
    """Coordinate GeoJSON [lon, lat] -> (lon, lat), oppure None."""
    p = doc.get("posizione")
    if isinstance(p, dict) and p.get("coordinates"):
        return p["coordinates"][0], p["coordinates"][1]
    return None


def a_blocchi(cursore, n=BATCH):
    blocco = []
    for i, doc in enumerate(cursore):
        if LIMITE and i >= LIMITE:
            break
        blocco.append(doc)
        if len(blocco) >= n:
            yield blocco
            blocco = []
    if blocco:
        yield blocco


def esegui(sessione, query, righe):
    sessione.run(query, rows=righe).consume()


def props_pixel(d):
    """Proprieta' del pixel: campi semplici + copertura (8 gruppi) + serie annuali come liste parallele.

    Neo4j non accetta oggetti annidati come proprieta', quindi:
      copertura.gruppi.bosco -> uso_bosco (e cosi' via, per gli 8 gruppi) e copertura_fonte;
      anni[] -> liste allineate per posizione: anni, luce_nw, qualita_luce, passaggi, perdita_pct, perdita_cum_pct
    """
    props = semplici(d, escludi=("cella_h3",))
    cop = d.get("copertura") or {}
    if cop.get("fonte") is not None:
        props["copertura_fonte"] = cop["fonte"]
    
    for gruppo, val in (cop.get("gruppi") or {}).items():
        props[f"uso_{gruppo}"] = val
    for a in d.get("anni") or []:
        y = a.get("anno")
        if y is None:
            continue
        for campo, nome in (("luce_nw_cm2_sr", "luce_nw"), ("qualita_luce", "qualita_luce"),
                            ("passaggi", "passaggi"), ("perdita_pct", "perdita_pct"),
                            ("perdita_cumulata_pct", "perdita_cum_pct")):
            if a.get(campo) is not None:
                props[f"{nome}_{y}"] = a[campo]
    return props


def carica_celle_e_pixel(db, s):
    print("pixel ...")
    q = """
    UNWIND $rows AS r
    MERGE (c:Cella {h3: r.cella})
    MERGE (p:Pixel {id: r.id})
    SET p += r.props
    FOREACH (_ IN CASE WHEN r.lon IS NULL THEN [] ELSE [1] END |
        SET p.posizione = point({longitude: r.lon, latitude: r.lat}))
    MERGE (p)-[:IN_CELLA]->(c)
    """
    n = 0
    for blocco in a_blocchi(db.pixel.find()):
        righe = []
        for d in blocco:
            xy = punto(d)
            righe.append({
                "id": str(d["_id"]), "cella": d.get("cella_h3"),
                "props": props_pixel(d),
                "lon": xy[0] if xy else None, "lat": xy[1] if xy else None,
            })
        righe = [r for r in righe if r["cella"]]
        esegui(s, q, righe)
        n += len(righe)
    print(f"  {n} pixel")


def carica_sostanze(db, s):
    print("sostanze ...")
    q = "UNWIND $rows AS r MERGE (x:Sostanza {id: r.id}) SET x += r.props"
    righe = [{"id": str(d["_id"]), "props": {**semplici(d), **piatti(d, "eqs")}} for d in db.sostanze.find()]
    esegui(s, q, righe)
    print(f"  {len(righe)} sostanze")


def props_osservazione(d):
    """Campi semplici + uso e rilievo appiattiti (uso_*, rilievo_*); la data diventa una data Neo4j."""
    props = semplici(d, escludi=("cella_h3", "pixel"))
    for blocco in ("uso", "rilievo"):
        for nome, val in (d.get(blocco) or {}).items():
            if val is not None and not isinstance(val, (dict, list)):
                props[f"{blocco}_{nome}"] = val
    if d.get("data") is not None:
        props["data"] = d["data"].date()
    return props


def carica_osservazioni(db, s):
    print("osservazioni ...")
    q = """
    UNWIND $rows AS r
    MERGE (o:Osservazione {id: r.id})
    SET o += r.props
    FOREACH (_ IN CASE WHEN r.lon IS NULL THEN [] ELSE [1] END |
        SET o.posizione = point({longitude: r.lon, latitude: r.lat}))
    MERGE (c:Cella {h3: r.cella})
    MERGE (o)-[:IN_CELLA]->(c)
    WITH o, r
    OPTIONAL MATCH (p:Pixel {id: r.pixel})
    FOREACH (_ IN CASE WHEN p IS NULL THEN [] ELSE [1] END | MERGE (o)-[:SU_PIXEL]->(p))
    """
    n = 0
    for blocco in a_blocchi(db.osservazioni.find(), 2000):
        righe = []
        for d in blocco:
            if not d.get("cella_h3"):
                continue
            xy = punto(d)
            righe.append({
                "id": str(d["_id"]), "cella": d["cella_h3"], "pixel": str(d["pixel"]) if d.get("pixel") is not None else None,
                "props": props_osservazione(d),
                "lon": xy[0] if xy else None, "lat": xy[1] if xy else None,
            })
        esegui(s, q, righe)
        n += len(righe)
    print(f"  {n} osservazioni")


def carica_stazioni(db, s):
    print("stazioni ...")
    q = """
    UNWIND $rows AS r
    MERGE (st:Stazione {id: r.id})
    SET st += r.props
    FOREACH (_ IN CASE WHEN r.lon IS NULL THEN [] ELSE [1] END |
        SET st.posizione = point({longitude: r.lon, latitude: r.lat}))
    WITH st, r
    UNWIND r.celle AS cl
    MERGE (c:Cella {h3: cl.h3})
    MERGE (st)-[rel:COPRE]->(c)
    SET rel.peso = cl.peso, rel.origine = cl.origine
    """
    n = 0
    for blocco in a_blocchi(db.stazioni.find(), 2000):
        righe = []
        for d in blocco:
            xy = punto(d)
            celle = [{"h3": c.get("h3"), "peso": c.get("peso"), "origine": c.get("origine")}
                     for c in (d.get("celle") or []) if c.get("h3")]
            righe.append({
                "id": str(d["_id"]), "props": semplici(d),
                "lon": xy[0] if xy else None, "lat": xy[1] if xy else None,
                "celle": celle,
            })
        esegui(s, q, righe)
        n += len(righe)
    print(f"  {n} stazioni")


def carica_misure(db, s):
    print("misure annuali ...")
    q = """
    UNWIND $rows AS r
    MATCH (st:Stazione {id: r.stazione})
    MERGE (m:Misura {id: r.id})
    SET m += r.props
    MERGE (st)-[:HA_MISURA]->(m)
    WITH m, r
    UNWIND r.sostanze AS so
    MERGE (x:Sostanza {id: so.id})
    MERGE (m)-[rel:CONTIENE]->(x)
    SET rel += so.props
    """
    n = 0
    for blocco in a_blocchi(db.misure_annuali.find(), 200):
        righe = []
        for d in blocco:
            sostanze = []
            for e in (d.get("sostanze") or []):
                if isinstance(e, dict):
                    sid = e.get("id", e.get("_id"))
                    if sid is not None:
                        sostanze.append({"id": str(sid), "props": semplici(e, escludi=("id",))})
                elif e is not None:
                    sostanze.append({"id": str(e), "props": {}})
            righe.append({
                "id": str(d["_id"]), "stazione": str(d.get("stazione_id")),
                "props": {**semplici(d, escludi=("stazione_id",)), **piatti(d, "riepilogo")},
                "sostanze": sostanze,
            })
        esegui(s, q, righe)
        n += len(righe)
    print(f"  {n} misure")


def carica_turismo(db, s):
    """Zone turistiche NPS (visite per anno) e regioni NUTS 2 (notti per anno).

    Il campo confine (poligono) non si carica: Neo4j non ha un tipo poligono e le query usano le celle H3.
    """
    print("turismo ...")
    q_zone = """
    UNWIND $rows AS r
    MERGE (z:ZonaTuristica {id: r.id})
    SET z += r.props
    FOREACH (_ IN CASE WHEN r.lon IS NULL THEN [] ELSE [1] END |
        SET z.posizione = point({longitude: r.lon, latitude: r.lat}))
    FOREACH (cl IN r.celle |
        MERGE (c:Cella {h3: cl.h3})
        MERGE (z)-[rel:COPRE]->(c)
        SET rel.peso = cl.peso)
    FOREACH (v IN r.serie |
        MERGE (n:Visite {id: r.id + ':' + toString(v.anno)})
        SET n.anno = v.anno, n.visite = v.visite, n.posizione_classifica = v.posizione_classifica
        MERGE (z)-[:HA_VISITE]->(n))
    """
    q_reg = """
    UNWIND $rows AS r
    MERGE (g:RegioneTurismo {id: r.id})
    SET g += r.props
    FOREACH (_ IN CASE WHEN r.lon IS NULL THEN [] ELSE [1] END |
        SET g.posizione = point({longitude: r.lon, latitude: r.lat}))
    FOREACH (cl IN r.celle |
        MERGE (c:Cella {h3: cl.h3})
        MERGE (g)-[rel:COPRE]->(c)
        SET rel.peso = cl.peso)
    FOREACH (v IN r.serie |
        MERGE (n:Notti {id: r.id + ':' + toString(v.anno)})
        SET n.anno = v.anno, n.notti = v.notti, n.codice = v.codice
        MERGE (g)-[:HA_NOTTI]->(n))
    """

    def riga(d, serie_campo, serie_chiavi):
        props = semplici(d, escludi=("celle", serie_campo))
        for nome, val in (d.get("tipo_unita") or {}).items():
            props[f"tipo_{nome}"] = val
        xy = punto(d)
        return {
            "id": str(d["_id"]), "props": props,
            "lon": xy[0] if xy else None, "lat": xy[1] if xy else None,
            "celle": [{"h3": c["h3"], "peso": c.get("peso")} for c in (d.get("celle") or []) if c.get("h3")],
            "serie": [{k: e.get(k) for k in serie_chiavi} for e in (d.get(serie_campo) or []) if e.get("anno") is not None],
        }

    zone = [riga(d, "visite", ("anno", "visite", "posizione_classifica")) for d in db.zone_turistiche.find()]
    esegui(s, q_zone, zone)
    print(f"  {len(zone)} zone turistiche")
    reg = [riga(d, "notti", ("anno", "notti", "codice")) for d in db.regioni_turismo.find()]
    esegui(s, q_reg, reg)
    print(f"  {len(reg)} regioni turismo")


def carica_sforzo(db, s):
    """Sforzo di osservazione degli insetti per cella e anno: nodi Sforzo collegati alla cella."""
    print("sforzo insetti ...")
    q = """
    UNWIND $rows AS r
    MERGE (c:Cella {h3: r.id})
    SET c.h3_r3 = r.h3_r3, c.sforzo_osservazioni = r.tot_oss, c.sforzo_anni_con_dati = r.tot_anni
    FOREACH (a IN r.anni |
        MERGE (f:Sforzo {id: r.id + ':' + toString(a.anno)})
        SET f.anno = a.anno, f.osservazioni = a.osservazioni, f.quadrati_1km = a.quadrati_1km
        MERGE (c)-[:HA_SFORZO]->(f))
    """
    n = 0
    for blocco in a_blocchi(db.sforzo_insetti.find(), 2000):
        righe = []
        for d in blocco:
            tot = d.get("totale") or {}
            righe.append({
                "id": str(d["_id"]), "h3_r3": d.get("cella_h3_r3"),
                "tot_oss": tot.get("osservazioni"), "tot_anni": tot.get("anni_con_dati"),
                "anni": [{"anno": a.get("anno"), "osservazioni": a.get("osservazioni"),
                          "quadrati_1km": a.get("quadrati_1km")}
                         for a in (d.get("anni") or []) if a.get("anno") is not None],
            })
        esegui(s, q, righe)
        n += len(righe)
    print(f"  {n} celle con sforzo")


def carica_soglie(db, s):
    """Soglie comuni per sostanza: si aggiungono come proprieta' ai nodi Sostanza gia' caricati."""
    print("soglie sostanze ...")
    q = """
    UNWIND $rows AS r
    MATCH (x:Sostanza {id: r.id})
    SET x += r.props
    RETURN count(x) AS n
    """
    righe = []
    for d in db.soglie_comuni.find():
        props = semplici(d)
        props = {("soglia_" + k if k in ("periodo", "criterio") else k): v for k, v in props.items()}
        righe.append({"id": str(d["_id"]), "props": props})
    trovate = s.run(q, rows=righe).single()["n"]
    print(f"  {trovate} soglie collegate a una sostanza su {len(righe)}")


def carica_vicine(s):
    """Relazioni VICINA tra celle H3 adiacenti (solo tra celle gia' presenti nel grafo)."""
    import h3
    print("celle vicine ...")
    celle = [r["h3"] for r in s.run("MATCH (c:Cella) RETURN c.h3 AS h3")]
    presenti = set(celle)
    coppie = []
    for c in celle:
        # h3 v4: grid_ring; h3 v3: k_ring
        vicini = h3.grid_ring(c, 1) if hasattr(h3, "grid_ring") else h3.k_ring(c, 1) - {c}
        coppie += [{"a": c, "b": v} for v in vicini if v in presenti]
    q = """
    UNWIND $rows AS r
    MATCH (a:Cella {h3: r.a}), (b:Cella {h3: r.b})
    MERGE (a)-[:VICINA]->(b)
    """
    for i in range(0, len(coppie), BATCH):
        esegui(s, q, coppie[i:i + BATCH])
    print(f"  {len(coppie)} relazioni VICINA")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--senza-vicine", action="store_true")
    ap.add_argument("--prova", type=int, metavar="N", help="carica solo N documenti per collezione (per provare)")

    ap.add_argument("--db", default=MONGO_DB, help="database MongoDB da leggere (per il sample: lucciole_sample)")
    ap.add_argument("--svuota", action="store_true", help="cancella prima tutto il grafo")

    args = ap.parse_args()
    global LIMITE
    LIMITE = args.prova

    db = MongoClient(MONGO_URI)[args.db]
    # senza NEO4J_PASSWORD ci si collega senza autenticazione (utile se in neo4j.conf auth e' disabilitata)
    password = os.environ.get("NEO4J_PASSWORD")
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, password) if password else None)
    try:
        driver.verify_connectivity()
    except Exception as e:
        raise SystemExit(f"Neo4j non raggiungibile o credenziali errate ({NEO4J_URI}, utente {NEO4J_USER}): {e}")
    with driver.session() as s:
        if args.svuota:
            # a blocchi: un'unica transazione sul grafo completo supera dbms.memory.transaction.total.max
            s.run("MATCH ()-[r]->() CALL (r) { DELETE r } IN TRANSACTIONS OF 50000 ROWS").consume()
            s.run("MATCH (n) CALL (n) { DELETE n } IN TRANSACTIONS OF 50000 ROWS").consume()
        for v in VINCOLI:
            s.run(v).consume()
        carica_sostanze(db, s)
        carica_soglie(db, s)
        carica_celle_e_pixel(db, s)
        carica_osservazioni(db, s)
        carica_stazioni(db, s)
        carica_misure(db, s)
        carica_turismo(db, s)
        carica_sforzo(db, s)
        if not args.senza_vicine:
            carica_vicine(s)
    driver.close()
    print("fatto")


if __name__ == "__main__":
    main()