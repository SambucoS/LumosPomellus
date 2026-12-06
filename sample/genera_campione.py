"""Estrae un campione casuale di 1000 documenti per collezione dal database `lucciole`.

Uso (con MongoDB acceso):
  python sample/genera_campione.py

Scrive sample/<collezione>.json (JSON esteso di MongoDB, leggibile con bson.json_util) e
sample/indici.json: gli indici (oltre a _id) delle stesse collezioni nel database completo,
che sample/carica_sample.py ricrea sul campione.
Le collezioni con meno di 1000 documenti vengono esportate per intero.
Il campione e' casuale: a ogni esecuzione i documenti cambiano.

Il campione e' coerente tra le collezioni. Estraendole ognuna per conto suo, quasi nessun
documento si collegherebbe a un altro (su centinaia di migliaia di pixel, i 1000 estratti
non contengono i pixel delle 1000 osservazioni estratte) e le operazioni di crud/ non
avrebbero dati su cui lavorare. Quindi:
  - osservazioni: 1000 a caso; poi i pixel a cui puntano (campo `pixel`), completati con
    pixel a caso fino a 1000;
  - misure_annuali: 1000 a caso; poi le stazioni a cui appartengono (campo `stazione_id`),
    completate con stazioni a caso fino a 1000;
  - le altre collezioni: 1000 a caso (le piu' piccole per intero; zone_turistiche e
    regioni_turismo hanno meno di 1000 documenti e restano complete);
  - pixel: in piu', tutti i pixel delle 7 celle usate dalla pipeline P3 (CELLE_P3), altrimenti
    nel campione non ci sarebbe nessun pixel per il confronto tra una cella e i suoi vicini.
    Per questo `pixel` puo' avere piu' di 1000 documenti.
"""
from pathlib import Path

from bson import json_util
from pymongo import MongoClient

MONGO_URI = "mongodb://localhost:27017"
MONGO_DB = "lucciole"
N = 1000
CARTELLA = Path(__file__).resolve().parent

# Cella H3 usata da queries/P3_pressioni_confronto.js e i suoi 6 vicini (h3.grid_ring):
# in un'applicazione li calcolerebbe l'interfaccia, qui sono fissi come esempio.
# La cella centrale (8544ca03fffffff) cade nel Great Smoky Mountains NP.
CELLE_P3 = ["8544ca03fffffff", "8544ca07fffffff", "8544ca0bfffffff", "8544ca0ffffffff",
            "8544ca13fffffff", "8544ca17fffffff", "8544ca1bfffffff"]

# documenti che entrano sempre nel campione, per collezione (oltre a quelli a caso o collegati)
SEMPRE = {"pixel": {"cella_h3": {"$in": CELLE_P3}}}

# collezione figlia: (campo che punta al genitore, collezione genitore)
COLLEGAMENTI = {
    "osservazioni": ("pixel", "pixel"),
    "misure_annuali": ("stazione_id", "stazioni"),
}


def a_caso(collezione, n, escludi=()):
    """n documenti a caso, senza quelli con _id in `escludi`."""
    pipeline = []
    if escludi:
        pipeline.append({"$match": {"_id": {"$nin": list(escludi)}}})
    pipeline.append({"$sample": {"size": n}})
    return list(collezione.aggregate(pipeline, allowDiskUse=True))


def estrai(db, n=N):
    """Restituisce {collezione: documenti} con i collegamenti figlio -> genitore rispettati."""
    # solo collezioni vere: niente viste (create a mano per prova) e niente system.*
    nomi = sorted(i["name"] for i in db.list_collections()
                  if i.get("type", "collection") == "collection" and not i["name"].startswith("system."))
    campioni = {}

    for figlio, (campo, genitore) in COLLEGAMENTI.items():
        if figlio not in nomi or genitore not in nomi:
            continue
        documenti = a_caso(db[figlio], n)
        campioni[figlio] = documenti
        richiesti = {d[campo] for d in documenti if d.get(campo) is not None}
        genitori = list(db[genitore].find({"_id": {"$in": list(richiesti)}}))
        if genitore in SEMPRE:
            presenti = [g["_id"] for g in genitori]
            genitori += list(db[genitore].find({"$and": [SEMPRE[genitore], {"_id": {"$nin": presenti}}]}))
        mancano = n - len(genitori)
        if mancano > 0:
            genitori += a_caso(db[genitore], mancano, escludi=[g["_id"] for g in genitori])
        campioni[genitore] = genitori

    for nome in nomi:
        if nome not in campioni:
            campioni[nome] = a_caso(db[nome], n)
    return campioni


# opzioni di un indice che si ricreano nel campione (le altre, come la versione, le sceglie MongoDB)
OPZIONI_INDICE = ("unique", "sparse", "partialFilterExpression", "expireAfterSeconds", "collation")


def leggi_indici(db, nomi):
    """{collezione: [{key, name, options}]}: gli indici del database, tranne _id."""
    risultato = {}
    for nome in nomi:
        lista = []
        for ix in db[nome].list_indexes():
            if ix["name"] == "_id_":
                continue
            lista.append({
                "key": [[campo, verso] for campo, verso in ix["key"].items()],  # l'ordine dei campi conta
                "name": ix["name"],
                "options": {o: ix[o] for o in OPZIONI_INDICE if o in ix},
            })
        if lista:
            risultato[nome] = lista
    return risultato


def main():
    db = MongoClient(MONGO_URI)[MONGO_DB]
    campioni = estrai(db)
    for nome, documenti in sorted(campioni.items()):
        (CARTELLA / f"{nome}.json").write_text(
            json_util.dumps(documenti, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{nome}: {len(documenti)} documenti")

    indici = leggi_indici(db, sorted(campioni))
    (CARTELLA / "indici.json").write_text(
        json_util.dumps(indici, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"indici.json: {sum(len(v) for v in indici.values())} indici in {len(indici)} collezioni")

    # verifica: i pixel delle celle di P3 sono nel campione
    pixel = json_util.loads((CARTELLA / "pixel.json").read_text(encoding="utf-8"))
    nelle_celle = sum(1 for d in pixel if d.get("cella_h3") in CELLE_P3)
    print(f"pixel nelle {len(CELLE_P3)} celle di P3: {nelle_celle} (su {len(pixel)})")

    # verifica dei collegamenti nel campione appena scritto
    for figlio, (campo, genitore) in COLLEGAMENTI.items():
        ids = {d["_id"] for d in json_util.loads((CARTELLA / f"{genitore}.json").read_text(encoding="utf-8"))}
        figli = json_util.loads((CARTELLA / f"{figlio}.json").read_text(encoding="utf-8"))
        collegati = sum(1 for d in figli if d.get(campo) in ids)
        print(f"collegamenti {figlio}.{campo} -> {genitore}: {collegati} su {len(figli)}")


if __name__ == "__main__":
    main()