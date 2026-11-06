#!/usr/bin/env python3
"""
Tabelle finali della parte luce e suolo, in Parquet: le stesse misure prodotte dagli script 20-24, gia' filtrate
e pronte per il caricamento in MongoDB (script 34). Servono a condividere i risultati senza rieseguire gli script
di download (ore di download da NASA ed ESA).

Legge (CSV degli script 20, 21, 22, 24):
  processed/celle_usa_europa.csv, processed/luce_celle.csv, processed/copertura_suolo.csv,
  processed/perdita_alberi.csv, processed/osservazioni_pixel.csv,
  processed/controllo/celle_controllo.csv, processed/controllo/luce_celle.csv,
  processed/controllo/copertura_suolo.csv, processed/controllo/perdita_alberi.csv
Scrive in processed/luce_suolo/:
  celle_osservazioni.parquet   pixel con osservazioni nel perimetro (D18): tutte le colonne dello script 21
  celle_controllo.parquet      pixel di controllo (D17): cella_id, centro, esagono H3, motivo, zona
  luce_*.parquet               luce per pixel e anno, 2012-2023, solo misure riuscite
  perdita_*.parquet            perdita di alberi per pixel e anno, 2012-2023
  copertura_*.parquet          uso del suolo WorldCover 2021, una riga per pixel
  legami_osservazioni.parquet  osservazione GBIF -> pixel (script 21, dalla pulizia unica dello script 11)
  report_luce_suolo.json       righe e dimensione di ogni file
I filtri sono gli stessi dello script 34: chi riceve la cartella carica MongoDB senza i CSV.
Misure aggiunte (script 26: pixel dei rilievi Firefly Watch, D23, ed esagoni che non avevano controlli): se esistono
processed/aggiunte/osservazioni/ e processed/aggiunte/controllo/, i loro CSV si uniscono a quelli di prima.
Pixel misurati due volte (05/11/2026): alcuni pixel dei rilievi Firefly Watch erano gia' stati misurati nei CSV di
prima (lo script 20 aveva misurato una lista piu' ampia del perimetro), ma lo script 26 li cercava solo nei Parquet,
quindi sono stati rimisurati nelle aggiunte (18 pixel per suolo e perdita di alberi, 21 per la luce). Le due misure
sono identiche (stesse tessere): si tiene una sola riga per pixel, e per pixel e anno, preferendo quella delle
aggiunte. Il report conta le righe tolte.
Pixel con osservazioni e legami vengono dallo script 21 (disallineamento 2): eseguire prima lo script 21.
Con --solo-osservazioni riscrive solo questi due file: chi non ha i CSV di luce e suolo (non e' responsabile della
fonte) puo' cosi' riallineare la cartella ricevuta alla propria pulizia delle lucciole.

Uso:  python scripts/25_luce_suolo_parquet.py [--solo-osservazioni]
"""
import argparse
import json
from pathlib import Path

import duckdb

from comune import ROOT

PROC = ROOT / "processed"
CTRL = PROC / "controllo"
OUT = PROC / "luce_suolo"
AGG = PROC / "aggiunte"
ANNI = (2012, 2023)
GRUPPI = ["bosco", "prati_arbusti", "agricolo", "urbano", "suolo_nudo_neve", "acqua", "zone_umide"]
CLASSI = ["alberi", "arbusti", "prati", "coltivi", "urbano", "suolo_nudo", "neve_ghiaccio", "acqua",
          "zone_umide", "mangrovie", "muschi_licheni"]


def csv(f):
    return f"read_csv('{Path(f).as_posix()}', header=true)"


def csv_uniti(nome, *cartelle):
    """Lo stesso CSV da piu' cartelle (misure di prima e aggiunte dello script 26), unito per nome di colonna.
    La colonna `aggiunta` (vero per le righe delle aggiunte) serve a scegliere una riga sola per i pixel doppi."""
    files = [Path(c) / nome for c in cartelle if (Path(c) / nome).exists()]
    if not files:
        raise SystemExit(f"Manca {nome} in {', '.join(str(c) for c in cartelle)}")
    lista = ", ".join(f"'{f.as_posix()}'" for f in files)
    agg = AGG.as_posix()
    return (f"(SELECT *, starts_with(filename, '{agg}') AS aggiunta "
            f"FROM read_csv([{lista}], header=true, union_by_name=true, filename=true))")


def una_riga(*chiave):
    """Una sola riga per chiave (pixel, o pixel e anno): per i pixel misurati due volte vince l'aggiunta."""
    return f"QUALIFY row_number() OVER (PARTITION BY {', '.join(chiave)} ORDER BY aggiunta DESC) = 1"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--solo-osservazioni", action="store_true",
                   help="riscrive solo celle_osservazioni e legami_osservazioni (dallo script 21)")
    a = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false")
    con.execute(f"CREATE TABLE oss AS SELECT * FROM {csv(PROC / 'celle_usa_europa.csv')}")
    doppi = {}
    if a.solo_osservazioni:
        tabelle = {"celle_osservazioni": "SELECT * FROM oss"}
    else:
        con.execute(f"CREATE TABLE ctrl AS SELECT DISTINCT cella_id, lat_centro, lon_centro, h3, motivo, zona "
                    f"FROM {csv_uniti('celle_controllo.csv', CTRL, AGG / 'controllo')}")
        tabelle, doppi = altre_tabelle(con)
    tabelle["legami_osservazioni"] = f"""
        SELECT oss_id, cella_id
        FROM read_csv('{(PROC / 'osservazioni_pixel.csv').as_posix()}', header=true, all_varchar=true)
        SEMI JOIN oss USING (cella_id)"""
    scrivi(con, tabelle, a.solo_osservazioni, doppi)


def altre_tabelle(con):
    copertura_col = ", ".join(["cella_id", "fonte", "stato", "pct_nodata"]
                              + [f"pct_{c}" for c in CLASSI] + [f"g_{g}" for g in GRUPPI])
    tabelle = {
        "celle_osservazioni": "SELECT * FROM oss",
        "celle_controllo": "SELECT * FROM ctrl",
    }
    doppi = {}
    for sigla, cartella, celle in (("osservazioni", PROC, "oss"), ("controllo", CTRL, "ctrl")):
        cartelle = (cartella, AGG / sigla)
        fonti = {
            f"luce_{sigla}": (f"""
                SELECT cella_id, anno::INT AS anno, luce_nw_cm2_sr, luce_qualita::INT AS luce_qualita,
                       luce_n_osservazioni::INT AS luce_n_osservazioni, aggiunta
                FROM {csv_uniti('luce_celle.csv', *cartelle)} SEMI JOIN {celle} USING (cella_id)
                WHERE luce_stato = 'ok' AND anno BETWEEN {ANNI[0]} AND {ANNI[1]}""", ("cella_id", "anno")),
            f"perdita_{sigla}": (f"""
                SELECT cella_id, anno::INT AS anno, pct_chioma_2000, pct_persa_anno, pct_persa_cumulata, aggiunta
                FROM {csv_uniti('perdita_alberi.csv', *cartelle)} SEMI JOIN {celle} USING (cella_id)
                WHERE stato = 'ok' AND anno BETWEEN {ANNI[0]} AND {ANNI[1]}""", ("cella_id", "anno")),
            f"copertura_{sigla}": (f"""
                SELECT {copertura_col}, aggiunta
                FROM {csv_uniti('copertura_suolo.csv', *cartelle)} SEMI JOIN {celle} USING (cella_id)""",
                                   ("cella_id",)),
        }
        for nome, (sql, chiave) in fonti.items():
            tutte = con.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0]
            tabelle[nome] = f"SELECT * EXCLUDE (aggiunta) FROM ({sql}) {una_riga(*chiave)}"
            uniche = con.execute(f"SELECT count(*) FROM ({tabelle[nome]})").fetchone()[0]
            if tutte > uniche:
                doppi[f"{nome}.parquet"] = tutte - uniche
                print(f"  {nome}: {tutte - uniche:,} righe doppie tolte (pixel misurati due volte)")
    return tabelle, doppi


def scrivi(con, tabelle, solo_osservazioni, doppi):
    f_rep = OUT / "report_luce_suolo.json"
    report = {"anni": list(ANNI), "file": {}}
    if solo_osservazioni and f_rep.exists():                     # tiene le righe degli altri file ricevuti
        report = json.loads(f_rep.read_text(encoding="utf-8"))
    # l'ordine delle righe va rispettato nella scrittura: con preserve_insertion_order = false (impostato sopra per
    # la memoria) DuckDB puo' ignorare ORDER BY nel COPY, e il file esce non ordinato (fino a 7 volte piu' grande,
    # diverso a ogni esecuzione e non verificabile con sha256)
    con.execute("SET preserve_insertion_order = true")
    for nome, sql in tabelle.items():
        f = OUT / f"{nome}.parquet"
        con.execute(f"COPY (SELECT * FROM ({sql}) ORDER BY ALL) TO '{f.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        righe = con.execute(f"SELECT count(*) FROM '{f.as_posix()}'").fetchone()[0]
        report["file"][f.name] = {"righe": righe, "mb": round(f.stat().st_size / 1e6, 1)}
        if f.name in doppi:
            report["file"][f.name]["righe_doppie_tolte"] = doppi[f.name]
        print(f"  {f.name:32s} {righe:>12,} righe  {f.stat().st_size / 1e6:8.1f} MB")
    totale = sum(v["mb"] for v in report["file"].values())
    report["totale_mb"] = round(totale, 1)
    f_rep.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Totale {totale:.1f} MB in {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()