#!/usr/bin/env python3
"""
Primo sguardo ai risultati di scripts/22_copertura_suolo.py: controlli di qualita' e prime tabelle descrittive.

Legge (nella cartella `processed`):
  osservazioni.csv, copertura_suolo.csv, perdita_alberi.csv   (luce_celle.csv e' facoltativo)

Uso:
  python scripts/analisi/analizza_copertura.py
  python scripts/analisi/analizza_copertura.py > report_copertura.txt

Attenzione: sono tutte celle in cui e' stata vista almeno una lucciola. Le tabelle dicono DOVE sono state
viste, non dove le lucciole "preferiscono" stare: per quello servirebbero anche celle senza osservazioni.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

GRUPPI = ["bosco", "prati_arbusti", "agricolo", "urbano", "zone_umide", "acqua", "suolo_nudo_neve"]


def titolo(t):
    print("\n" + t + "\n" + "-" * len(t))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cartella", default="processed")
    a = p.parse_args()
    c = Path(a.cartella)
    pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)

    o = pd.read_csv(c / "osservazioni.csv", dtype=str, low_memory=False,
                    usecols=["cella_id", "countryCode", "continent", "anno", "anno_luce", "coord_stato", "occurrenceStatus"])
    o["anno"] = pd.to_numeric(o["anno"], errors="coerce")
    o["zona"] = np.where(o["countryCode"] == "US", "USA", np.where(o["continent"] == "EUROPE", "Europa", "altro"))
    o = o[o["cella_id"].notna() & (o["coord_stato"] == "ok") & (o["zona"] != "altro")]
    suolo = pd.read_csv(c / "copertura_suolo.csv")
    alberi = pd.read_csv(c / "perdita_alberi.csv")
    if "g_bosco" not in suolo.columns:
        raise SystemExit("copertura_suolo.csv e' nel vecchio formato: esegui prima python scripts/strumenti/correggi_copertura.py")

    # ---------------------------------------------------------------- 1. controlli
    titolo("1. Controlli")
    print("Celle in copertura_suolo:", len(suolo), "| stati:", suolo["stato"].value_counts().to_dict())
    cl = [x for x in suolo.columns if x.startswith("pct_") and x[4:] in
          ["alberi", "arbusti", "prati", "coltivi", "urbano", "suolo_nudo", "neve_ghiaccio", "acqua", "zone_umide", "mangrovie", "muschi_licheni"]]
    somma = suolo.loc[suolo["stato"] == "ok", cl].sum(axis=1)
    print(f"Somma delle 11 classi: min {somma.min():.1f}, max {somma.max():.1f} (deve essere 100)")
    print("Righe Hansen:", len(alberi), "| celle:", alberi["cella_id"].nunique(), "| stati:", alberi["stato"].value_counts().to_dict())
    mancanti = set(o["cella_id"]) - set(suolo["cella_id"])
    print("Celle delle osservazioni senza riga di copertura:", len(mancanti),
          "(attese: sono le celle scartate da scripts/21_celle_perimetro.py per errori gravi di posizione; le escludo da qui in poi)")
    o = o[~o["cella_id"].isin(mancanti)]

    # ---------------------------------------------------------------- 2. dove si vedono le lucciole
    titolo("2. Com'e' fatto il posto dove sono state viste le lucciole (media sulle osservazioni, %)")
    x = o.merge(suolo[suolo["stato"] == "ok"][["cella_id"] + [f"g_{g}" for g in GRUPPI]], on="cella_id")
    print(x.groupby("zona")[[f"g_{g}" for g in GRUPPI]].mean().round(1).rename(columns=lambda s: s[2:]).to_string())
    print("\nOsservazioni per zona:", x["zona"].value_counts().to_dict())
    prev = x[[f"g_{g}" for g in GRUPPI]].idxmax(axis=1).str[2:]
    print("\nGruppo prevalente nella cella (quota delle osservazioni, %):")
    print((pd.crosstab(x["zona"], prev.rename("gruppo"), normalize="index") * 100).round(1).to_string())
    for soglia in (50, 80):
        print(f"\nOsservazioni in celle con piu' di {soglia}% di urbano:",
              (x.groupby("zona")["g_urbano"].apply(lambda s: (s > soglia).mean() * 100)).round(1).to_dict(), "%")

    # ---------------------------------------------------------------- 3. alberi persi
    titolo("3. Alberi persi (Hansen), anni " + f"{int(alberi['anno'].min())}-{int(alberi['anno'].max())}")
    ok = alberi[alberi["stato"] == "ok"]
    ultimo = ok[ok["anno"] == ok["anno"].max()].merge(o[["cella_id", "zona"]].drop_duplicates("cella_id"), on="cella_id")
    for z, g in ultimo.groupby("zona"):
        print(f"{z}: {len(g)} celle | con chioma nel 2000 (>= soglia) su almeno il 10% della cella: {(g['pct_chioma_2000'] >= 10).mean() * 100:.0f}%"
              f" | con perdita cumulata > 0: {(g['pct_persa_cumulata'] > 0).mean() * 100:.0f}%"
              f" | > 5%: {(g['pct_persa_cumulata'] > 5).mean() * 100:.0f}% | > 20%: {(g['pct_persa_cumulata'] > 20).mean() * 100:.0f}%")
    print("Nota: 'perdita > 0' conta anche una sola cella-pixel persa (circa 0,4% della cella): le soglie 5% e 20% sono piu' significative.")
    print("\nCelle con perdita nell'anno (numero), per anno:")
    print(ok[ok["pct_persa_anno"] > 0].groupby("anno").size().to_string())

    # ---------------------------------------------------------------- 4. osservazioni nel tempo, con e senza perdita
    titolo("4. Osservazioni per anno in celle con e senza perdita di alberi (descrittivo, non una prova)")
    perdita = ultimo.set_index("cella_id")["pct_persa_cumulata"].gt(0)
    y = o[o["anno"].between(2012, 2024)].copy()
    y["con_perdita"] = y["cella_id"].map(perdita)
    y = y[y["con_perdita"].notna()].assign(anno=lambda d: d["anno"].astype(int))
    t = y.groupby("anno").agg(osservazioni=("cella_id", "size"), quota_in_celle_con_perdita=("con_perdita", lambda s: round(s.astype(bool).mean() * 100, 1)))
    print(t.to_string())
    print("Se la quota in celle con perdita cala nel tempo piu' della media, puo' essere un segnale: ma serve normalizzare "
          "sullo sforzo di osservazione (tutti gli insetti nella stessa cella).")

    # ---------------------------------------------------------------- 5. luce (facoltativo)
    f_luce = c / "luce_celle.csv"
    if f_luce.exists():
        l = pd.read_csv(f_luce, usecols=["cella_id", "anno", "luce_nw_cm2_sr", "luce_stato"])
        l = l[(l["luce_stato"] == "ok")]
        if len(l):
            titolo("5. Luce notturna mediana per gruppo prevalente (anno dell'osservazione)")
            xl = x.assign(prev=prev.values).merge(l.rename(columns={"anno": "anno_luce"}).assign(anno_luce=lambda d: d["anno_luce"].astype(str)),
                                                  on=["cella_id", "anno_luce"])
            print(xl.groupby(["zona", "prev"])["luce_nw_cm2_sr"].agg(["count", "median"]).round(2).to_string())
        else:
            print("\n(luce_celle.csv non ha ancora valori: salto la sezione sulla luce)")


if __name__ == "__main__":
    main()