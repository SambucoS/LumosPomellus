#!/usr/bin/env python3
"""
Pulizia dei dati sul turismo (pressione secondaria): dai file grezzi di raw/turismo/ alle tabelle di
processed/turismo/. Non modifica i file grezzi.

Fonti (scaricate o esportate il 28/10/2026, registrate in raw/turismo/manifest.json):
  - zone_lucciole_note.csv     elenco compilato a mano: zone note per le lucciole, con coordinate e fonte;
  - nps_ranking_AAAA.csv       National Park Service, "Annual Park Ranking Report for Recreation Visits"
                               (un file per anno, 2000-2025, tutti i parchi);
  - eurostat_tour_occ_nin2.csv Eurostat tour_occ_nin2: notti trascorse nelle strutture ricettive per regione NUTS 2.

Regole:
  - zone: una zona entra solo con una fonte vera (non il modello "<nome della fonte>") e con coordinate valide;
    le altre restano nel report come "da completare". Spazi attorno ai valori tolti. Ogni zona riceve la cella
    H3 di risoluzione 5 e il pixel Black Marble che contiene il punto;
  - NPS: le tre righe di intestazione del report si saltano; il numero di visite perde i separatori delle migliaia;
    l'anno viene dal titolo del report e si controlla con il nome del file. Si tengono tutti i parchi e tutti gli
    anni (il filtro 2012-2023 si fa al caricamento). Un parco che cambia nome (es. Indiana Dunes NL -> NP nel 2019)
    si collega con la tabella ALIAS_NPS;
  - Eurostat: totale dei residenti e non (c_resid = TOTAL), tutte le strutture (nace_r2 = I551-I553), numero di
    notti (unit = NR), solo regioni NUTS 2 (codici di 4 caratteri). I valori mancanti o riservati restano vuoti
    con il loro codice (OBS_FLAG), mai zero.

Output in processed/turismo/:
  zone_lucciole.parquet, nps_visite.parquet, eurostat_notti_nuts2.parquet, report_turismo.md

Uso:  python scripts/13_turismo_pulizia.py
"""
import re
import sys
from pathlib import Path

import h3
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT, pixel_blackmarble

RAW = ROOT / "raw" / "turismo"
OUT = ROOT / "processed" / "turismo"
RIS_H3 = 5
PERIODO = (2012, 2023)
SEGNAPOSTO = re.compile(r"^<.*>$")
# nome attuale nell'elenco -> nomi usati dall'NPS negli anni precedenti
ALIAS_NPS = {
    "Indiana Dunes NP": ["Indiana Dunes NL"],
}


def leggi_zone():
    z = pd.read_csv(RAW / "zone_lucciole_note.csv", dtype=str, skipinitialspace=True)
    z = z.apply(lambda c: c.str.strip())
    z["lat"] = pd.to_numeric(z["lat"], errors="coerce")
    z["lon"] = pd.to_numeric(z["lon"], errors="coerce")
    problemi = []
    for r in z.itertuples():
        p = []
        if pd.isna(r.fonte) or SEGNAPOSTO.match(r.fonte or ""):
            p.append("fonte mancante")
        if pd.isna(r.url_fonte) or SEGNAPOSTO.match(r.url_fonte or "") or not str(r.url_fonte).startswith("http"):
            p.append("link mancante")
        if pd.isna(r.lat) or pd.isna(r.lon) or not (-90 <= r.lat <= 90 and -180 <= r.lon <= 180):
            p.append("coordinate mancanti o non valide")
        problemi.append(p)
    z["problemi"] = problemi
    z["valida"] = z["problemi"].map(len) == 0
    ok = z.valida
    z.loc[ok, "cella_h3"] = [h3.latlng_to_cell(la, lo, RIS_H3) for la, lo in zip(z.lat[ok], z.lon[ok])]
    z.loc[ok, "pixel"] = [pixel_blackmarble(la, lo)[0] for la, lo in zip(z.lat[ok], z.lon[ok])]
    return z


def leggi_nps():
    righe = []
    for f in sorted(RAW.glob("nps_ranking_*.csv")):
        anno_file = int(re.search(r"(\d{4})", f.stem).group(1))
        titolo = f.read_text(encoding="utf-8-sig").splitlines()[1]
        anno_titolo = int(re.search(r"in:\s*(\d{4})", titolo).group(1))
        if anno_titolo != anno_file:
            raise SystemExit(f"{f.name}: il titolo dice {anno_titolo}, il nome del file {anno_file}")
        d = pd.read_csv(f, skiprows=3, dtype=str)
        d = d[pd.to_numeric(d["Rank"], errors="coerce").notna()]        # via righe di totale o vuote
        righe.append(pd.DataFrame({
            "parco": d["ParkName"].str.strip(),
            "anno": anno_file,
            "visite": pd.to_numeric(d["Value"].str.replace(",", "", regex=False), errors="coerce").astype("Int64"),
            "posizione_classifica": d["Rank"].astype(int),
            "quota_pct": pd.to_numeric(d["PercentOfTotal"].str.rstrip("%"), errors="coerce"),
        }))
    return pd.concat(righe, ignore_index=True)


def leggi_eurostat():
    e = pd.read_csv(RAW / "eurostat_tour_occ_nin2.csv", dtype=str,
                    usecols=["c_resid", "unit", "nace_r2", "geo", "TIME_PERIOD", "OBS_VALUE", "OBS_FLAG"])
    e = e[(e.c_resid == "TOTAL") & (e.unit == "NR") & (e.nace_r2 == "I551-I553") & (e.geo.str.len() == 4)]
    return pd.DataFrame({
        "nuts2": e.geo, "paese": e.geo.str[:2], "anno": e.TIME_PERIOD.astype(int),
        "notti": pd.to_numeric(e.OBS_VALUE, errors="coerce").astype("Int64"),
        "codice": e.OBS_FLAG.fillna("").str.strip().replace("", None),
    }).reset_index(drop=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rep = ["# Pulizia del turismo (script 13)", ""]

    # --- zone note -------------------------------------------------------------------------------------
    z = leggi_zone()
    rep += ["## Zone note per le lucciole (`zone_lucciole_note.csv`)", "",
            f"Righe: {len(z)}; valide: {int(z.valida.sum())}; da completare: {int((~z.valida).sum())}.", ""]
    for r in z[~z.valida].itertuples():
        rep.append(f"- da completare: **{r.zona}** ({', '.join(r.problemi)})")

    # --- NPS ------------------------------------------------------------------------------------------
    nps = leggi_nps()
    rep += ["", "## Visite dei parchi NPS", "",
            f"File annuali: {nps.anno.nunique()} ({nps.anno.min()}-{nps.anno.max()}); righe: {len(nps):,}; "
            f"parchi distinti: {nps.parco.nunique()}; visite mancanti: {int(nps.visite.isna().sum())}.", ""]
    nomi_per_anno = nps.groupby("anno")["parco"].apply(set)
    alias_inverso = {v: k for k, vs in ALIAS_NPS.items() for v in vs}
    nps["zona"] = nps.parco.map(lambda p: alias_inverso.get(p, p))
    rep += [f"Presenza delle zone USA nel file NPS, anni {PERIODO[0]}-{PERIODO[1]}:", ""]
    for r in z[z.paese == "USA"].itertuples():
        nomi = [r.zona] + ALIAS_NPS.get(r.zona, [])
        mancanti = [a for a in range(PERIODO[0], PERIODO[1] + 1)
                    if a in nomi_per_anno and not (set(nomi) & nomi_per_anno[a])]
        rep.append(f"- {r.zona}: " + ("tutti gli anni" if not mancanti else f"manca in {mancanti}"))

    # --- Eurostat -------------------------------------------------------------------------------------
    eu = leggi_eurostat()
    nel_periodo = eu[eu.anno.between(*PERIODO)]
    rep += ["", "## Notti nelle strutture ricettive per regione NUTS 2 (Eurostat)", "",
            f"Righe: {len(eu):,}; regioni: {eu.nuts2.nunique()}; paesi: {eu.paese.nunique()}; "
            f"anni {eu.anno.min()}-{eu.anno.max()}.",
            f"Nel periodo {PERIODO[0]}-{PERIODO[1]}: {len(nel_periodo):,} righe, "
            f"{int(nel_periodo.notti.isna().sum()):,} senza valore.", "",
            "Codici dei valori (OBS_FLAG) nel periodo: "
            + ", ".join(f"{k}: {v:,}" for k, v in nel_periodo.codice.fillna("nessuno").value_counts().items()), "",
            "Primo anno con dati, per paese (solo quelli dopo il 2012):", ""]
    primo = eu[eu.notti.notna()].groupby("paese").anno.min()
    rep += [f"- {p}: dal {a}" for p, a in primo[primo > PERIODO[0]].items()] or ["- nessuno"]

    # --- scrittura ------------------------------------------------------------------------------------
    z_out = z[z.valida].drop(columns=["problemi", "valida"])
    z_out.to_parquet(OUT / "zone_lucciole.parquet", index=False)
    nps.to_parquet(OUT / "nps_visite.parquet", index=False)
    eu.to_parquet(OUT / "eurostat_notti_nuts2.parquet", index=False)
    (OUT / "report_turismo.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))
    print(f"\nScritti in {OUT.relative_to(ROOT)}/: zone_lucciole.parquet ({len(z_out)} zone), "
          f"nps_visite.parquet ({len(nps):,} righe), eurostat_notti_nuts2.parquet ({len(eu):,} righe), "
          "report_turismo.md")


if __name__ == "__main__":
    main()