#!/usr/bin/env python3
"""
Verifica del rapporto tra i pixel Black Marble (~500 m, script 20-22) e le celle H3 di risoluzione 5
(~250 km², su cui sono agganciate le stazioni dell'acqua). Solo lettura: non modifica nessun file.

Risponde a quattro domande:
  1. quanti pixel sono stati misurati, e in quante celle H3 cadono;
  2. che frazione di ogni cella H3 coprono i pixel misurati (copertura reale);
  3. quante celle H3 con stazioni dell'acqua hanno anche pixel misurati;
  4. per quanti anni e con quale esito e' stata misurata la luce.

Uso:  python scripts/verifica_celle.py
      python scripts/verifica_celle.py --luce output/luce_celle.csv     (se i CSV sono altrove)
Dipendenze: pip install duckdb pandas h3
"""
import argparse
import math
from pathlib import Path

import duckdb
import h3
import pandas as pd

RIS_H3 = 5
LATO_PIXEL_GRADI = 1 / 240            # 15 secondi d'arco
KM_PER_GRADO = 111.32


def area_pixel_km2(lat):
    """Area di un pixel Black Marble alla latitudine data (si restringe verso i poli)."""
    return (LATO_PIXEL_GRADI * KM_PER_GRADO) ** 2 * math.cos(math.radians(lat))


def num(x):
    return f"{x:,.0f}".replace(",", ".") if abs(x) >= 100 else f"{x:.3g}".replace(".", ",")


def descrivi(serie, nome, unita=""):
    q = serie.quantile([0.5, 0.9, 0.99])
    print(f"  {nome}: minimo {num(serie.min())}{unita}, mediana {num(q[0.5])}{unita}, "
          f"90% {num(q[0.9])}{unita}, 99% {num(q[0.99])}{unita}, massimo {num(serie.max())}{unita}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--luce", default="processed/luce_celle.csv")
    p.add_argument("--stazioni", nargs="+",
                   default=["processed/waterbase/stazioni.parquet", "processed/wqp/stazioni.parquet"])
    a = p.parse_args()
    con = duckdb.connect()

    # --- 1. pixel misurati e celle H3 --------------------------------------------------------
    luce = con.execute(f"SELECT * FROM read_csv('{Path(a.luce).as_posix()}', header=true)").df()
    pixel = luce.drop_duplicates("cella_id")[["cella_id", "lat_centro", "lon_centro"]].copy()
    pixel["h3"] = [h3.latlng_to_cell(la, lo, RIS_H3) for la, lo in zip(pixel.lat_centro, pixel.lon_centro)]
    print("\n1. PIXEL MISURATI E CELLE H3")
    print(f"  pixel distinti: {len(pixel):,}")
    print(f"  celle H3 (risoluzione {RIS_H3}) che li contengono: {pixel.h3.nunique():,}")

    # --- 2. copertura reale delle celle H3 ---------------------------------------------------
    per_cella = pixel.groupby("h3").agg(pixel_misurati=("cella_id", "size"), lat=("lat_centro", "mean"))
    per_cella["area_cella_km2"] = [h3.cell_area(c, unit="km^2") for c in per_cella.index]
    per_cella["pixel_totali"] = per_cella.area_cella_km2 / per_cella.lat.map(area_pixel_km2)
    per_cella["copertura_pct"] = 100 * per_cella.pixel_misurati / per_cella.pixel_totali
    print("\n2. QUANTO DI OGNI CELLA H3 E' MISURATO")
    descrivi(per_cella.pixel_totali.round(), "pixel totali per cella")
    descrivi(per_cella.pixel_misurati, "pixel misurati per cella")
    descrivi(per_cella.copertura_pct, "copertura della cella", "%")
    for soglia in (1, 5, 10):
        n = int((per_cella.copertura_pct >= soglia).sum())
        print(f"  celle coperte almeno al {soglia}%: {n:,} su {len(per_cella):,} ({100 * n / len(per_cella):.1f}%)")

    # --- 3. sovrapposizione con le stazioni dell'acqua ---------------------------------------
    print("\n3. CELLE H3 CON STAZIONI DELL'ACQUA")
    file_st = [f for f in a.stazioni if Path(f).exists()]
    if not file_st:
        print("  (file delle stazioni non trovati: salto questo controllo)")
    else:
        st = pd.concat([con.execute(f"SELECT lat, lon FROM read_parquet('{Path(f).as_posix()}') "
                                    "WHERE lat IS NOT NULL AND lon IS NOT NULL").df() for f in file_st])
        st = st[st.lat.between(-90, 90) & st.lon.between(-180, 180)]
        celle_st = {h3.latlng_to_cell(la, lo, RIS_H3) for la, lo in zip(st.lat, st.lon)}
        celle_px = set(per_cella.index)
        entrambe = celle_st & celle_px
        print(f"  stazioni con coordinate: {len(st):,} in {len(celle_st):,} celle H3")
        print(f"  celle con stazioni E pixel misurati: {len(entrambe):,}")
        print(f"  celle con stazioni ma SENZA pixel misurati (nessun dato di luce): {len(celle_st - celle_px):,}")
        print(f"  celle con pixel misurati ma senza stazioni: {len(celle_px - celle_st):,}")

    # --- 4. anni ed esiti della luce ---------------------------------------------------------
    print("\n4. MISURE DI LUCE")
    if "anno" in luce.columns:
        anni = luce.groupby("cella_id")["anno"].nunique()
        print(f"  anni misurati per pixel: " + ", ".join(f"{k} anni: {v:,} pixel"
                                                       for k, v in anni.value_counts().sort_index().items()))
        print(f"  anni presenti: {int(luce.anno.min())}-{int(luce.anno.max())}")
    for c in ("luce_stato", "luce_qualita"):
        if c in luce.columns:
            print(f"  {c}: " + ", ".join(f"{k}: {v:,}" for k, v in luce[c].value_counts(dropna=False).items()))


if __name__ == "__main__":
    main()