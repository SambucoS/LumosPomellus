#!/usr/bin/env python3
"""
Prepara la lista delle celle (pixel Black Marble, ~500 m) del perimetro di lavoro: USA 48 stati ed Europa.
Serve a scripts/22_copertura_suolo.py e a scripts/24_pixel_controllo.py.

Una cella entra nella lista se contiene almeno un'osservazione "buona":
  - nel perimetro: paese US dentro i 48 stati contigui (decisione D4: Alaska e Hawaii escluse),
    oppure continente EUROPE secondo GBIF dentro il riquadro europeo (34-72 N, 25 W-45 E),
    senza Russia, Ucraina, Bielorussia e Georgia (decisione D13; il Regno Unito resta);
  - di presenza (occurrenceStatus diverso da ABSENT: un'assenza non e' un avvistamento);
  - con coordinate affidabili (coord_affidabile = True: coordinate valide e incertezza fino a 1000 m,
    calcolata dallo script 20), perche' una posizione incerta di chilometri non dice nulla su un pixel da 500 m;
  - senza gli errori di posizione piu' gravi segnalati da GBIF
    (COUNTRY_COORDINATE_MISMATCH, COORDINATE_INVALID, COORDINATE_OUT_OF_RANGE).

Modifiche del 04/11/2026: coordinate affidabili invece che solo valide, assenze escluse,
Alaska e Hawaii escluse con un riquadro sui 48 stati, riquadro anche per l'Europa (come lo script 24),
Russia, Ucraina, Bielorussia e Georgia escluse dall'Europa (D13).

Uso:
  python scripts/21_celle_perimetro.py
  python scripts/21_celle_perimetro.py --anche-incerte      # tiene le coordinate con incertezza oltre 1000 m
"""
import argparse

import pandas as pd

PROBLEMI_GRAVI = ["COUNTRY_COORDINATE_MISMATCH", "COORDINATE_INVALID", "COORDINATE_OUT_OF_RANGE"]
USA48 = (24.0, 50.0, -125.0, -66.0)            # lat_min, lat_max, lon_min, lon_max
EUROPA = (34.0, 72.0, -25.0, 45.0)
ESCLUSI_EUROPA = ["RU", "UA", "BY", "GE"]      # decisione D13


def dentro(lat, lon, r):
    return lat.between(r[0], r[1]) & lon.between(r[2], r[3])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--osservazioni", default="processed/osservazioni.csv")
    p.add_argument("--celle", default="processed/luce_celle.csv", help="serve solo per lat_centro e lon_centro")
    p.add_argument("--tieni-problemi", action="store_true", help="non scarta le osservazioni con errori gravi di posizione")
    p.add_argument("--anche-incerte", action="store_true", help="usa coord_stato = ok invece di coord_affidabile")
    p.add_argument("--output", default="processed/celle_usa_europa.csv")
    a = p.parse_args()

    o = pd.read_csv(a.osservazioni, dtype=str, low_memory=False,
                    usecols=["cella_id", "countryCode", "continent", "coord_stato", "coord_affidabile",
                             "occurrenceStatus", "issue", "decimalLatitude", "decimalLongitude"])
    print(f"{len(o):,} osservazioni lette")
    passi = {}

    o = o[o["cella_id"].notna()]
    if a.anche_incerte:
        o = o[o["coord_stato"] == "ok"]
    else:
        o = o[o["coord_affidabile"].str.lower() == "true"]
    passi["coordinate affidabili" if not a.anche_incerte else "coordinate valide"] = len(o)

    o = o[o["occurrenceStatus"].fillna("PRESENT").str.upper() != "ABSENT"]
    passi["solo presenze"] = len(o)

    lat = o["decimalLatitude"].astype(float)
    lon = o["decimalLongitude"].astype(float)
    zona = pd.Series("fuori", index=o.index)
    zona[(o["continent"] == "EUROPE") & dentro(lat, lon, EUROPA) & ~o["countryCode"].isin(ESCLUSI_EUROPA)] = "Europa"
    zona[(o["countryCode"] == "US") & dentro(lat, lon, USA48)] = "USA"
    o = o.assign(zona=zona)
    o = o[o["zona"] != "fuori"]
    passi["nel perimetro (USA 48 stati, Europa senza RU, UA, BY, GE)"] = len(o)

    if not a.tieni_problemi:
        gravi = o["issue"].fillna("").apply(lambda s: any(x in s for x in PROBLEMI_GRAVI))
        o = o[~gravi]
        passi["senza errori gravi di posizione"] = len(o)
    for k, v in passi.items():
        print(f"  dopo il filtro '{k}': {v:,}")
    print("Osservazioni nel perimetro:", o["zona"].value_counts().to_dict())

    cella_zona = o.groupby("cella_id")["zona"].agg(lambda s: s.mode().iloc[0])
    coord = (pd.read_csv(a.celle, usecols=["cella_id", "lat_centro", "lon_centro"])
             .drop_duplicates("cella_id"))
    out = coord[coord["cella_id"].isin(cella_zona.index)].copy()
    out["zona"] = out["cella_id"].map(cella_zona)
    out.to_csv(a.output, index=False)
    print(f"Scritto {a.output}: {len(out):,} celle", out["zona"].value_counts().to_dict())


if __name__ == "__main__":
    main()