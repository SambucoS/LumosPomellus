#!/usr/bin/env python3
"""
Prepara la lista delle celle (pixel Black Marble, ~500 m) con osservazioni di lucciole nel perimetro di lavoro.
Serve a scripts/20_luce_blackmarble.py (luce), 22_copertura_suolo.py (suolo) e 24_pixel_controllo.py (controlli).

Fonte (04/11/2026, disallineamento 2): la tabella della pulizia unica delle lucciole,
processed/lucciole/osservazioni.parquet (scripts/11_lucciole_pulizia.py, decisioni D13-D16). Perimetro, presenze,
doppioni ed errori di posizione sono quindi gli stessi delle celle H3 e di MongoDB. Prima lo script leggeva
processed/osservazioni.csv dello script 20: gli insiemi di pixel coincidono quasi del tutto (differenze di 1-2 pixel).

Una cella entra nella lista se contiene almeno un'osservazione GBIF (decisione D18) o un rilievo Firefly Watch (D23).
Osservazioni GBIF:
  - di presenza (presente = vero);
  - nel perimetro (nel_perimetro = vero: USA 48 stati e DC, D4; Europa di D13);
  - con coordinate e con incertezza fino a 1.000 m, oppure ignota (una posizione incerta di chilometri non dice
    nulla su un pixel da 500 m; per le celle H3 vale invece la soglia di 10 km di D15);
  - senza gli errori di posizione piu' gravi segnalati da GBIF (problema errore_grave_posizione).
Rilievi Firefly Watch (D23):
  - con esito noto (presente vero o falso: anche i rilievi senza lucciole, che sono assenze vere);
  - nel perimetro, nel 2012-2023 (D1; la luce si misura in tutti gli anni del periodo);
  - con coordinate precise almeno al terzo decimale (circa 100 m) in latitudine o longitudine: le coordinate con al
    massimo due decimali (1-11 km) non dicono nulla su un pixel da 500 m (stessa logica della soglia di 1 km di D18).

Output: processed/celle_usa_europa.csv con le stesse colonne di prima (cella_id, lat_centro, lon_centro, zona) piu':
  n_osservazioni       osservazioni GBIF nella cella (righe, doppioni compresi)
  n_eventi             osservazioni GBIF senza i doppioni (rappresentanti, D14)
  n_rilievi            rilievi Firefly Watch nella cella
  n_rilievi_lucciole   ... di cui con lucciole
  primo_anno, ultimo_anno (di osservazioni e rilievi insieme)
e processed/osservazioni_pixel.csv: un'osservazione per riga (oss_id = _id della collezione `osservazioni`,
cella_id), usata dallo script 34 per collegare osservazioni e rilievi ai pixel.

Uso:
  python scripts/21_celle_perimetro.py
  python scripts/21_celle_perimetro.py --anche-incerte      # tiene anche le incertezze oltre 1000 m
  python scripts/21_celle_perimetro.py --senza-rilievi      # solo GBIF, come prima di D23
  python scripts/21_celle_perimetro.py --confronta processed/celle_usa_europa_vecchio.csv   # differenze con una lista
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT, pixel_blackmarble

INCERTEZZA_PIXEL_M = 1000
ANNI_RILIEVI = (2012, 2023)
DECIMALI_MIN = 3


def decimali(x):
    """Numero di decimali significativi di una coordinata (30.1 -> 1, -87.6234 -> 4)."""
    t = repr(float(x))
    return len(t.split(".")[1].rstrip("0")) if "." in t and "e" not in t else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--osservazioni", default=str(ROOT / "processed" / "lucciole" / "osservazioni.parquet"))
    p.add_argument("--anche-incerte", action="store_true", help="tiene anche le osservazioni con incertezza oltre 1000 m")
    p.add_argument("--tieni-problemi", action="store_true", help="non scarta gli errori gravi di posizione")
    p.add_argument("--senza-rilievi", action="store_true", help="solo osservazioni GBIF (lista di prima di D23)")
    p.add_argument("--output", default=str(ROOT / "processed" / "celle_usa_europa.csv"))
    p.add_argument("--legami", default=str(ROOT / "processed" / "osservazioni_pixel.csv"))
    p.add_argument("--confronta", help="CSV di una lista precedente (colonna cella_id): stampa le differenze")
    a = p.parse_args()

    tutte = pd.read_parquet(a.osservazioni, columns=["id", "fonte", "area", "lat", "lon", "incertezza_m", "anno",
                                                     "presente", "nel_perimetro", "rappresentante", "problemi"])
    print(f"{len(tutte):,} righe lette da {Path(a.osservazioni).name}")
    passi = {}
    o = tutte[(tutte.fonte == "GBIF") & tutte.presente.fillna(False).astype(bool)]
    passi["presenze GBIF"] = len(o)
    o = o[o.nel_perimetro & o.lat.notna() & o.lon.notna()]
    passi["nel perimetro, con coordinate"] = len(o)
    if not a.anche_incerte:
        o = o[o.incertezza_m.isna() | (o.incertezza_m <= INCERTEZZA_PIXEL_M)]
        passi[f"incertezza fino a {INCERTEZZA_PIXEL_M} m o ignota"] = len(o)
    if not a.tieni_problemi:
        o = o[~o.problemi.apply(lambda x: "errore_grave_posizione" in list(x))]
        passi["senza errori gravi di posizione"] = len(o)
    for k, v in passi.items():
        print(f"  dopo il filtro '{k}': {v:,}")
    print("Osservazioni GBIF nel perimetro:", o.area.value_counts().to_dict())
    o = o.assign(gbif=1, evento=o.rappresentante.astype(int), rilievo=0, rilievo_lucciole=0)

    if not a.senza_rilievi:
        r = tutte[(tutte.fonte == "Firefly Watch") & tutte.presente.notna()]
        passi_r = {"rilievi con esito": len(r)}
        r = r[r.nel_perimetro & r.lat.notna() & r.lon.notna() & r.anno.between(*ANNI_RILIEVI)]
        passi_r[f"nel perimetro, {ANNI_RILIEVI[0]}-{ANNI_RILIEVI[1]}"] = len(r)
        precise = [max(decimali(la), decimali(lo)) >= DECIMALI_MIN for la, lo in zip(r.lat, r.lon)]
        r = r[precise]
        passi_r[f"coordinate con almeno {DECIMALI_MIN} decimali"] = len(r)
        for k, v in passi_r.items():
            print(f"  rilievi Firefly Watch, dopo il filtro '{k}': {v:,}")
        r = r.assign(gbif=0, evento=0, rilievo=1, rilievo_lucciole=r.presente.astype(bool).astype(int))
        o = pd.concat([o, r], ignore_index=True)

    pix = [pixel_blackmarble(la, lo) for la, lo in zip(o.lat, o.lon)]
    o = o.assign(cella_id=[x[0] for x in pix], lat_centro=[x[1] for x in pix], lon_centro=[x[2] for x in pix])
    out = (o.groupby("cella_id")
            .agg(lat_centro=("lat_centro", "first"), lon_centro=("lon_centro", "first"),
                 zona=("area", lambda s: s.mode().iloc[0]), n_osservazioni=("gbif", "sum"),
                 n_eventi=("evento", "sum"), n_rilievi=("rilievo", "sum"),
                 n_rilievi_lucciole=("rilievo_lucciole", "sum"),
                 primo_anno=("anno", "min"), ultimo_anno=("anno", "max"))
            .reset_index())
    for c in ["n_osservazioni", "n_eventi", "n_rilievi", "n_rilievi_lucciole"]:
        out[c] = out[c].astype(int)
    for c in ["primo_anno", "ultimo_anno"]:                     # vuoti se nessuna data e' nota
        out[c] = out[c].astype("Int64")
    print(f"Pixel: {len(out):,}; con osservazioni GBIF {int((out.n_osservazioni > 0).sum()):,}, "
          f"con rilievi {int((out.n_rilievi > 0).sum()):,}, con entrambi "
          f"{int(((out.n_osservazioni > 0) & (out.n_rilievi > 0)).sum()):,}, "
          f"solo rilievi senza lucciole {int(((out.n_osservazioni == 0) & (out.n_rilievi_lucciole == 0)).sum()):,}")
    out.to_csv(a.output, index=False)
    print(f"Scritto {a.output}: {len(out):,} celle", out["zona"].value_counts().to_dict())
    o[["id", "cella_id"]].rename(columns={"id": "oss_id"}).to_csv(a.legami, index=False)
    print(f"Scritto {a.legami}: {len(o):,} osservazioni collegate ai pixel")

    if a.confronta:
        vecchio = set(pd.read_csv(a.confronta, usecols=["cella_id"]).cella_id)
        nuovo = set(out.cella_id)
        print(f"Confronto con {a.confronta}: {len(nuovo & vecchio):,} in comune, "
              f"{len(nuovo - vecchio):,} solo nella nuova lista (da misurare), "
              f"{len(vecchio - nuovo):,} solo nella vecchia (da non usare)")
        if nuovo - vecchio:
            out[out.cella_id.isin(nuovo - vecchio)].to_csv(Path(a.output).with_name("celle_da_misurare.csv"), index=False)
            print("  le celle da misurare sono in", Path(a.output).with_name("celle_da_misurare.csv"))


if __name__ == "__main__":
    main()
