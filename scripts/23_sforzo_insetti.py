#!/usr/bin/env python3
"""
Sforzo di osservazione: quante osservazioni di insetti ci sono in GBIF per cella H3 e anno.
Serve come denominatore delle osservazioni di lucciole (lucciole / insetti osservati).

Fonte: occurrence cube GBIF 0036968-260928105237408 (servizio SQL), gia' in raw/gbif/ (script 01).
  - una riga per quadrato MGRS da 1 km, anno e classe (solo Insecta, codice H6 del Catalogue of Life);
  - GBIF colloca ogni osservazione in un punto casuale dentro il suo cerchio di incertezza, e poi
    nel quadrato MGRS: se l'incertezza e' enorme (fino a migliaia di km) il quadrato non dice nulla.

Passi:
  1. estrae il CSV dallo ZIP in raw/gbif/estratti/ (copia identica, salta se gia' estratto);
  2. tiene gli anni richiesti (default 2012-2023, decisione D1) e scarta le righe in cui anche
     l'incertezza MINIMA supera la soglia (default 10.000 m: la stessa soglia delle lucciole nelle celle H3 di
     risoluzione 5, decisione D15; numeratore e denominatore di M2 seguono cosi' la stessa regola);
  3. calcola il centro di ogni quadrato MGRS e la cella H3 che lo contiene;
  4. somma le osservazioni per cella H3 e anno.
Il perimetro (USA 48 stati + Europa, decisioni D3-D4) NON e' applicato qui: lo si applica unendo
questa tabella con l'elenco delle celle del perimetro.

Output: processed/sforzo/sforzo_insetti_h3.parquet (h3, anno, osservazioni_insetti, quadrati_1km)
        processed/sforzo/report_sforzo.json
Uso:    python scripts/23_sforzo_insetti.py
Dipendenze: pip install duckdb pandas h3 mgrs
"""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

import duckdb
import h3
import mgrs
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT, RAW

CHIAVE = "0036968-260928105237408"
CODICE_1KM = re.compile(r"^\d{1,2}[C-X][A-HJ-NP-Z]{2}\d{4}$")     # zona, banda, quadrato da 100 km, 2+2 cifre


def estrai(zip_path, cartella):
    cartella.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        info = z.infolist()[0]
        dest = cartella / info.filename
        if dest.exists() and dest.stat().st_size == info.file_size:
            return dest
        print(f"Estraggo {info.filename} ({info.file_size / 1e9:.1f} GB)")
        tmp = dest.with_suffix(".parziale")
        with z.open(info) as src, open(tmp, "wb") as out:
            while chunk := src.read(1 << 24):
                out.write(chunk)
        tmp.replace(dest)
        return dest


def centro_mgrs(codice, conv):
    """Centro del quadrato da 1 km: si aggiunge un 5 alle cifre di est e di nord (precisione 100 m)."""
    if not CODICE_1KM.match(codice):
        return None
    testa, est, nord = codice[:-4], codice[-4:-2], codice[-2:]
    try:
        return conv.toLatLon(f"{testa}{est}5{nord}5")
    except Exception:                                        # codice formalmente valido ma inesistente
        return None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--zip", default=str(RAW / "gbif" / f"{CHIAVE}.zip"))
    p.add_argument("--anni", default="2012-2023")
    p.add_argument("--soglia-incertezza", type=float, default=10000, help="metri (default 10000, D15)")
    p.add_argument("--risoluzione", type=int, default=5)
    a = p.parse_args()
    anno0, anno1 = (int(x) for x in a.anni.split("-"))
    out = ROOT / "processed" / "sforzo"
    out.mkdir(parents=True, exist_ok=True)

    csv = estrai(Path(a.zip), RAW / "gbif" / "estratti")
    con = duckdb.connect()
    con.execute(f"SET temp_directory='{(out / '_tmp_duckdb').as_posix()}'")
    sorgente = f"read_csv('{csv.as_posix()}', delim='\\t', header=true, quote='', all_varchar=true)"
    q = lambda sql: con.execute(sql).fetchall()

    print("Lettura e filtri (un paio di minuti)")
    con.execute(f"""
        CREATE TABLE righe AS
        SELECT mgrscellcode AS mgrs, TRY_CAST("year" AS INT) AS anno, classkey,
               TRY_CAST(occurrences AS BIGINT) AS osservazioni,
               TRY_CAST(mincoordinateuncertaintyinmeters AS DOUBLE) AS incertezza_min
        FROM {sorgente}
    """)
    report = {"fonte": f"GBIF occurrence cube {CHIAVE}", "anni": [anno0, anno1],
              "soglia_incertezza_m": a.soglia_incertezza, "risoluzione_h3": a.risoluzione}
    report["righe_lette"], report["osservazioni_lette"] = q("SELECT count(*), sum(osservazioni) FROM righe")[0]
    report["esiti"] = dict(q(f"""
        SELECT CASE
                 WHEN classkey IS DISTINCT FROM 'H6'                      THEN 'classe diversa da Insecta'
                 WHEN anno IS NULL OR anno NOT BETWEEN {anno0} AND {anno1} THEN 'fuori periodo'
                 WHEN incertezza_min > {a.soglia_incertezza}               THEN 'incertezza oltre la soglia'
                 ELSE 'ok' END AS esito, sum(osservazioni)
        FROM righe GROUP BY 1 ORDER BY 2 DESC"""))
    con.execute(f"""
        CREATE TABLE ok AS
        SELECT mgrs, anno, sum(osservazioni) AS osservazioni FROM righe
        WHERE classkey = 'H6' AND anno BETWEEN {anno0} AND {anno1} AND incertezza_min <= {a.soglia_incertezza}
        GROUP BY ALL
    """)
    con.execute("DROP TABLE righe")

    print("Conversione MGRS -> H3")
    codici = [r[0] for r in q("SELECT DISTINCT mgrs FROM ok")]
    conv = mgrs.MGRS()
    righe = []
    for c in codici:
        centro = centro_mgrs(c, conv)
        if centro:
            righe.append((c, h3.latlng_to_cell(centro[0], centro[1], a.risoluzione)))
    mappa = pd.DataFrame(righe, columns=["mgrs", "h3"])
    con.register("mappa", mappa)
    report["quadrati_1km_distinti"] = len(codici)
    report["quadrati_con_codice_non_valido"] = len(codici) - len(mappa)

    con.execute(f"""
        COPY (
            SELECT m.h3, o.anno, sum(o.osservazioni)::BIGINT AS osservazioni_insetti,
                   count(DISTINCT o.mgrs)::INT AS quadrati_1km
            FROM ok o JOIN mappa m USING (mgrs)
            GROUP BY ALL ORDER BY m.h3, o.anno
        ) TO '{(out / "sforzo_insetti_h3.parquet").as_posix()}' (FORMAT PARQUET)
    """)
    f = f"read_parquet('{(out / 'sforzo_insetti_h3.parquet').as_posix()}')"
    report["finale"] = dict(zip(["righe_h3_anno", "celle_h3", "osservazioni"],
                                q(f"SELECT count(*), count(DISTINCT h3), sum(osservazioni_insetti) FROM {f}")[0]))
    report["osservazioni_con_codice_non_valido"] = report["esiti"].get("ok", 0) - report["finale"]["osservazioni"]
    report["per_anno"] = {str(k): v for k, v in q(f"SELECT anno, sum(osservazioni_insetti) FROM {f} GROUP BY 1 ORDER BY 1")}
    (out / "report_sforzo.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=int), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False, default=int))


if __name__ == "__main__":
    main()