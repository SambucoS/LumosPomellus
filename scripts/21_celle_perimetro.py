#!/usr/bin/env python3
"""
Prepara la lista delle celle del perimetro di lavoro (di default: USA ed Europa)
per scripts/22_copertura_suolo.py.

Una cella entra nella lista se contiene almeno un'osservazione "buona":
  - nel perimetro (paese USA, oppure continente EUROPE secondo GBIF);
  - con coordinate valide (coord_stato = ok);
  - senza gli errori di posizione piu' gravi segnalati da GBIF
    (COUNTRY_COORDINATE_MISMATCH, COORDINATE_INVALID, COORDINATE_OUT_OF_RANGE).

Uso:
  python scripts/21_celle_perimetro.py
  python scripts/21_celle_perimetro.py --paesi US --continenti EUROPE --output processed/celle_usa_europa.csv
"""
import argparse

import pandas as pd

PROBLEMI_GRAVI = ["COUNTRY_COORDINATE_MISMATCH", "COORDINATE_INVALID", "COORDINATE_OUT_OF_RANGE"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--osservazioni", default="processed/osservazioni.csv")
    p.add_argument("--celle", default="processed/luce_celle.csv", help="serve solo per lat_centro e lon_centro")
    p.add_argument("--paesi", nargs="+", default=["US"], help="codici paese ISO da includere (default US)")
    p.add_argument("--continenti", nargs="+", default=["EUROPE"], help="continenti GBIF da includere (default EUROPE)")
    p.add_argument("--tieni-problemi", action="store_true", help="non scarta le osservazioni con errori gravi di posizione")
    p.add_argument("--output", default="processed/celle_usa_europa.csv")
    a = p.parse_args()

    o = pd.read_csv(a.osservazioni, dtype=str, low_memory=False,
                    usecols=["cella_id", "countryCode", "continent", "coord_stato", "issue"])
    print(f"{len(o)} osservazioni lette")
    o = o[o["cella_id"].notna() & (o["coord_stato"] == "ok")]
    zona = pd.Series("fuori", index=o.index)
    zona[o["continent"].isin(a.continenti)] = "Europa" if a.continenti == ["EUROPE"] else "continenti"
    zona[o["countryCode"].isin(a.paesi)] = "USA" if a.paesi == ["US"] else "paesi"
    o = o.assign(zona=zona)
    o = o[o["zona"] != "fuori"]
    if not a.tieni_problemi:
        gravi = o["issue"].fillna("").apply(lambda s: any(x in s for x in PROBLEMI_GRAVI))
        print(f"Scartate {int(gravi.sum())} osservazioni con errori gravi di posizione")
        o = o[~gravi]
    print("Osservazioni nel perimetro:", o["zona"].value_counts().to_dict())

    cella_zona = o.groupby("cella_id")["zona"].agg(lambda s: s.mode().iloc[0])
    coord = (pd.read_csv(a.celle, usecols=["cella_id", "lat_centro", "lon_centro"])
             .drop_duplicates("cella_id"))
    out = coord[coord["cella_id"].isin(cella_zona.index)].copy()
    out["zona"] = out["cella_id"].map(cella_zona)
    out.to_csv(a.output, index=False)
    print(f"Scritto {a.output}: {len(out)} celle", out["zona"].value_counts().to_dict())
    print("Ora: python scripts/22_copertura_suolo.py --celle", a.output, "--solo-controllo")


if __name__ == "__main__":
    main()