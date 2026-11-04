#!/usr/bin/env python3
"""
NON RIESEGUIRE (04/11/2026): i pixel estratti sono gia' misurati e con un elenco di esagoni diverso cambierebbero
tutti. Le aggiunte (esagoni nuovi) si fanno con scripts/26_pixel_aggiunti.py, con un seme per esagono; il perimetro
delle stazioni e' quello della collezione `stazioni` (script 31), non i rettangoli qui sotto.

Pixel di controllo: pixel Black Marble scelti a caso negli stessi esagoni H3 delle osservazioni di
lucciole e delle stazioni dell'acqua, per confrontare i posti con lucciole con il territorio attorno.

Perche': gli script 20 e 22 misurano luce e suolo solo nei pixel con osservazioni. Senza un termine
di confronto non si puo' dire se le lucciole stiano in posti piu' bui o meno urbanizzati della
media della zona. I pixel di controllo sono quel termine di confronto, misurati con gli STESSI
script e quindi con le stesse colonne.

Quali esagoni (H3 risoluzione 5, come il resto del progetto):
  - quelli che contengono pixel con osservazioni nel perimetro (processed/celle_usa_europa.csv);
  - quelli che contengono stazioni dell'acqua dentro il perimetro (riquadri USA 48 stati ed Europa).
In ogni esagono si estraggono a caso N pixel (default 20), diversi dai pixel con osservazioni.
Il seme casuale e' fisso: rilanciando si ottengono gli stessi pixel (requisito 13).

Output (in processed/controllo/):
  punti_controllo.csv   input per lo script 20 (stesse colonne usate dalle osservazioni GBIF)
  celle_controllo.csv   input per lo script 22 (cella_id, lat_centro, lon_centro, h3, motivo)

Uso:
  python scripts/24_pixel_controllo.py
  python scripts/20_luce_blackmarble.py --input processed/controllo/punti_controllo.csv \\
         --cartella-output processed/controllo --tutti-gli-anni --solo-controllo
  python scripts/22_copertura_suolo.py --celle processed/controllo/celle_controllo.csv \\
         --cartella-output processed/controllo --solo-controllo
  (poi gli stessi comandi senza --solo-controllo, con --elimina-h5 / --elimina-tif)
Dipendenze: pip install duckdb pandas numpy h3
"""
import argparse
import math
from pathlib import Path

import duckdb
import h3
import numpy as np
import pandas as pd

RIS_H3 = 5
GRADI_TESSERA, PIXEL_TESSERA = 10, 2400
GP = GRADI_TESSERA / PIXEL_TESSERA            # lato del pixel in gradi (15 secondi d'arco)
# perimetro delle stazioni: riquadri semplici (le stazioni WQP sono solo USA, quelle Waterbase solo Europa)
USA48 = (24.0, 50.0, -125.0, -66.0)           # lat_min, lat_max, lon_min, lon_max
EUROPA = (34.0, 72.0, -25.0, 45.0)


def pixel_di(lat, lon):
    """Stessa griglia dello script 20: tessera hHHvVV, riga, colonna, cella_id e centro del pixel."""
    h = min(max(math.floor((lon + 180) / GRADI_TESSERA), 0), 35)
    v = min(max(math.floor((90 - lat) / GRADI_TESSERA), 0), 17)
    col = min(max(math.floor((lon - (h * GRADI_TESSERA - 180)) / GP), 0), PIXEL_TESSERA - 1)
    riga = min(max(math.floor(((90 - v * GRADI_TESSERA) - lat) / GP), 0), PIXEL_TESSERA - 1)
    cella = f"h{h:02d}v{v:02d}_{riga:04d}_{col:04d}"
    return cella, 90 - v * GRADI_TESSERA - (riga + 0.5) * GP, h * GRADI_TESSERA - 180 + (col + 0.5) * GP


def nel_riquadro(lat, lon, r):
    return r[0] <= lat <= r[1] and r[2] <= lon <= r[3]


def pixel_a_caso(cella_h3, n, escludi, rng, tentativi_max=40):
    """n pixel distinti, scelti a caso dentro l'esagono, esclusi quelli in `escludi`."""
    bordo = np.array(h3.cell_to_boundary(cella_h3))
    lat0, lat1 = bordo[:, 0].min(), bordo[:, 0].max()
    lon0, lon1 = bordo[:, 1].min(), bordo[:, 1].max()
    scelti = {}
    for _ in range(tentativi_max):
        lat = rng.uniform(lat0, lat1, n * 3)
        lon = rng.uniform(lon0, lon1, n * 3)
        for la, lo in zip(lat, lon):
            cella, lc, oc = pixel_di(la, lo)
            # conta il CENTRO del pixel: un pixel sul bordo appartiene a un solo esagono
            if h3.latlng_to_cell(lc, oc, RIS_H3) != cella_h3:
                continue
            if cella in escludi or cella in scelti:
                continue
            scelti[cella] = (lc, oc)
            if len(scelti) == n:
                return scelti
    return scelti


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--celle-osservazioni", default="processed/celle_usa_europa.csv")
    p.add_argument("--stazioni", nargs="+",
                   default=["processed/waterbase/stazioni.parquet", "processed/wqp/stazioni.parquet"])
    p.add_argument("--per-esagono", type=int, default=20, help="pixel di controllo per esagono (default 20)")
    p.add_argument("--seme", type=int, default=2026)
    p.add_argument("--output", default="processed/controllo")
    a = p.parse_args()
    rng = np.random.default_rng(a.seme)
    con = duckdb.connect()

    oss = pd.read_csv(a.celle_osservazioni, usecols=["cella_id", "lat_centro", "lon_centro", "zona"])
    oss["h3"] = [h3.latlng_to_cell(la, lo, RIS_H3) for la, lo in zip(oss.lat_centro, oss.lon_centro)]
    zona_h3 = oss.groupby("h3")["zona"].agg(lambda s: s.mode().iloc[0]).to_dict()
    motivo = {c: "lucciole" for c in zona_h3}
    print(f"Pixel con osservazioni nel perimetro: {len(oss):,} in {len(zona_h3):,} esagoni")

    n_st = 0
    for f in a.stazioni:
        if not Path(f).exists():
            print(f"  (manca {f}: lo salto)")
            continue
        st = con.execute(f"SELECT lat, lon FROM read_parquet('{Path(f).as_posix()}') "
                         "WHERE lat IS NOT NULL AND lon IS NOT NULL").df()
        for la, lo in zip(st.lat, st.lon):
            zona = "USA" if nel_riquadro(la, lo, USA48) else "Europa" if nel_riquadro(la, lo, EUROPA) else None
            if zona is None:
                continue
            n_st += 1
            c = h3.latlng_to_cell(la, lo, RIS_H3)
            motivo[c] = "entrambi" if motivo.get(c) in ("lucciole", "entrambi") else "stazioni"
            zona_h3.setdefault(c, zona)
    print(f"Stazioni nel perimetro: {n_st:,}")
    print("Esagoni:", pd.Series(motivo).value_counts().to_dict())

    escludi = set(oss.cella_id)
    righe = []
    for i, c in enumerate(sorted(motivo), 1):
        for cella, (la, lo) in pixel_a_caso(c, a.per_esagono, escludi, rng).items():
            righe.append((cella, la, lo, c, motivo[c], zona_h3[c]))
        if i % 2000 == 0:
            print(f"\r  esagoni elaborati: {i:,}/{len(motivo):,}", end="")
    print()
    df = pd.DataFrame(righe, columns=["cella_id", "lat_centro", "lon_centro", "h3", "motivo", "zona"])
    pochi = int((df.groupby("h3").size() < a.per_esagono).sum())

    out = Path(a.output)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "celle_controllo.csv", index=False)
    # stesse colonne lette dallo script 20 per le osservazioni GBIF; anno di comodo, si usa --tutti-gli-anni
    pd.DataFrame({
        "gbifID": "CTRL_" + df.cella_id,
        "occurrenceStatus": "CONTROLLO",
        "continent": np.where(df.zona == "USA", "NORTH_AMERICA", "EUROPE"),
        "countryCode": np.where(df.zona == "USA", "US", ""),
        "decimalLatitude": df.lat_centro.map(lambda x: f"{x:.8f}"),
        "decimalLongitude": df.lon_centro.map(lambda x: f"{x:.8f}"),
        "year": 2020,
    }).to_csv(out / "punti_controllo.csv", index=False)
    print(f"Scritti {len(df):,} pixel di controllo in {df.h3.nunique():,} esagoni -> {out}/")
    if pochi:
        print(f"  {pochi} esagoni hanno meno di {a.per_esagono} pixel (esagoni piccoli o quasi tutti gia' osservati)")


if __name__ == "__main__":
    main()