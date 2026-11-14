"""
Carica in MongoDB la collezione `misure_annuali` (database `lucciole`).

Un documento per stazione e anno: l'elenco delle sostanze misurate quell'anno in quella stazione,
ciascuna con numero di campioni, frequenza di rilevamento, concentrazione media e massima, superamenti
delle soglie europee (EQS). Invece di ~57 milioni di misure singole, ~167.000 documenti (2012-2023).

Va eseguito DOPO 30_mongo_sostanze.py e 31_mongo_stazioni.py: legge le soglie EQS dal file delle sostanze
e copia da `stazioni` i campi usati per filtrare (area, paese, categoria d'acqua, perimetro, posizione, celle).

Fonti: processed/waterbase/misure_pesticidi.parquet, processed/wqp/misure_pesticidi.parquet,
       processed/waterbase/sostanze_eea.csv

Regole di calcolo (le stesse dell'indicatore EEA, vedi docs/decisioni_aperte.md, D9):
  - rilevata = QUANTIFICATA: valore > 0, non segnato sotto il limite e STRETTAMENTE sopra il limite del
    laboratorio, se il limite e' noto. La stessa definizione per Europa e USA. Un valore uguale al limite non e' un
    rilevamento: in Waterbase il 57% delle misure prima contate come rilevate (971.361 su 1.704.524, 2012-2023;
    870.454 italiane) aveva valore identico al limite, senza il codice "sotto il limite": erano non rilevati scritti
    con il valore del limite (04/11/2026, decisione D6 in docs/decisioni_aperte.md). Nel WQP il caso e' raro (1,4%).
    Nel WQP alcune agenzie (es. il Florida) scrivono un valore anche per i campioni non rilevati (il limite
    strumentale, con il codice **U** nei commenti): con questa regola non contano piu' come rilevamenti. I campioni segnalati come presenti ma non quantificati restano nel
    campo `tracce` (solo WQP), per eventuali analisi di sensibilita';
  - USA: si conta per CAMPIONE (ActivityIdentifier), non per riga: le analisi ripetute della stessa sostanza
    sullo stesso campione (frazioni diverse, repliche, metodi) valgono un campione solo, rilevato se almeno una
    analisi ha quantificato la sostanza; la concentrazione del campione e' il massimo quantificato, altrimenti
    meta' del limite piu' basso (04/11/2026, decisione D5 in docs/decisioni_aperte.md). In Europa ogni riga
    Waterbase e' gia' un campione distinto (identificativo EEA univoco);
  - un valore uguale a zero o negativo NON e' un rilevamento: nel WQP alcune organizzazioni (SRA, INSTOR, CEDEN)
    scrivono "non rilevato, sotto 0,01" come -0.01 (222.961 misure), e 438.064 misure sono "rilevate" con valore 0.
    Si trattano come non rilevate, con limite = valore assoluto se il limite manca (scoperto dalla validazione
    $jsonSchema al primo caricamento, 04/11/2026);
  - un limite di quantificazione uguale a zero (o negativo) e' un limite NON DICHIARATO e si tratta come mancante:
    i Paesi Bassi lasciano il limite a 0 per i valori quantificati (31.417 delle 33.631 misure Waterbase con limite 0;
    nel WQP sono 8.087). Senza correzione loq_mediano scenderebbe a 0 e la stazione-anno risulterebbe "giudicabile"
    rispetto alla soglia anche quando non lo e' (04/11/2026, decisione D7 in docs/decisioni_aperte.md);
  - media: i valori sotto il limite di quantificazione valgono LOQ/2, mai zero;
  - superamenti_mac: campioni quantificati sopra la soglia massima ammissibile (MAC-EQS);
  - supera_eqs_media: media annua sopra la soglia di media annua (AA-EQS), solo se la sostanza e' stata
    rilevata almeno una volta; loq_mediano permette di riconoscere i casi in cui il limite di laboratorio
    e' troppo alto per giudicare;
  - soglia comune di rilevamento (analisi di sensibilita', decisione D8): per ogni sostanza misurata in entrambe
    le aree, soglia = il piu' alto dei due limiti di quantificazione mediani (Europa, USA) nel periodo caricato,
    salvata nella collezione `soglie_comuni`. Per ogni sostanza-stazione-anno: n_sc = campioni con limite <= soglia
    (o senza limite ma quantificati), rilevate_sc = quelli quantificati sopra la soglia. I campioni con limite
    sopra la soglia restano fuori, perche' non possono dire se la sostanza e' sopra la soglia. Cosi' un laboratorio
    molto sensibile (es. Paesi Bassi per il lindano, limite ~0,0001 ug/L) non conta come "rilevato" cio' che altrove
    non si potrebbe vedere;
  - Waterbase: si escludono le misure segnalate come anomale dall'EEA; si usano solo le misure singole
    (le medie annuali trasmesse a parte non entrano: decisione D9 in docs/decisioni_aperte.md).

Scelte di modello:
  - pattern "bucket": un documento raccoglie le sostanze di una stazione in un anno (array limitato: al massimo
    ~360 elementi), invece di un documento per misura;
  - riferimenti: stazione_id -> stazioni._id, sostanze[].id -> sostanze._id (codice EEA, se la sostanza e' nell'elenco);
  - "extended reference": area, paese, categoria_acqua, nel_perimetro, posizione e celle (D25) copiati dalla
    stazione, per filtrare e aggregare per cella senza $lookup. `celle` c'e' solo per le stazioni usabili per cella;
    la sua forma (pesi che sommano a 1) e' controllata dalla validazione della collezione `stazioni`;
  - riepilogo (pattern "computed"): solo i conteggi usati nei filtri delle query, cioe' sostanze rilevate e
    superamenti delle soglie. Numero di sostanze e di analisi non si salvano: si ricavano dall'array con $size e
    $sum. La coerenza tra riepilogo e array e' controllata dal validatore con $expr: un inserimento o un
    aggiornamento che li rende diversi viene rifiutato (decisione D24);
  - un valore sconosciuto non si scrive.

Uso (dalla cartella del progetto):
  python scripts/32_mongo_misure_annuali.py --prova          # conteggi e un documento di esempio
  python scripts/32_mongo_misure_annuali.py                  # carica il 2012-2023 (valutazione A)
  python scripts/32_mongo_misure_annuali.py --da 2001        # carica il 2001-2023 (valutazione B)
"""
import argparse
import tempfile
import time
from pathlib import Path

import duckdb

from comune import ROOT

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
COLLEZIONE = "misure_annuali"
COLLEZIONE_SOGLIE = "soglie_comuni"
PROC = ROOT / "processed"
LOTTO = 2_000

SCHEMA_SOSTANZA = {
    "bsonType": "object",
    "description": "Misure di una sostanza nella stazione in quell'anno",
    "required": ["n", "rilevate", "freq"],
    "properties": {
        "id": {"bsonType": "string", "pattern": "^(CAS|EEA)_", "description": "Codice della sostanza (_id in sostanze)"},
        "nome": {"bsonType": "string", "description": "Nome della sostanza (copiato da sostanze)"},
        "n": {"bsonType": ["int", "long"], "minimum": 1, "description": "Numero di campioni analizzati"},
        "rilevate": {"bsonType": ["int", "long"], "minimum": 0,
                     "description": "Campioni con valore sopra il limite di quantificazione (D6)"},
        "freq": {"bsonType": "double", "minimum": 0, "maximum": 1,
                 "description": "Frequenza di rilevamento: rilevate / n"},
        "media_ug_l": {"bsonType": "double", "minimum": 0,
                       "description": "Concentrazione media in microgrammi per litro; sotto il limite vale meta' del limite"},
        "max_ug_l": {"bsonType": "double", "minimum": 0, "description": "Concentrazione massima misurata, microgrammi per litro"},
        "loq_mediano_ug_l": {"bsonType": "double", "minimum": 0,
                             "description": "Limite di quantificazione mediano dei laboratori (limiti <= 0 = non dichiarati, D7)"},
        "superamenti_mac": {"bsonType": ["int", "long"], "minimum": 0,
                            "description": "Campioni sopra la soglia massima ammissibile (MAC-EQS)"},
        "tracce": {"bsonType": ["int", "long"], "minimum": 1,
                   "description": "Solo WQP: campioni segnalati presenti ma non quantificati"},
        "supera_eqs_media": {"bsonType": "bool",
                             "description": "Vero se la media dell'anno supera la soglia di media annua (AA-EQS)"},
        "n_sc": {"bsonType": ["int", "long"], "minimum": 1,
                 "description": "Campioni confrontabili alla soglia comune Europa-USA (D8)"},
        "rilevate_sc": {"bsonType": ["int", "long"], "minimum": 0,
                        "description": "Campioni quantificati sopra la soglia comune (D8)"},
    },
}
# Coerenza del riepilogo (D24): ogni conteggio deve essere uguale a quello ricalcolato dall'array `sostanze`.
# $jsonSchema controlla la forma dei campi, non i rapporti tra loro: per questo serve $expr.
COERENZA_RIEPILOGO = {"$and": [
    {"$eq": ["$riepilogo.n_rilevate",
             {"$size": {"$filter": {"input": "$sostanze", "as": "s", "cond": {"$gt": ["$$s.rilevate", 0]}}}}]},
    {"$eq": [{"$ifNull": ["$riepilogo.superamenti_mac", 0]}, {"$sum": "$sostanze.superamenti_mac"}]},
    {"$eq": [{"$ifNull": ["$riepilogo.sopra_eqs_media", 0]},
             {"$size": {"$filter": {"input": "$sostanze", "as": "s",
                                    "cond": {"$eq": ["$$s.supera_eqs_media", True]}}}}]},
]}
SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "title": "Misure di pesticidi di una stazione in un anno (bucket: tutte le sostanze dell'anno in un documento)",
        "required": ["_id", "stazione_id", "anno", "fonte", "area", "paese", "categoria_acqua",
                     "nel_perimetro", "riepilogo", "sostanze"],
        "properties": {
            "_id": {"bsonType": "string", "description": "Codice della stazione seguito dall'anno (es. WB:FR123:2020)"},
            "stazione_id": {"bsonType": "string", "pattern": "^(WB|WQP):",
                            "description": "Riferimento alla stazione (_id in stazioni)"},
            "anno": {"bsonType": "int", "minimum": 1990, "maximum": 2025, "description": "Anno delle misure"},
            "fonte": {"enum": ["Waterbase", "WQP"], "description": "Copiato dalla stazione (riferimento esteso)"},
            "area": {"enum": ["Europa", "USA"], "description": "Copiato dalla stazione (riferimento esteso)"},
            "paese": {"bsonType": "string", "description": "Copiato dalla stazione (riferimento esteso)"},
            "categoria_acqua": {"bsonType": "string", "description": "Copiato dalla stazione (riferimento esteso)"},
            "nel_perimetro": {"bsonType": "bool", "description": "Copiato dalla stazione (riferimento esteso)"},
            "posizione": {"bsonType": "object",
                          "description": "Copiato dalla stazione: punto GeoJSON, per le ricerche geografiche senza $lookup"},
            "celle": {"bsonType": "array",
                      "description": "Copiato dalla stazione: esagoni H3 con peso (D25); la forma e' controllata in stazioni"},
            "riepilogo": {
                "bsonType": "object",
                "description": "Conteggi dell'anno ricavati dall'array sostanze (pattern computed); la coerenza e' "
                               "controllata dal validatore con $expr",
                "required": ["n_rilevate"],
                "properties": {
                    "n_rilevate": {"bsonType": ["int", "long"], "minimum": 0,
                                   "description": "Sostanze rilevate almeno una volta nell'anno"},
                    "superamenti_mac": {"bsonType": ["int", "long"], "minimum": 0,
                                        "description": "Campioni sopra la soglia massima ammissibile, tutte le sostanze"},
                    "sopra_eqs_media": {"bsonType": ["int", "long"], "minimum": 0,
                                        "description": "Sostanze con media annua sopra la soglia di media annua"},
                },
            },
            "sostanze": {"bsonType": "array", "minItems": 1, "items": SCHEMA_SOSTANZA,
                         "description": "Una voce per ogni sostanza misurata nell'anno"},
        },
    },
    "$expr": COERENZA_RIEPILOGO,
}


def prepara_soglie(con, da, a):
    """Tabella temporanea `soglia_comune` (decisione D8): per ogni sostanza dell'elenco EEA misurata in Europa e
    negli USA, il limite di quantificazione mediano di ciascuna area nel periodo e il piu' alto dei due.
    I limiti <= 0 non contano (decisione D7). Restituisce le righe, per la collezione `soglie_comuni`."""
    con.execute(f"""
        create or replace temp table soglia_comune as
        with eu as (select sostanza as id, median(loq_ug_l) as loq_eu
                    from '{PROC / 'waterbase' / 'misure_pesticidi.parquet'}'
                    where anno between {da} and {a} and not coalesce(anomalo_eea, false) and loq_ug_l > 0
                    group by 1),
             us as (select sostanza_eea as id, median(loq_ug_l) as loq_us
                    from '{PROC / 'wqp' / 'misure_pesticidi.parquet'}'
                    where anno between {da} and {a} and sostanza_eea is not null and loq_ug_l > 0
                    group by 1)
        select id, loq_eu, loq_us, greatest(loq_eu, loq_us) as soglia from eu join us using (id)""")
    return con.execute("select id, loq_eu, loq_us, soglia from soglia_comune order by id").fetchall()


def query(da, a):
    """Una riga per stazione, anno e sostanza, ordinate per stazione e anno: i documenti si compongono in Python.
    (Far costruire a DuckDB direttamente le liste annidate richiede molta piu' memoria.)
    Richiede la tabella temporanea `soglia_comune` (prepara_soglie) nella stessa connessione."""
    eqs = f"read_csv('{PROC / 'waterbase' / 'sostanze_eea.csv'}', header=true)"
    # "quant" usa ">" e non ">=": un valore uguale al limite non e' un rilevamento (decisione D6)
    # un limite <= 0 e' un limite non dichiarato, non un limite nullo: si tratta come mancante (decisione D7)
    wb = f"""
        select 'WB:' || m.stazione as stazione_id, m.anno::int as anno, m.sostanza as id, null::varchar as nome,
               q.quant as rilevata, false as traccia,
               case when q.quant then m.valore_ug_l
                    else coalesce(m.loq_ug_l, case when m.valore_ug_l > 0 then m.valore_ug_l end) / 2 end as conc,
               case when q.quant then m.valore_ug_l end as quantificato,
               coalesce(m.loq_ug_l, case when m.sotto_loq and m.valore_ug_l > 0 then m.valore_ug_l end) as loq
        from (select * replace (case when loq_ug_l > 0 then loq_ug_l end as loq_ug_l)
              from '{PROC / 'waterbase' / 'misure_pesticidi.parquet'}') m,
             lateral (select not m.sotto_loq and m.valore_ug_l > 0
                             and (m.loq_ug_l is null or m.valore_ug_l > m.loq_ug_l) as quant) q
        where m.anno between {da} and {a} and not coalesce(m.anomalo_eea, false)"""
    # WQP: prima una riga per analisi, poi una per CAMPIONE (bottiglia, ActivityIdentifier): lo stesso campione puo'
    # avere piu' analisi della stessa sostanza (frazione disciolta e totale, repliche, metodi diversi).
    # Un campione conta una volta sola ed e' "rilevato" se almeno una delle sue analisi ha quantificato la sostanza.
    wqp = f"""
        with analisi as (
            select m.stazione, m.anno::int as anno, m.attivita, m.sostanza_eea, m.sostanza_nome,
                   q.quant,
                   coalesce(m.rilevato, false) and not q.quant and coalesce(m.valore_ug_l, 1) > 0 as traccia,
                   case when q.quant then m.valore_ug_l
                        else coalesce(m.loq_ug_l, case when m.valore_ug_l < 0 then -m.valore_ug_l end) / 2 end as conc,
                   case when q.quant then m.valore_ug_l end as quantificato,
                   coalesce(m.loq_ug_l, case when m.valore_ug_l < 0 then -m.valore_ug_l end) as loq
            from (select * replace (case when loq_ug_l > 0 then loq_ug_l end as loq_ug_l)
                  from '{PROC / 'wqp' / 'misure_pesticidi.parquet'}') m,
                 lateral (select m.valore_ug_l > 0 and not coalesce(m.sotto_loq, false)
                                 and (m.loq_ug_l is null or m.valore_ug_l > m.loq_ug_l) as quant) q
            where m.anno between {da} and {a}
              and (m.rilevato or m.loq_ug_l is not null or m.valore_ug_l is not null))
        select 'WQP:' || stazione, anno, any_value(sostanza_eea), any_value(sostanza_nome),
               bool_or(quant),
               bool_or(traccia) and not bool_or(quant),
               case when bool_or(quant) then max(quantificato) else min(loq) / 2 end,
               max(quantificato),
               min(loq)
        from analisi
        group by stazione, anno, coalesce(sostanza_eea, 'nome:' || sostanza_nome),
                 coalesce(attivita, 'riga:' || hash(stazione, anno, sostanza_nome, conc, loq)::varchar)
    """   # in "analisi" l'ultima condizione esclude le righe senza esito (ne' valore, ne' limite)
    return f"""
        with tutte as ({wb} union all select * from ({wqp})),
        per_sostanza as (
            select t.stazione_id, t.anno, any_value(t.id) as id,
                   case when any_value(t.id) is null then any_value(t.nome) end as nome,
                   count(*) as n, count(*) filter (where t.rilevata) as rilevate,
                   count(*) filter (where t.traccia) as tracce,
                   avg(t.conc) as media, max(t.quantificato) as massimo, median(t.loq) as loq_mediano,
                   count(*) filter (where t.quantificato > e.mac_eqs_ug_l) as superamenti_mac,
                   any_value(e.aa_eqs_ug_l) as aa_eqs, any_value(e.mac_eqs_ug_l) as mac_eqs,
                   count(*) filter (where t.loq <= sc.soglia or (t.loq is null and t.rilevata
                                                                 and sc.soglia is not null)) as n_sc,
                   count(*) filter (where (t.loq <= sc.soglia or t.loq is null)
                                    and t.rilevata and t.quantificato > sc.soglia) as rilevate_sc
            from tutte t left join {eqs} e on t.id = e.codice
                         left join soglia_comune sc on t.id = sc.id
            group by t.stazione_id, t.anno, coalesce(t.id, 'nome:' || t.nome))
        select stazione_id, anno, id, nome, n, rilevate, tracce, media, massimo, loq_mediano, superamenti_mac,
               aa_eqs, mac_eqs, n_sc, rilevate_sc
        from per_sostanza
        order by stazione_id, anno, coalesce(id, nome)"""


COLONNE = ["stazione_id", "anno", "id", "nome", "n", "rilevate", "tracce", "media", "massimo", "loq_mediano",
           "superamenti_mac", "aa_eqs", "mac_eqs", "n_sc", "rilevate_sc"]


def sostanza(r):
    """Sotto-documento di una sostanza da una riga piatta; i valori sconosciuti non si scrivono."""
    d = {}
    if r["id"]:
        d["id"] = r["id"]
    if r["nome"]:
        d["nome"] = r["nome"]
    d["n"], d["rilevate"] = int(r["n"]), int(r["rilevate"])
    d["freq"] = d["rilevate"] / d["n"]
    if r["tracce"]:
        d["tracce"] = int(r["tracce"])        # segnalate presenti ma non quantificate (solo WQP)
    if r["media"] is not None:
        d["media_ug_l"] = float(r["media"])
    if r["massimo"] is not None:
        d["max_ug_l"] = float(r["massimo"])
    if r["loq_mediano"] is not None:
        d["loq_mediano_ug_l"] = float(r["loq_mediano"])
    if r["mac_eqs"] is not None:
        d["superamenti_mac"] = int(r["superamenti_mac"])
    if r["aa_eqs"] is not None and d["rilevate"] > 0 and r["media"] is not None:
        d["supera_eqs_media"] = bool(r["media"] > r["aa_eqs"])
    if r["n_sc"]:                              # solo sostanze con soglia comune e campioni confrontabili (D8)
        d["n_sc"], d["rilevate_sc"] = int(r["n_sc"]), int(r["rilevate_sc"])
    return d


def documento(stazione_id, anno, lista, stazione):
    doc = {"_id": f"{stazione_id}:{anno}", "stazione_id": stazione_id, "anno": int(anno)}
    for campo in ("fonte", "area", "paese", "categoria_acqua", "nel_perimetro", "posizione", "celle"):
        if campo in stazione:
            doc[campo] = stazione[campo]
    doc["riepilogo"] = {
        "n_rilevate": sum(1 for s in lista if s["rilevate"] > 0),
        "superamenti_mac": sum(s.get("superamenti_mac", 0) for s in lista),
        "sopra_eqs_media": sum(1 for s in lista if s.get("supera_eqs_media")),
    }
    doc["sostanze"] = lista
    return doc


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--da", type=int, default=2012, help="primo anno (predefinito 2012)")
    p.add_argument("--a", type=int, default=2023, help="ultimo anno (predefinito 2023)")
    p.add_argument("--prova", action="store_true", help="conteggi e un esempio, senza scrivere nel database")
    a = p.parse_args()

    from pymongo import MongoClient, ASCENDING, GEOSPHERE
    db = MongoClient(URI)[DATABASE]
    print("Leggo le stazioni da MongoDB...")
    stazioni = {d["_id"]: d for d in db.stazioni.find(
        {}, {"fonte": 1, "area": 1, "paese": 1, "categoria_acqua": 1, "nel_perimetro": 1, "posizione": 1,
             "celle": 1})}
    if not stazioni:
        raise SystemExit("La collezione `stazioni` e' vuota: eseguire prima scripts/31_mongo_stazioni.py")
    if not any("celle" in s for s in stazioni.values()):
        print("  ATTENZIONE: nessuna stazione ha il campo `celle` (D25): eseguire lo script 31 con "
              "processed/acque/celle_stazioni.parquet presente")

    print(f"Calcolo le misure annuali {a.da}-{a.a} con DuckDB, un anno alla volta (qualche minuto)...")
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false")
    # i file temporanei di DuckDB (se la memoria non basta) vanno nella cartella temporanea di sistema,
    # non nella cartella del progetto
    con.execute(f"SET temp_directory = '{(Path(tempfile.gettempdir()) / 'lucciole_duckdb').as_posix()}'")
    soglie = prepara_soglie(con, a.da, a.a)
    print(f"  soglia comune di rilevamento (D8): {len(soglie)} sostanze misurate in entrambe le aree")
    if not a.prova:
        db.drop_collection(COLLEZIONE)
        db.create_collection(COLLEZIONE, validator=SCHEMA, validationLevel="strict", validationAction="error")
        db.drop_collection(COLLEZIONE_SOGLIE)
        db[COLLEZIONE_SOGLIE].insert_many([
            {"_id": i, "loq_mediano_europa_ug_l": float(eu), "loq_mediano_usa_ug_l": float(us),
             "soglia_ug_l": float(sc), "periodo": f"{a.da}-{a.a}",
             "criterio": "il piu' alto dei due limiti di quantificazione mediani (Europa, USA); limiti <= 0 esclusi"}
            for i, eu, us, sc in soglie])

    caricati, senza_stazione, esempio = 0, 0, None
    for anno_corrente in range(a.da, a.a + 1):          # un anno per volta: meno memoria
        risultato = con.execute(query(anno_corrente, anno_corrente))
        lotto, chiave, lista = [], None, []

        def chiudi():                       # completa il documento della stazione-anno corrente
            nonlocal senza_stazione, esempio
            if chiave is None:
                return
            if chiave[0] not in stazioni:
                senza_stazione += 1
                return
            doc = documento(chiave[0], chiave[1], lista, stazioni[chiave[0]])
            if esempio is None and doc["riepilogo"]["n_rilevate"] >= 3 and doc["paese"] == "IT":
                esempio = doc
            lotto.append(doc)

        while righe := risultato.fetchmany(20_000):
            for riga in righe:
                r = dict(zip(COLONNE, riga))
                if (r["stazione_id"], r["anno"]) != chiave:
                    chiudi()
                    chiave, lista = (r["stazione_id"], r["anno"]), []
                lista.append(sostanza(r))
            if len(lotto) >= LOTTO:
                caricati += len(lotto)
                if not a.prova:
                    db[COLLEZIONE].insert_many(lotto, ordered=False)
                lotto.clear()
        chiudi()
        caricati += len(lotto)
        if not a.prova and lotto:
            db[COLLEZIONE].insert_many(lotto, ordered=False)
        print(f"\r  anno {anno_corrente}: {caricati:,} documenti in tutto ({time.time() - t0:.0f} s)",
              end="", flush=True)
    print()
    if senza_stazione:
        print(f"  attenzione: {senza_stazione} stazioni-anno senza stazione corrispondente (saltate)")

    if a.prova:
        from pprint import pprint
        if esempio:
            esempio["sostanze"] = esempio["sostanze"][:3] + [f"... altre {len(esempio['sostanze']) - 3} sostanze"]
            pprint(esempio, sort_dicts=False)
        print(f"Prova: {caricati:,} documenti pronti, nulla scritto nel database.")
        return

    c = db[COLLEZIONE]
    c.create_index([("stazione_id", ASCENDING), ("anno", ASCENDING)], unique=True)
    c.create_index([("area", ASCENDING), ("anno", ASCENDING)])
    c.create_index([("sostanze.id", ASCENDING), ("anno", ASCENDING)])     # multikey: cerca una sostanza
    c.create_index([("posizione", GEOSPHERE)])
    c.create_index([("celle.h3", ASCENDING), ("anno", ASCENDING)])        # multikey: aggregazioni per cella (D25)
    c.create_index([("celle.h3_r3", ASCENDING), ("anno", ASCENDING)])     # ... e a risoluzione 3
    con_celle = c.count_documents({"celle": {"$exists": True}})
    print(f"Caricati {c.count_documents({}):,} documenti in {DATABASE}.{COLLEZIONE} ({time.time() - t0:.0f} s); "
          f"con celle: {con_celle:,}")


if __name__ == "__main__":
    main()