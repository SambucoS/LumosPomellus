#!/usr/bin/env python3
"""
Scarica dal Water Quality Portal le stazioni che compaiono nelle misure ma mancano nel
download delle stazioni (diagnosi: ~12.500 stazioni, quasi tutte USGS, con ~3,6 milioni di misure).

Legge le misure gia' pulite (processed/wqp/misure_pesticidi.parquet, script 09), trova le
stazioni assenti da processed/wqp/stazioni.parquet e le richiede al servizio Station del WQP
a blocchi di 150. Ogni blocco e' salvato come ZIP in raw/wqp/stazioni/, accanto agli altri:
rilanciando lo script 09 vengono lette insieme a quelle gia' presenti.

Uso:   python scripts/09_wqp_pesticidi.py            (prima volta: produce l'elenco delle misure)
       python scripts/09b_wqp_stazioni_mancanti.py
       python scripts/09_wqp_pesticidi.py            (di nuovo, ora con tutte le stazioni)
Output: raw/wqp/stazioni/mancanti_NNN.zip + raw/wqp/stazioni/mancanti_manifest.json
"""
import csv, io, json, sys, time, urllib.parse, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT, RAW

import duckdb

PROC = ROOT / "processed" / "wqp"
DEST = RAW / "wqp" / "stazioni"
URL = "https://www.waterqualitydata.us/data/Station/search"
BLOCCO = 150


def scarica(ids, dest, tentativi=3):
    query = urllib.parse.urlencode({"siteid": ";".join(ids), "mimeType": "csv", "zip": "yes"})
    req = urllib.request.Request(f"{URL}?{query}", headers={"User-Agent": "corso-dms-lucciole/1.0 (progetto universitario)"})
    for i in range(1, tentativi + 1):
        try:
            with urllib.request.urlopen(req, timeout=300) as r, open(dest.with_suffix(".parziale"), "wb") as out:
                out.write(r.read())
            dest.with_suffix(".parziale").replace(dest)
            return
        except Exception as e:                      # rete instabile o servizio occupato: si riprova
            print(f"\n  tentativo {i} fallito: {e}")
            if i == tentativi:
                raise
            time.sleep(15 * i)


def righe_nello_zip(path):
    with zipfile.ZipFile(path) as z, z.open(z.infolist()[0]) as f:
        return {row["MonitoringLocationIdentifier"]
                for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", newline=""))}


def main():
    m, s = PROC / "misure_pesticidi.parquet", PROC / "stazioni.parquet"
    if not m.exists():
        sys.exit("Manca processed/wqp/misure_pesticidi.parquet: esegui prima scripts/09_wqp_pesticidi.py")
    mancanti = [r[0] for r in duckdb.sql(f"""
        SELECT DISTINCT stazione FROM '{m.as_posix()}'
        WHERE stazione NOT IN (SELECT stazione FROM '{s.as_posix()}')
        ORDER BY 1""").fetchall()]
    print(f"Stazioni da recuperare: {len(mancanti):,}")
    if not mancanti:
        return
    DEST.mkdir(parents=True, exist_ok=True)
    trovate, file = set(), []
    blocchi = [mancanti[i:i + BLOCCO] for i in range(0, len(mancanti), BLOCCO)]
    for n, ids in enumerate(blocchi, 1):
        dest = DEST / f"mancanti_{n:03d}.zip"
        if not dest.exists():
            scarica(ids, dest)
            time.sleep(1)                           # una richiesta al secondo, per non sovraccaricare il servizio
        trovate |= righe_nello_zip(dest)
        file.append(dest.name)
        print(f"\r  blocco {n}/{len(blocchi)}  trovate finora {len(trovate):,}", end="")
    print()
    non_trovate = sorted(set(mancanti) - trovate)
    (DEST / "mancanti_manifest.json").write_text(json.dumps({
        "fonte": "Water Quality Portal, servizio Station (WQX 2.2)",
        "url": URL,
        "data_acquisizione": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "motivo": "stazioni presenti nelle misure ma assenti dal download delle stazioni",
        "richieste": len(mancanti), "trovate": len(trovate & set(mancanti)),
        "non_trovate": non_trovate, "file": file,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Trovate {len(trovate & set(mancanti)):,} su {len(mancanti):,}. "
          f"Non trovate: {len(non_trovate):,} (elenco in mancanti_manifest.json). Ora rilancia lo script 09.")


if __name__ == "__main__":
    main()