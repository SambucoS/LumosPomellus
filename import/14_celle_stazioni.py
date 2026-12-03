#!/usr/bin/env python3
"""
Celle H3 (risoluzione 5) di ogni stazione dell'acqua, con un peso: estensione della decisione D11.

  - stazione con coordinate: una cella sola, quella che contiene il punto, peso 1, origine "posizione";
  - stazione senza coordinate (quasi tutte riservate): le celle attraversate dal suo corpo idrico, con un peso
    proporzionale a quanto corpo idrico sta in ciascuna cella, origine "corpo_idrico":
      * fiumi (linee): punti ogni --passo metri lungo il tratto; peso = quota di punti in ogni cella;
      * laghi, falde, acque di transizione (aree): peso = quota della superficie in ogni cella;
      * corpi idrici dati come un punto solo (alcuni del ciclo WFD2010): una cella, peso 1;
    i corpi idrici che coprono piu' di --max-celle celle (predefinito 49, circa la superficie di un esagono di
    risoluzione 3: stessa logica di D15) non si usano (una misura "spalmata" su un'area troppo
    grande non dice niente delle singole celle): la stazione resta senza celle, con il motivo nel report;
  - i pesi di ogni stazione sommano a 1; le celle con meno dello 0,1% del corpo idrico (schegge di bordo) si
    scartano e i pesi si ridistribuiscono sulle altre, cosi' nessun peso vale zero dopo l'arrotondamento. Le coordinate nascoste NON vengono ricostruite: si usa solo il livello di
    dettaglio che la fonte pubblica (il corpo idrico).

Fonti:
  - collezione `stazioni` in MongoDB (script 31): _id, posizione, corpo_idrico.codice;
  - confini dei corpi idrici (licenza CC BY 4.0): EEA, "WISE WFD Reference Spatial Datasets reported under Water Framework Directive"
    (PUBLIC VERSION 1.9, settembre 2025, geopackage in EPSG:4326), cicli 2016 e 2022. Si scaricano con --scarica
    dall'archivio pubblico dell'EEA (condivisione WebDAV del datastore SDI) in raw/corpi_idrici/, con documentazione
    (README e rapporto tecnico). Si possono usare piu' file: per ogni codice vale il primo in cui compare.

Scrive:
  processed/acque/celle_stazioni.parquet   una riga per stazione e cella: stazione_id, h3, peso, origine
  processed/acque/report_celle_stazioni.json / .md
  raw/corpi_idrici/manifest_corpi_idrici.csv   file usati: nome, dimensione, sha256, data (requisito 15)
Con --aggiorna-mongo scrive nei documenti di `stazioni` il campo `celle` ([{h3, peso, origine}]), solo per le stazioni
usabili per cella, e sempre il campo `celle_esito` (posizione, corpo_idrico, troppo_esteso, non_trovato,
senza_corpo_idrico): le stazioni escluse dall'analisi per cella restano nel database per i confronti per continente
e categoria d'acqua (D11), con il motivo dell'esclusione;
con --anche-misure lo copia anche nei documenti di `misure_annuali` (extended reference, per evitare il $lookup).

Uso:
  python scripts/14_celle_stazioni.py --scarica 2016          # 3,6 GB (ciclo 2022: 3,8 GB); riprende se interrotto
  python scripts/14_celle_stazioni.py --elenca-strati         # strati e colonne riconosciuti nei geopackage
  python scripts/14_celle_stazioni.py                         # calcolo, senza toccare MongoDB
  python scripts/14_celle_stazioni.py --aggiorna-mongo --anche-misure
Senza --gpkg si usano tutti i .gpkg di raw/corpi_idrici/, in ordine di nome (prima il 2016, poi il 2022).
Dipendenze: pip install geopandas pyogrio h3 pymongo
"""
import argparse
import csv
import hashlib
import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import warnings

import geopandas as gpd
import shapely
import h3
import pandas as pd
import pyogrio
from shapely.geometry import Polygon

from comune import ROOT

# i geopackage EEA hanno geometrie 3D con misura (M), che pyogrio converte in 3D semplice: l'avviso non serve
warnings.filterwarnings("ignore", message="Measured \\(M\\) geometry types are not supported")

URI = "mongodb://localhost:27017"
DATABASE = "lucciole"
RIS_H3 = 5
CRS_METRICO = "EPSG:3035"            # proiezione europea a superficie equivalente (metri)
OUT = ROOT / "processed" / "acque"
RAW = ROOT / "raw" / "corpi_idrici"
# archivio pubblico EEA (datastore SDI, condivisione pubblica WebDAV); versione 1.9 di settembre 2025
WEBDAV = "https://sdi.eea.europa.eu/datashare/public.php/webdav/"
TOKEN_PUBBLICO = "sptXqwkQr5g7Bp5"
TENTATIVI = 20                               # riprese automatiche di un download interrotto          # token della condivisione pubblica "datastore/public" dell'EEA
CICLI = {"2016": "eea_v_4326_250_k_wise-wfd2016_p_2016-2025_v01_r09",
         "2022": "eea_v_4326_250_k_wise-wfd2022_p_2019-2025_v01_r09"}
# colonne con il codice del corpo idrico nei geopackage WISE (il nome cambia tra strati e cicli)
COLONNE_CODICE = ["euSurfaceWaterBodyCode", "euGroundWaterBodyCode", "euWaterBodyCode", "thematicIdIdentifier"]


def norm(codice):
    return str(codice).strip().upper() if codice is not None and str(codice).strip() else None


def sha256(f):
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        for blocco in iter(lambda: fh.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def registra_manifest(f, url):
    """Una riga per file scaricato: fonte, file, URL, dimensione, sha256, data (requisito 15)."""
    m = RAW / "manifest_corpi_idrici.csv"
    m.parent.mkdir(parents=True, exist_ok=True)
    nuovo = not m.exists()
    with open(m, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if nuovo:
            w.writerow(["fonte", "file", "url", "dimensione_byte", "sha256", "data_download_utc"])
        w.writerow(["EEA WISE WFD Reference Spatial Datasets, PUBLIC VERSION 1.9 (Sep. 2025)", Path(f).name, url,
                    Path(f).stat().st_size, sha256(f), datetime.now(timezone.utc).isoformat(timespec="seconds")])


def elenca_cartella(cartella):
    """[(url, dimensione)] dei file di una cartella della condivisione pubblica EEA (PROPFIND WebDAV)."""
    import xml.etree.ElementTree as ET
    import requests
    r = requests.request("PROPFIND", WEBDAV + cartella + "/", auth=(TOKEN_PUBBLICO, ""),
                         headers={"Depth": "1"}, timeout=120)
    r.raise_for_status()
    ns = {"d": "DAV:"}
    file = []
    for risposta in ET.fromstring(r.content).findall("d:response", ns):
        href = risposta.findtext("d:href", namespaces=ns)
        lunghezza = risposta.findtext(".//d:getcontentlength", namespaces=ns)
        if href and lunghezza and not href.endswith("/"):
            file.append(("https://sdi.eea.europa.eu" + href, int(lunghezza)))
    return file


def scarica(ciclo):
    """Scarica il geopackage e la documentazione di un ciclo; riprende un download interrotto."""
    import requests
    from urllib.parse import unquote
    RAW.mkdir(parents=True, exist_ok=True)
    for url, dimensione in elenca_cartella(CICLI[ciclo]):
        nome = unquote(url.rsplit("/", 1)[1]).replace(" ", "")
        if nome.endswith(".gpkg"):
            nome = f"wise_wfd{ciclo}_v1.9.gpkg"                  # nome pulito; l'originale resta nel manifest
        elif not nome.lower().endswith((".pdf", ".md")):
            continue                                              # metadati xml e csv non servono
        dest = RAW / nome
        if dest.exists() and dest.stat().st_size == dimensione:
            print(f"  gia' scaricato: {nome}")
            continue
        parziale = dest.with_suffix(dest.suffix + ".part")
        for tentativo in range(1, TENTATIVI + 1):        # connessioni lunghe: se cade, riprende da dove era
            inizio = parziale.stat().st_size if parziale.exists() else 0
            if inizio >= dimensione:
                break
            print(f"  {nome} ({dimensione / 1e9:.2f} GB)" + (f", ripresa da {inizio / 1e9:.2f} GB" if inizio else "")
                  + (f", tentativo {tentativo}" if tentativo > 1 else ""))
            try:
                with requests.get(url, auth=(TOKEN_PUBBLICO, ""), stream=True, timeout=300,
                                  headers={"Range": f"bytes={inizio}-"} if inizio else {}) as r:
                    r.raise_for_status()
                    if inizio and r.status_code != 206:      # il server ignora la ripresa: si ricomincia
                        inizio = 0
                    with open(parziale, "ab" if inizio else "wb") as fh:
                        for blocco in r.iter_content(1 << 22):
                            fh.write(blocco)
            except (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError,
                    requests.exceptions.Timeout) as e:
                print(f"    connessione interrotta ({type(e).__name__}): riprovo tra 15 secondi")
                time.sleep(15)
        if not parziale.exists() or parziale.stat().st_size != dimensione:
            raise SystemExit(f"Download incompleto di {nome}: rilanciare lo stesso comando per riprendere")
        parziale.rename(dest)
        registra_manifest(dest, url)


def strati_utili(gpkg):
    """Gli strati del geopackage che hanno una colonna di codice del corpo idrico e una geometria non puntuale
    (gli strati delle stazioni di monitoraggio si saltano)."""
    utili = []
    for nome, tipo in pyogrio.list_layers(gpkg):
        if "waterbody" not in nome.lower():             # distretti e sottobacini hanno la stessa colonna di codice
            continue
        info = pyogrio.read_info(gpkg, layer=nome)
        colonne = list(info["fields"])
        col = next((c for c in COLONNE_CODICE if c in colonne), None)
        if col and tipo and "Point" not in str(tipo):
            utili.append((nome, col, str(tipo)))
        elif col and tipo and "Point" in str(tipo) and "monitoring" not in nome.lower() and "site" not in nome.lower():
            utili.append((nome, col, str(tipo)))          # corpi idrici dati come punto (WFD2010)
    return utili


def leggi_corpi(files, codici):
    """{codice: geometria in EPSG:3035} per i codici richiesti; per ogni codice vale il primo file e strato."""
    trovati = {}
    for f in files:
        for strato, col, _ in strati_utili(f):
            g = gpd.read_file(f, layer=strato, columns=[col], engine="pyogrio")
            g["codice"] = g[col].map(norm)
            g = g[g.codice.isin(codici - set(trovati)) & g.geometry.notna()]
            if g.empty:
                continue
            g["geometry"] = shapely.force_2d(g.geometry.values)   # tolgono quota e misura: servono solo x e y
            g["geometry"] = g.geometry.make_valid()          # il rapporto EEA segnala auto-intersezioni nei poligoni
            g = g.to_crs(CRS_METRICO).dissolve(by="codice")          # piu' pezzi dello stesso corpo: uno solo
            for codice, geom in g.geometry.items():
                trovati.setdefault(codice, geom)
            print(f"  {Path(f).name} / {strato}: {len(g):,} corpi idrici trovati")
    return trovati


def cella_di(x, y, verso_gradi):
    lon, lat = verso_gradi.transform(x, y)
    return h3.latlng_to_cell(lat, lon, RIS_H3)


def celle_linea(geom, passo, verso_gradi):
    conta = Counter()
    parti = getattr(geom, "geoms", [geom])
    for parte in parti:
        n = max(int(parte.length // passo), 1)
        for i in range(n + 1):
            p = parte.interpolate(i * parte.length / n)
            conta[cella_di(p.x, p.y, verso_gradi)] += 1
    return conta


def poligono_cella(c, verso_metri):
    anello = [verso_metri.transform(lon, lat) for lat, lon in h3.cell_to_boundary(c)]
    return Polygon(anello)


def celle_area(geom, verso_gradi, verso_metri, max_candidate):
    """Superficie del corpo idrico in ogni cella: candidate = celle dei vertici, del centro e i loro vicini."""
    candidate = set()
    rp = geom.representative_point()
    candidate.add(cella_di(rp.x, rp.y, verso_gradi))
    for parte in getattr(geom, "geoms", [geom]):
        for x, y in list(parte.exterior.coords)[::max(1, len(parte.exterior.coords) // 400)]:
            candidate.add(cella_di(x, y, verso_gradi))
    # riempie l'interno: dai vicini delle candidate si aggiungono quelle che toccano il poligono, fino a stabilita'
    da_vedere, aree = set(candidate), {}
    while da_vedere:
        c = da_vedere.pop()
        if c in aree:
            continue
        area = poligono_cella(c, verso_metri).intersection(geom).area
        aree[c] = area
        if area > 0:
            da_vedere |= set(h3.grid_disk(c, 1)) - set(aree)
        if sum(1 for a in aree.values() if a > 0) > max_candidate:
            return None                                       # troppo esteso: si interrompe subito
    return Counter({c: a for c, a in aree.items() if a > 0})


PESO_MINIMO = 0.001        # celle con meno dello 0,1% del corpo idrico: schegge di bordo, si scartano


def pesi(conta):
    """Quota del corpo idrico in ogni cella. Le celle sotto PESO_MINIMO si scartano e i pesi si ridistribuiscono:
    sommano sempre a 1 e nessuno vale zero dopo l'arrotondamento (la validazione di `stazioni` lo richiede)."""
    tot = sum(conta.values())
    if tot <= 0:
        return {}
    quote = {c: v / tot for c, v in conta.items()}
    tenute = {c: q for c, q in quote.items() if q >= PESO_MINIMO} or {max(quote, key=quote.get): 1.0}
    somma = sum(tenute.values())
    return {c: q / somma for c, q in tenute.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scarica", nargs="+", choices=sorted(CICLI), help="scarica i geopackage di questi cicli ed esce")
    p.add_argument("--gpkg", nargs="+", help="geopackage WISE (predefinito: tutti i .gpkg di raw/corpi_idrici/)")
    p.add_argument("--elenca-strati", action="store_true", help="mostra gli strati utili dei geopackage ed esce")
    p.add_argument("--max-celle", type=int, default=49,
                   help="oltre questo numero di celle il corpo idrico non si usa (49 = circa un esagono di risoluzione 3)")
    p.add_argument("--passo", type=float, default=250, help="distanza in metri tra i punti lungo i fiumi")
    p.add_argument("--aggiorna-mongo", action="store_true", help="scrive il campo `celle` nella collezione stazioni")
    p.add_argument("--anche-misure", action="store_true", help="copia `celle` anche in misure_annuali")
    a = p.parse_args()

    if a.scarica:
        for ciclo in a.scarica:
            print(f"Ciclo {ciclo}: {CICLI[ciclo]}")
            scarica(ciclo)
        return
    a.gpkg = a.gpkg or sorted(str(f) for f in RAW.glob("*.gpkg"))
    if not a.gpkg:
        raise SystemExit("Nessun geopackage in raw/corpi_idrici/: lanciare prima con --scarica 2016")

    if a.elenca_strati:
        for f in a.gpkg:
            print(f)
            for nome, col, tipo in strati_utili(f):
                print(f"  {nome}: codice in '{col}', geometria {tipo}")
        return

    from pymongo import MongoClient, UpdateOne, UpdateMany
    from pyproj import Transformer
    verso_gradi = Transformer.from_crs(CRS_METRICO, "EPSG:4326", always_xy=True)
    verso_metri = Transformer.from_crs("EPSG:4326", CRS_METRICO, always_xy=True)
    db = MongoClient(URI)[DATABASE]
    stazioni = list(db.stazioni.find({}, {"posizione": 1, "corpo_idrico.codice": 1, "area": 1, "paese": 1,
                                          "categoria_acqua": 1}))
    print(f"Stazioni lette da MongoDB: {len(stazioni):,}")

    righe, motivi, esiti = [], Counter(), {}
    senza_posizione = []
    for s in stazioni:
        if "posizione" in s:
            lon, lat = s["posizione"]["coordinates"]
            righe.append((s["_id"], h3.latlng_to_cell(lat, lon, RIS_H3), 1.0, "posizione"))
            motivi["posizione"] += 1
            esiti[s["_id"]] = ("posizione", None)
        else:
            codice = norm((s.get("corpo_idrico") or {}).get("codice"))
            if codice:
                senza_posizione.append((s["_id"], codice))
            else:
                motivi["senza posizione e senza corpo idrico"] += 1
                esiti[s["_id"]] = ("senza_corpo_idrico", None)

    codici = {c for _, c in senza_posizione}
    print(f"Stazioni senza posizione con corpo idrico: {len(senza_posizione):,} ({len(codici):,} corpi idrici)")
    corpi = leggi_corpi(a.gpkg, codici)

    celle_corpo, tipo_corpo = {}, {}
    for codice, geom in corpi.items():
        if geom.geom_type in ("LineString", "MultiLineString"):
            conta, tipo = celle_linea(geom, a.passo, verso_gradi), "linea"
            if len(conta) > a.max_celle:
                conta = None
        elif geom.geom_type in ("Polygon", "MultiPolygon"):
            conta, tipo = celle_area(geom, verso_gradi, verso_metri, a.max_celle), "area"
        elif geom.geom_type in ("Point", "MultiPoint"):
            c = geom.centroid
            conta, tipo = Counter({cella_di(c.x, c.y, verso_gradi): 1}), "punto"
        else:
            conta, tipo = None, geom.geom_type
        tipo_corpo[codice] = tipo
        celle_corpo[codice] = pesi(conta) if conta else None

    for sid, codice in senza_posizione:
        if codice not in corpi:
            motivi["corpo idrico non trovato nei confini EEA"] += 1
            esiti[sid] = ("non_trovato", codice)
        elif celle_corpo[codice] is None:
            motivi[f"corpo idrico oltre {a.max_celle} celle"] += 1
            esiti[sid] = ("troppo_esteso", codice)
        else:
            for c, w in celle_corpo[codice].items():
                righe.append((sid, c, round(w, 6), "corpo_idrico"))
            motivi[f"corpo idrico ({tipo_corpo[codice]})"] += 1
            esiti[sid] = ("corpo_idrico", codice)

    # quanto pesano gli esiti in stazioni-anno (documenti di misure_annuali), per categoria d'acqua e paese
    anni = {d["_id"]: d["n"] for d in db.misure_annuali.aggregate(
        [{"$group": {"_id": "$stazione_id", "n": {"$sum": 1}}}], allowDiskUse=True)}
    es = pd.DataFrame([(s["_id"], s.get("paese"), s.get("categoria_acqua"), *esiti[s["_id"]], anni.get(s["_id"], 0))
                       for s in stazioni if s["_id"] in esiti],
                      columns=["stazione_id", "paese", "categoria_acqua", "esito", "codice", "stazioni_anno"])
    OUT.mkdir(parents=True, exist_ok=True)
    es.to_parquet(OUT / "celle_stazioni_esiti.parquet", index=False)
    per_cat = es.pivot_table(index="esito", columns="categoria_acqua", values="stazioni_anno", aggfunc="sum",
                             fill_value=0)
    per_cat["totale"] = per_cat.sum(axis=1)
    senza = es[es.esito != "posizione"]
    per_paese = senza.pivot_table(index="paese", columns="esito", values="stazioni_anno", aggfunc="sum",
                                  fill_value=0)
    per_paese = per_paese.loc[per_paese.sum(axis=1).sort_values(ascending=False).index].head(12)
    esempi = (es[es.esito == "non_trovato"].groupby("paese").codice
              .agg(lambda c: ", ".join(sorted(set(c))[:3])).to_dict())

    df = pd.DataFrame(righe, columns=["stazione_id", "h3", "peso", "origine"])
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "celle_stazioni.parquet", index=False)
    n_celle = df[df.origine == "corpo_idrico"].groupby("stazione_id").size()
    report = {
        "stazioni": len(stazioni), "esito": dict(motivi),
        "corpi_idrici_richiesti": len(codici), "corpi_idrici_trovati": len(corpi),
        "celle_per_stazione_da_corpo_idrico": {k: float(v) for k, v in n_celle.describe().items()} if len(n_celle) else {},
        "max_celle": a.max_celle, "passo_m": a.passo, "file": [Path(f).name for f in a.gpkg],
    }
    (OUT / "report_celle_stazioni.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    md = ["# Celle delle stazioni (script 14)", "", f"Stazioni: {len(stazioni):,}", ""]
    md += [f"- {k}: {v:,}" for k, v in motivi.most_common()]
    md += ["", f"Corpi idrici richiesti {len(codici):,}, trovati nei confini EEA {len(corpi):,}."]
    if len(n_celle):
        md.append(f"Celle per stazione (da corpo idrico): mediana {n_celle.median():.0f}, massimo {n_celle.max()}.")
    md += ["", "## Stazioni-anno (documenti di misure_annuali) per esito e categoria d'acqua", "",
           "```", per_cat.to_string(), "```", "",
           "## Stazioni-anno senza posizione, per paese (i 12 con piu' stazioni-anno)", "",
           "```", per_paese.to_string(), "```", "",
           "## Esempi di codici non trovati nei confini EEA, per paese", ""]
    md += [f"- {p}: {c}" for p, c in sorted(esempi.items())] or ["- nessuno"]
    (OUT / "report_celle_stazioni.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print(f"Scritto {(OUT / 'celle_stazioni.parquet').relative_to(ROOT)}: {len(df):,} righe")

    if a.aggiorna_mongo:
        per_staz = {sid: [{"h3": r.h3, "peso": float(r.peso), "origine": r.origine} for r in g.itertuples()]
                    for sid, g in df.groupby("stazione_id")}
        ops = [UpdateOne({"_id": s["_id"]},
                         {"$set": {"celle": per_staz[s["_id"]], "celle_esito": esiti[s["_id"]][0]}}
                         if s["_id"] in per_staz else
                         {"$set": {"celle_esito": esiti.get(s["_id"], ("non_valutata",))[0]}, "$unset": {"celle": ""}})
               for s in stazioni]
        for i in range(0, len(ops), 2000):
            db.stazioni.bulk_write(ops[i:i + 2000], ordered=False)
        print(f"Campo `celle` scritto in {len(per_staz):,} stazioni")
        if a.anche_misure:
            ops = [UpdateMany({"stazione_id": sid}, {"$set": {"celle": v}}) for sid, v in per_staz.items()]
            for i in range(0, len(ops), 2000):
                db.misure_annuali.bulk_write(ops[i:i + 2000], ordered=False)
            print("Campo `celle` copiato in misure_annuali")


if __name__ == "__main__":
    main()