#!/usr/bin/env python3
"""
Copertura del suolo e perdita di alberi per ogni cella (la stessa cella da 500 m della luce).

Due fonti, entrambe pubbliche e senza account:
  - ESA WorldCover 2021 (v200), 10 m: percentuale di superficie per classe
    (alberi, arbusti, prati, coltivi, urbano, suolo nudo, neve, acqua, zone umide...).
  - Hansen Global Forest Change (v1.12, 2000-2024), 30 m: alberi presenti nel 2000
    e anno in cui sono stati persi.

Input : un CSV con le colonne cella_id, lat_centro, lon_centro
        (va bene processed/celle_usa_europa.csv dello script 21, o processed/controllo/celle_controllo.csv dello script 24).
Output (nella cartella di output):
  copertura_suolo.csv   una riga per cella (WorldCover): pct_* = le 11 classi, g_* = i 7 gruppi comuni
  perdita_alberi.csv    una riga per cella e anno (Hansen)
                        pct_chioma_2000 = quota della cella con chioma >= soglia nel 2000 (il punto di partenza)
                        pct_persa_anno / pct_persa_cumulata = quota della cella dove la chioma e' stata persa
                        pct_chioma_residua = pct_chioma_2000 - perdita cumulata (la ricrescita non e' conteggiata)
  Attenzione: la chioma Hansen 2000 non e' confrontabile in valore assoluto con gli alberi di WorldCover
  2021 (fonti, anni e definizioni diverse): serve come base per misurare la perdita.

Modifiche del 04/11/2026:
  - anni Hansen predefiniti 2012-2023 (periodo deciso, D1);
  - ogni tessera letta viene registrata in <cartella-tif>/manifest_copertura.csv
    (fonte, tessera, URL, dimensione, data): resta anche se la tessera viene cancellata
    con --elimina-tif (requisito 15).

Uso tipico:
  python scripts/22_copertura_suolo.py --celle processed/celle_usa_europa.csv --solo-controllo   # quanti file e GB
  python scripts/22_copertura_suolo.py --celle processed/celle_usa_europa.csv --elimina-tif

Se si interrompe, rilanciando lo stesso comando riprende dai file mancanti.
Dipendenze: pip install pandas numpy requests rasterio
"""
import argparse
import csv
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.windows import Window

GRADI_CELLA = 1 / 240          # una cella Black Marble = 15 secondi d'arco
WC_URL = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
HG_URL = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2024-v1.12/Hansen_GFC-2024-v1.12_{layer}_{t}.tif"
FONTE_WC = "ESA WorldCover 2021 v200"
FONTE_HG = "Hansen Global Forest Change v1.12"
ANNO_WC = 2021

CLASSI_WC = {10: "alberi", 20: "arbusti", 30: "prati", 40: "coltivi", 50: "urbano", 60: "suolo_nudo",
             70: "neve_ghiaccio", 80: "acqua", 90: "zone_umide", 95: "mangrovie", 100: "muschi_licheni"}
# gruppi comuni, per confrontare zone e fonti diverse (la tabella e' documentata nel progetto)
GRUPPI = {"bosco": [10], "prati_arbusti": [20, 30, 100], "agricolo": [40], "urbano": [50],
          "suolo_nudo_neve": [60, 70], "acqua": [80], "zone_umide": [90, 95]}

sessione = requests.Session()
sessione.headers["User-Agent"] = "corso-dms-lucciole/1.0 (progetto universitario)"


# ----------------------------------------------------------------------------
# Nomi delle tessere, download e manifest
# ----------------------------------------------------------------------------
def nome_wc(lat, lon):
    """WorldCover: tessere da 3 gradi, il nome indica l'angolo in basso a sinistra."""
    a, o = math.floor(lat / 3) * 3, math.floor(lon / 3) * 3
    return f"{'N' if a >= 0 else 'S'}{abs(a):02d}{'E' if o >= 0 else 'W'}{abs(o):03d}"


def nome_hansen(lat, lon):
    """Hansen: blocchi da 10 gradi, il nome indica l'angolo in alto a sinistra."""
    a, o = math.floor(lat / 10) * 10 + 10, math.floor(lon / 10) * 10
    return f"{abs(a):02d}{'N' if a >= 0 else 'S'}_{abs(o):03d}{'E' if o >= 0 else 'W'}"


def dimensione_remota(url):
    """Dimensione del file in byte, oppure None se il file non esiste."""
    for tentativo in range(3):
        try:
            r = sessione.head(url, timeout=60, allow_redirects=True)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return int(r.headers["content-length"])
        except requests.RequestException:
            if tentativo == 2:
                raise
            time.sleep(3)


def scarica(url, destinazione, dimensione):
    if destinazione.exists() and destinazione.stat().st_size == dimensione:
        return destinazione
    parziale = destinazione.with_suffix(".part")
    for tentativo in range(3):
        try:
            with sessione.get(url, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(parziale, "wb") as f:
                    for blocco in r.iter_content(1 << 20):
                        f.write(blocco)
            if parziale.stat().st_size != dimensione:
                raise IOError("download incompleto")
            parziale.rename(destinazione)
            return destinazione
        except (requests.RequestException, IOError) as e:
            print(f"   tentativo {tentativo + 1}/3 fallito ({e})")
            time.sleep(5)
    sys.exit(f"Impossibile scaricare {url}")


def registra_manifest(cartella, fonte, tessera, strato, url, dimensione):
    """Una riga per tessera letta: resta anche se la tessera viene cancellata (requisito 15)."""
    manifest = cartella / "manifest_copertura.csv"
    nuovo = not manifest.exists()
    with open(manifest, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuovo:
            w.writerow(["fonte", "tessera", "strato", "url", "dimensione_byte", "data_lettura_utc"])
        w.writerow([fonte, tessera, strato, url, dimensione, datetime.now(timezone.utc).isoformat(timespec="seconds")])


# ----------------------------------------------------------------------------
# Lettura delle finestre di pixel (una per cella)
# ----------------------------------------------------------------------------
def elabora(celle, aperti, intorno, funzione):
    """Per ogni cella legge i pixel che la coprono (piu' `intorno` celle attorno) e applica `funzione`.
    `aperti` sono raster aperti con la stessa griglia. Legge a strisce, una per riga di celle."""
    ref = aperti[0]
    ox, oy, a, py = ref.transform.c, ref.transform.f, ref.transform.a, -ref.transform.e
    mezza = (0.5 + intorno) * GRADI_CELLA
    lon, lat = celle["lon_centro"].values, celle["lat_centro"].values
    c0 = np.clip(np.rint((lon - mezza - ox) / a).astype(int), 0, ref.width)
    c1 = np.clip(np.rint((lon + mezza - ox) / a).astype(int), 0, ref.width)
    r0 = np.clip(np.rint((oy - (lat + mezza)) / py).astype(int), 0, ref.height)
    r1 = np.clip(np.rint((oy - (lat - mezza)) / py).astype(int), 0, ref.height)
    risultati = [None] * len(celle)
    righe = pd.DataFrame({"r0": r0, "r1": r1, "i": np.arange(len(celle))})
    for (ra, rb), gruppo in righe.groupby(["r0", "r1"]):
        if rb <= ra:
            continue
        idx = gruppo["i"].values
        cmin, cmax = int(c0[idx].min()), int(c1[idx].max())
        if cmax <= cmin:
            continue
        strisce = [s.read(1, window=Window(cmin, int(ra), cmax - cmin, int(rb - ra))) for s in aperti]
        for i in idx:
            if c1[i] <= c0[i]:
                continue
            risultati[i] = funzione([st[:, c0[i] - cmin: c1[i] - cmin] for st in strisce])
    return risultati


def conta_classi(sub):
    return np.bincount(sub[0].ravel(), minlength=101)[:101]


def conta_alberi(sub, soglia):
    tc, perdita = sub
    maschera = tc >= soglia
    return int(tc.size), int(maschera.sum()), np.bincount(perdita[maschera], minlength=25)[:25]


# ----------------------------------------------------------------------------
# WorldCover
# ----------------------------------------------------------------------------
def riga_wc(cella_id, intorno, conteggi, stato):
    r = {"cella_id": cella_id, "fonte": FONTE_WC, "anno_riferimento": ANNO_WC, "intorno_celle": intorno}
    if conteggi is None:
        r.update({"n_pixel": np.nan, "pct_nodata": np.nan, **{f"pct_{n}": np.nan for n in CLASSI_WC.values()},
                  **{f"g_{n}": np.nan for n in GRUPPI}, "stato": stato})
        return r
    totale = int(conteggi.sum())
    valido = totale - int(conteggi[0])               # 0 = nessun dato
    r["n_pixel"] = totale
    r["pct_nodata"] = round(100 * conteggi[0] / totale, 2) if totale else np.nan
    for cod, nome in CLASSI_WC.items():
        r[f"pct_{nome}"] = round(100 * conteggi[cod] / valido, 2) if valido else np.nan
    for g, codici in GRUPPI.items():
        r[f"g_{g}"] = round(100 * sum(int(conteggi[c]) for c in codici) / valido, 2) if valido else np.nan
    r["stato"] = "ok" if valido else "nessun_dato"
    return r


def fai_worldcover(celle, a, cartella_tif, cartella_parz):
    celle = celle.assign(tile=[nome_wc(la, lo) for la, lo in zip(celle.lat_centro, celle.lon_centro)])
    for k, (tile, g) in enumerate(celle.groupby("tile"), 1):
        parz = cartella_parz / f"wc_{tile}_i{a.intorno}.csv"
        if parz.exists():
            continue
        url = WC_URL.format(t=tile)
        dim = dimensione_remota(url)
        print(f"[WorldCover {k}/{celle.tile.nunique()}] {tile} ({len(g)} celle" + (f", {dim / 1e6:.0f} MB)" if dim else ", tessera assente)"))
        if dim is None:
            pd.DataFrame([riga_wc(c, a.intorno, None, "tessera_assente") for c in g.cella_id]).to_csv(parz, index=False)
            continue
        ris = None
        for tentativo in (1, 2, 3):
            percorso = scarica(url, cartella_tif / f"WorldCover_{tile}.tif", dim)
            try:
                with rasterio.open(percorso) as src:
                    ris = elabora(g, [src], a.intorno, conta_classi)
                break
            except (rasterio.errors.RasterioError, OSError, ValueError) as e:
                print(f"   file illeggibile ({e}): lo cancello e lo riscarico (tentativo {tentativo}/3)")
                percorso.unlink(missing_ok=True)
        if ris is None:
            print(f"   ATTENZIONE: {tile} resta illeggibile, passo al prossimo")
            continue
        registra_manifest(cartella_tif, FONTE_WC, tile, "Map", url, dim)
        pd.DataFrame([riga_wc(c, a.intorno, r, "ok" if r is not None else "fuori_finestra")
                      for c, r in zip(g.cella_id, ris)]).to_csv(parz, index=False)
        if a.elimina_tif:
            percorso.unlink(missing_ok=True)


# ----------------------------------------------------------------------------
# Hansen
# ----------------------------------------------------------------------------
def righe_hansen(cella_id, intorno, soglia, anni, risultato):
    base = {"cella_id": cella_id, "soglia_chioma": soglia, "intorno_celle": intorno}
    if risultato is None:
        return [{**base, "anno": y, "n_pixel": np.nan, "pct_chioma_2000": np.nan, "pct_persa_anno": np.nan,
                 "pct_persa_cumulata": np.nan, "pct_chioma_residua": np.nan, "stato": "senza_dato"} for y in anni]
    n, n_alberi, perdite = risultato
    pct_alberi = 100 * n_alberi / n
    cumulata = 100 * np.cumsum(perdite[1:25]) / n          # perdite[k] = pixel persi nell'anno 2000+k
    righe = []
    for y in anni:
        k = y - 2000
        righe.append({**base, "anno": y, "n_pixel": n, "pct_chioma_2000": round(pct_alberi, 2),
                      "pct_persa_anno": round(100 * perdite[k] / n, 2), "pct_persa_cumulata": round(cumulata[k - 1], 2),
                      "pct_chioma_residua": round(pct_alberi - cumulata[k - 1], 2), "stato": "ok"})
    return righe


def fai_hansen(celle, a, anni, cartella_tif, cartella_parz):
    celle = celle.assign(blocco=[nome_hansen(la, lo) for la, lo in zip(celle.lat_centro, celle.lon_centro)])
    for k, (blocco, g) in enumerate(celle.groupby("blocco"), 1):
        parz = cartella_parz / f"hg_{blocco}_i{a.intorno}_s{a.soglia_chioma}_{anni[0]}-{anni[-1]}.csv"
        if parz.exists():
            continue
        urls = {ly: HG_URL.format(layer=ly, t=blocco) for ly in ("treecover2000", "lossyear")}
        dims = {ly: dimensione_remota(u) for ly, u in urls.items()}
        mancante = any(d is None for d in dims.values())
        print(f"[Hansen {k}/{celle.blocco.nunique()}] {blocco} ({len(g)} celle" +
              (", blocco assente)" if mancante else f", {sum(dims.values()) / 1e6:.0f} MB)"))
        if mancante:
            pd.DataFrame([r for c in g.cella_id for r in righe_hansen(c, a.intorno, a.soglia_chioma, anni, None)]).to_csv(parz, index=False)
            continue
        ris = None
        for tentativo in (1, 2, 3):
            percorsi = {ly: scarica(urls[ly], cartella_tif / f"Hansen_{ly}_{blocco}.tif", dims[ly]) for ly in urls}
            try:
                with rasterio.open(percorsi["treecover2000"]) as tc, rasterio.open(percorsi["lossyear"]) as ly:
                    if (tc.width, tc.height) != (ly.width, ly.height):
                        raise ValueError("i due strati Hansen non hanno la stessa griglia")
                    ris = elabora(g, [tc, ly], a.intorno, lambda sub: conta_alberi(sub, a.soglia_chioma))
                break
            except (rasterio.errors.RasterioError, OSError, ValueError) as e:
                print(f"   file illeggibile ({e}): li cancello e li riscarico (tentativo {tentativo}/3)")
                for p in percorsi.values():
                    p.unlink(missing_ok=True)
        if ris is None:
            print(f"   ATTENZIONE: {blocco} resta illeggibile, passo al prossimo")
            continue
        for ly in urls:
            registra_manifest(cartella_tif, FONTE_HG, blocco, ly, urls[ly], dims[ly])
        pd.DataFrame([r for c, x in zip(g.cella_id, ris) for r in righe_hansen(c, a.intorno, a.soglia_chioma, anni, x)]).to_csv(parz, index=False)
        if a.elimina_tif:
            for p in percorsi.values():
                p.unlink(missing_ok=True)


# ----------------------------------------------------------------------------
# Programma principale
# ----------------------------------------------------------------------------
def piano(celle):
    """Quanti file e quanti GB servono, senza scaricare niente."""
    voci = []
    for t in sorted({nome_wc(la, lo) for la, lo in zip(celle.lat_centro, celle.lon_centro)}):
        voci.append(("WorldCover", t, WC_URL.format(t=t)))
    for b in sorted({nome_hansen(la, lo) for la, lo in zip(celle.lat_centro, celle.lon_centro)}):
        for ly in ("treecover2000", "lossyear"):
            voci.append(("Hansen", b, HG_URL.format(layer=ly, t=b)))
    with ThreadPoolExecutor(8) as ex:
        dim = list(ex.map(dimensione_remota, [v[2] for v in voci]))
    for fonte in ("WorldCover", "Hansen"):
        d = [x for v, x in zip(voci, dim) if v[0] == fonte and x]
        assenti = sum(1 for v, x in zip(voci, dim) if v[0] == fonte and not x)
        print(f"{fonte}: {len(d)} file, {sum(d) / 1e9:.1f} GB" + (f" ({assenti} file assenti)" if assenti else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--celle", required=True, help="CSV con cella_id, lat_centro, lon_centro (es. processed/celle_usa_europa.csv)")
    p.add_argument("--fonte", choices=["worldcover", "hansen", "entrambe"], default="entrambe")
    p.add_argument("--cartella-output", default="processed")
    p.add_argument("--cartella-tif", default="raw/copertura", help="dove salvare le tessere scaricate")
    p.add_argument("--elimina-tif", action="store_true", help="cancella ogni tessera dopo l'uso")
    p.add_argument("--intorno", type=int, default=0,
                   help="celle attorno da includere: 0 = solo la cella (500 m), 1 = 3x3 celle (1,5 km)")
    p.add_argument("--soglia-chioma", type=int, default=30, help="Hansen: % di chioma nel 2000 per contare un pixel come alberato")
    p.add_argument("--anni", default="2012-2023", help="Hansen: anni in uscita (default 2012-2023, periodo deciso)")
    p.add_argument("--solo-controllo", action="store_true", help="mostra file e GB necessari senza scaricare")
    p.add_argument("--per-excel", action="store_true", help="CSV con ';' e virgola decimale")
    a = p.parse_args()

    anno0, anno1 = (int(x) for x in a.anni.split("-"))
    if not (2001 <= anno0 <= anno1 <= 2024):
        sys.exit("Hansen copre gli anni 2001-2024: usa per esempio --anni 2012-2023")
    anni = list(range(anno0, anno1 + 1))

    celle = (pd.read_csv(a.celle, usecols=["cella_id", "lat_centro", "lon_centro"])
             .drop_duplicates("cella_id").reset_index(drop=True))
    print(f"{len(celle)} celle distinte")
    if a.solo_controllo:
        piano(celle)
        return

    out = Path(a.cartella_output); out.mkdir(parents=True, exist_ok=True)
    cartella_tif = Path(a.cartella_tif); cartella_tif.mkdir(parents=True, exist_ok=True)
    cartella_parz = out / "_parziali_copertura"; cartella_parz.mkdir(exist_ok=True)

    if a.fonte in ("worldcover", "entrambe"):
        fai_worldcover(celle, a, cartella_tif, cartella_parz)
    if a.fonte in ("hansen", "entrambe"):
        fai_hansen(celle, a, anni, cartella_tif, cartella_parz)

    def scrivi(df, nome):
        if a.per_excel:
            df.to_csv(out / nome, index=False, sep=";", decimal=",", encoding="utf-8-sig")
        else:
            df.to_csv(out / nome, index=False)
        print(f"Scritto {out / nome} ({len(df)} righe)")

    sfx_wc = f"_i{a.intorno}.csv"
    sfx_hg = f"_i{a.intorno}_s{a.soglia_chioma}_{anni[0]}-{anni[-1]}.csv"
    for prefisso, suffisso, nome in (("wc_", sfx_wc, "copertura_suolo.csv"), ("hg_", sfx_hg, "perdita_alberi.csv")):
        files = sorted(cartella_parz.glob(f"{prefisso}*{suffisso}"))
        if files:
            df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
            scrivi(df, nome)
            print("   stati:", df["stato"].value_counts().to_dict())
    print("Fatto. Se compaiono avvisi su file illeggibili, rilancia lo stesso comando per riprovare solo quelli.")


if __name__ == "__main__":
    main()