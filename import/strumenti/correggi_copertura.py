#!/usr/bin/env python3
"""
Corregge processed/copertura_suolo.csv prodotto dalla prima versione di scripts/22_copertura_suolo.py, SENZA riscaricare niente.

Il problema: i gruppi comuni avevano lo stesso nome di alcune classi (urbano, acqua, zone_umide). In particolare
`pct_zone_umide` conteneva zone umide + mangrovie, e le mangrovie erano contate due volte nella somma delle classi
(fino a 199,8 nelle celle quasi tutte di mangrovie, per esempio in Florida).

Cosa fa:
  - salva una copia del file originale (copertura_suolo.vecchio.csv);
  - crea le colonne g_* per i 7 gruppi (g_bosco, g_prati_arbusti, g_agricolo, g_urbano, g_suolo_nudo_neve, g_acqua, g_zone_umide);
  - rende pct_zone_umide la sola classe 90 (= vecchio valore meno le mangrovie);
  - toglie i vecchi nomi di gruppo (pct_bosco, pct_prati_arbusti, pct_agricolo, pct_suolo_nudo_neve);
  - controlla che la somma delle 11 classi faccia 100.

Uso:  python scripts/strumenti/correggi_copertura.py [--file processed/copertura_suolo.csv]
"""
import argparse
import shutil
from pathlib import Path

import pandas as pd

CLASSI = ["alberi", "arbusti", "prati", "coltivi", "urbano", "suolo_nudo", "neve_ghiaccio", "acqua",
          "zone_umide", "mangrovie", "muschi_licheni"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file", default="processed/copertura_suolo.csv")
    a = p.parse_args()
    f = Path(a.file)
    d = pd.read_csv(f)
    if "g_bosco" in d.columns:
        print("Il file ha gia' le colonne g_*: niente da correggere.")
        return
    ok = d["stato"] == "ok"
    cl = [f"pct_{c}" for c in CLASSI]
    prima = d.loc[ok, cl].sum(axis=1)
    print(f"Somma delle 11 classi PRIMA: min {prima.min():.1f}, max {prima.max():.1f}; "
          f"celle con somma > 100,5: {int((prima > 100.5).sum())}")
    shutil.copy(f, f.with_name(f.stem + ".vecchio.csv"))

    d["g_bosco"] = d["pct_bosco"]
    d["g_prati_arbusti"] = d["pct_prati_arbusti"]
    d["g_agricolo"] = d["pct_agricolo"]
    d["g_urbano"] = d["pct_urbano"]
    d["g_suolo_nudo_neve"] = d["pct_suolo_nudo_neve"]
    d["g_acqua"] = d["pct_acqua"]
    d["g_zone_umide"] = d["pct_zone_umide"]                    # zone umide + mangrovie
    d["pct_zone_umide"] = (d["pct_zone_umide"] - d["pct_mangrovie"]).clip(lower=0).round(2)   # solo classe 90
    d = d.drop(columns=["pct_bosco", "pct_prati_arbusti", "pct_agricolo", "pct_suolo_nudo_neve"])

    dopo = d.loc[ok, cl].sum(axis=1)
    print(f"Somma delle 11 classi DOPO:  min {dopo.min():.1f}, max {dopo.max():.1f}")
    gr = [c for c in d.columns if c.startswith("g_")]
    print(f"Somma dei 7 gruppi:          min {d.loc[ok, gr].sum(axis=1).min():.1f}, max {d.loc[ok, gr].sum(axis=1).max():.1f}")
    print("Celle con mangrovie > 0:", int((d["pct_mangrovie"] > 0).sum()))
    d.to_csv(f, index=False)
    print(f"Scritto {f} (copia originale in {f.with_name(f.stem + '.vecchio.csv')})")


if __name__ == "__main__":
    main()