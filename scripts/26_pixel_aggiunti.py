#!/usr/bin/env python3
"""
Pixel da aggiungere alle misure di luce e suolo, senza rifare quelle gia' fatte (disallineamenti 1, 4, 5; D23).

Lo script 24 ha estratto i pixel di controllo una volta sola, con un unico generatore casuale sull'elenco ordinato
degli esagoni: rieseguirlo con un elenco anche di poco diverso cambierebbe TUTTI i pixel gia' misurati. Questo
script lascia intatto quanto gia' misurato e prepara solo le aggiunte:

  1. pixel con osservazioni (script 21: GBIF e, da D23, rilievi Firefly Watch) che non hanno ancora misure di luce
     o suolo -> processed/aggiunte/osservazioni/ (da misurare in tutti gli anni 2012-2023);
  2. esagoni H3 (risoluzione 5) che dovrebbero avere pixel di controllo e non li hanno:
       - esagoni con pixel con osservazioni (per esempio quelli dei soli rilievi Firefly Watch);
       - esagoni con stazioni dell'acqua nel perimetro, con la stessa regola della collezione `stazioni`
         (script 31: nel_perimetro e posizione nota), invece dei rettangoli dello script 24 (disallineamento 5);
     -> processed/aggiunte/controllo/ (20 pixel per esagono, misurati in 2012, 2017, 2023 come gli altri, D19).

Seme per esagono: i pixel di un esagono dipendono solo dal seme (2026) e dal codice dell'esagono, non dagli altri
esagoni. Aggiunte successive non cambiano mai quelle precedenti. Il campionamento dentro l'esagono e' lo stesso
dello script 24 (stessa funzione), e si escludono i pixel con osservazioni e i controlli gia' estratti.

Legge: processed/celle_usa_europa.csv (script 21), processed/luce_suolo/*.parquet (script 25: cosa e' gia' misurato),
       collezione `stazioni` in MongoDB (script 31; con --senza-stazioni si saltano le stazioni).
Scrive: processed/aggiunte/osservazioni/celle.csv e punti.csv
        processed/aggiunte/controllo/celle_controllo.csv e punti_controllo.csv
        processed/aggiunte/report_aggiunte.json
I file "punti" hanno le colonne lette dallo script 20; i file "celle" quelle lette dallo script 22.

Uso:
  python scripts/26_pixel_aggiunti.py
poi (chi e' responsabile di luce e suolo):
  python scripts/20_luce_blackmarble.py --input processed/aggiunte/osservazioni/punti.csv \\
         --cartella-output processed/aggiunte/osservazioni --tutti-gli-anni --anni 2012-2023 --elimina-h5
  python scripts/22_copertura_suolo.py --celle processed/aggiunte/osservazioni/celle.csv \\
         --cartella-output processed/aggiunte/osservazioni
  python scripts/20_luce_blackmarble.py --input processed/aggiunte/controllo/punti_controllo.csv \\
         --cartella-output processed/aggiunte/controllo --tutti-gli-anni --anni 2012,2017,2023 --elimina-h5
  python scripts/22_copertura_suolo.py --celle processed/aggiunte/controllo/celle_controllo.csv \\
         --cartella-output processed/aggiunte/controllo
  python scripts/25_luce_suolo_parquet.py          # unisce misure vecchie e aggiunte
"""
import argparse
import importlib
import json
import sys
from pathlib import Path

import duckdb
import h3
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT

RIS_H3 = 5
URI = "mongodb://localhost:27017"
LS = ROOT / "processed" / "luce_suolo"
OUT = ROOT / "processed" / "aggiunte"
pixel_a_caso = importlib.import_module("24_pixel_controllo").pixel_a_caso     # stesso campionamento dello script 24


def gia_misurati(con, sigla):
    """Pixel con almeno una misura (luce, perdita di alberi o uso del suolo) nei Parquet dello script 25."""
    celle = set()
    for t in ("luce", "perdita", "copertura"):
        f = LS / f"{t}_{sigla}.parquet"
        if f.exists():
            celle |= set(con.execute(f"select distinct cella_id from read_parquet('{f.as_posix()}')").df().cella_id)
    return celle


def stazioni_nel_perimetro():
    """{esagono: area} delle stazioni con posizione e nel perimetro (collezione `stazioni`, script 31)."""
    from pymongo import MongoClient
    db = MongoClient(URI, serverSelectionTimeoutMS=3000)["lucciole"]
    esagoni = {}
    for s in db.stazioni.find({"nel_perimetro": True, "posizione": {"$exists": True}}, {"posizione": 1, "area": 1}):
        lon, lat = s["posizione"]["coordinates"]
        esagoni.setdefault(h3.latlng_to_cell(lat, lon, RIS_H3), s["area"])
    return esagoni


def punti(df):
    """Le colonne lette dallo script 20 (come punti_controllo.csv dello script 24); anno di comodo."""
    return pd.DataFrame({
        "gbifID": "PIX_" + df.cella_id,
        "occurrenceStatus": "CONTROLLO",
        "continent": np.where(df.zona == "USA", "NORTH_AMERICA", "EUROPE"),
        "countryCode": np.where(df.zona == "USA", "US", ""),
        "decimalLatitude": df.lat_centro.map(lambda x: f"{x:.8f}"),
        "decimalLongitude": df.lon_centro.map(lambda x: f"{x:.8f}"),
        "year": 2020,
    })


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--celle-osservazioni", default=str(ROOT / "processed" / "celle_usa_europa.csv"))
    p.add_argument("--per-esagono", type=int, default=20)
    p.add_argument("--seme", type=int, default=2026)
    p.add_argument("--senza-stazioni", action="store_true", help="non legge MongoDB: solo gli esagoni con lucciole")
    a = p.parse_args()
    con = duckdb.connect()
    rep = {"seme": a.seme, "per_esagono": a.per_esagono}

    # --- 1. pixel con osservazioni senza misure -------------------------------------------------------------
    oss = pd.read_csv(a.celle_osservazioni)
    misurati = gia_misurati(con, "osservazioni")
    nuovi = oss[~oss.cella_id.isin(misurati)][["cella_id", "lat_centro", "lon_centro", "zona"]]
    print(f"Pixel con osservazioni: {len(oss):,}; gia' misurati {len(oss) - len(nuovi):,}; da misurare {len(nuovi):,}")
    rep["osservazioni"] = {"pixel": len(oss), "da_misurare": len(nuovi),
                           "da_misurare_per_zona": nuovi.zona.value_counts().to_dict()}

    # --- 2. esagoni senza pixel di controllo ------------------------------------------------------------------
    ctrl = con.execute(f"select * from read_parquet('{(LS / 'celle_controllo.parquet').as_posix()}')").df()
    con_controlli = set(ctrl.h3)
    oss["h3"] = [h3.latlng_to_cell(la, lo, RIS_H3) for la, lo in zip(oss.lat_centro, oss.lon_centro)]
    zona = oss.groupby("h3")["zona"].agg(lambda s: s.mode().iloc[0]).to_dict()
    motivo = {c: "lucciole" for c in zona}
    if not a.senza_stazioni:
        st = stazioni_nel_perimetro()
        for c, area in st.items():
            motivo[c] = "entrambi" if c in zona else "stazioni"
            zona.setdefault(c, area)
        print(f"Esagoni con stazioni nel perimetro: {len(st):,}")
    mancanti = sorted(c for c in motivo if c not in con_controlli)
    print(f"Esagoni che devono avere controlli: {len(motivo):,}; ne hanno gia' {len(motivo) - len(mancanti):,}; "
          f"senza: {len(mancanti):,} {pd.Series([motivo[c] for c in mancanti]).value_counts().to_dict()}")

    escludi = set(oss.cella_id) | set(ctrl.cella_id)
    righe = []
    for c in mancanti:
        rng = np.random.default_rng([a.seme, h3.str_to_int(c)])            # seme per esagono
        for cella, (la, lo) in pixel_a_caso(c, a.per_esagono, escludi, rng).items():
            righe.append((cella, la, lo, c, motivo[c], zona[c]))
    nuovi_ctrl = pd.DataFrame(righe, columns=["cella_id", "lat_centro", "lon_centro", "h3", "motivo", "zona"])
    print(f"Nuovi pixel di controllo: {len(nuovi_ctrl):,} in {nuovi_ctrl.h3.nunique():,} esagoni")

    # controlli gia' estratti che ora sono pixel con osservazioni (lo script 34 li tiene come osservazioni)
    doppi = sorted(set(ctrl.cella_id) & set(oss.cella_id))
    print(f"Controlli gia' estratti che ora hanno osservazioni (restano solo come osservazioni): {len(doppi):,}")
    rep["controllo"] = {"esagoni_attesi": len(motivo), "esagoni_senza_controlli": len(mancanti),
                        "motivo_mancanti": pd.Series([motivo[c] for c in mancanti]).value_counts().to_dict(),
                        "nuovi_pixel": len(nuovi_ctrl), "per_zona": nuovi_ctrl.zona.value_counts().to_dict(),
                        "controlli_diventati_osservazioni": len(doppi)}

    for sotto, celle, nome_c, nome_p in (("osservazioni", nuovi, "celle.csv", "punti.csv"),
                                         ("controllo", nuovi_ctrl, "celle_controllo.csv", "punti_controllo.csv")):
        d = OUT / sotto
        d.mkdir(parents=True, exist_ok=True)
        celle.to_csv(d / nome_c, index=False)
        punti(celle).to_csv(d / nome_p, index=False)
    (OUT / "report_aggiunte.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Scritto {OUT.relative_to(ROOT)}/ (report_aggiunte.json)")


if __name__ == "__main__":
    main()
