#!/usr/bin/env python3
"""
Ispeziona le tabelle prodotte dagli script 20 (luce), 21 (celle del perimetro) e 22 (suolo):
per ognuna mostra righe, colonne, tipi, valori mancanti, se la chiave e' davvero univoca
e come si distribuiscono le colonne di stato. Solo lettura: non modifica nessun file.

Uso:  python scripts/ispeziona_luce_suolo.py
      python scripts/ispeziona_luce_suolo.py --cartella output      (se i CSV sono altrove)
"""
import argparse
from pathlib import Path

import duckdb
import pandas as pd

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 12)
pd.set_option("display.max_rows", 80)

# file -> (chiave attesa, colonne di stato da contare)
TABELLE = {
    "osservazioni.csv":      (["gbifID"], ["coord_stato", "coord_affidabile", "occurrenceStatus", "countryCode"]),
    "luce_celle.csv":        (["cella_id", "anno"], ["luce_stato", "luce_qualita", "anno"]),
    "celle_usa_europa.csv":  (["cella_id"], ["zona"]),
    "celle_controllo.csv":   (["cella_id"], ["motivo", "zona"]),     # solo in processed/controllo (script 24)
    "copertura_suolo.csv":   (["cella_id"], ["stato", "anno_riferimento", "intorno_celle"]),
    "perdita_alberi.csv":    (["cella_id", "anno"], ["stato", "soglia_chioma", "anno"]),
}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cartella", default="processed")
    a = p.parse_args()
    cartella = Path(a.cartella)
    con = duckdb.connect()

    for nome, (chiave, stati) in TABELLE.items():
        f = cartella / nome
        print(f"\n{'=' * 90}\n{nome}\n{'=' * 90}")
        if not f.exists():
            print("  (file assente)")
            continue
        sorgente = f"read_csv('{f.as_posix()}', header=true, sample_size=-1)"
        s = con.execute(f"SUMMARIZE SELECT * FROM {sorgente}").df()
        print(s[["column_name", "column_type", "null_percentage", "approx_unique", "min", "max"]].to_string(index=False))

        colonne = set(s["column_name"])
        k = [c for c in chiave if c in colonne]
        if k:
            elenco = ", ".join(f'"{c}"' for c in k)
            righe, distinte = con.execute(
                f"SELECT count(*), count(DISTINCT ({elenco})) FROM {sorgente}").fetchall()[0]
            esito = "OK, univoca" if righe == distinte else f"NON univoca: {righe - distinte:,} righe ripetute"
            print(f"\nChiave ({', '.join(k)}): {righe:,} righe, {distinte:,} combinazioni distinte -> {esito}")
        for c in stati:
            if c in colonne:
                conteggi = con.execute(f'SELECT "{c}", count(*) AS n FROM {sorgente} GROUP BY 1 ORDER BY 2 DESC LIMIT 15').df()
                print(f"\n{c}:")
                print(conteggi.to_string(index=False))


if __name__ == "__main__":
    main()