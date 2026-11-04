#!/usr/bin/env python3
"""
Diagnosi dei quattro problemi emersi da report_integrazione.json:
  A. misure senza stazione   B. uid duplicati   C. medie annuali duplicate   D. esito 'altro' (WQP)
Solo lettura: non modifica nessun file.   Uso: python scripts/diagnostica_integrazione.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT

import duckdb

A = ROOT / "processed" / "acque"
MS = f"'{(A / 'misure_singole.parquet').as_posix()}'"
ST = f"'{(A / 'stazioni.parquet').as_posix()}'"
MA = f"'{(A / 'medie_annuali.parquet').as_posix()}'"
WQP = f"'{(ROOT / 'processed' / 'wqp' / 'misure_pesticidi.parquet').as_posix()}'"

con = duckdb.connect()
con.execute(f"SET temp_directory='{(A / '_tmp_duckdb').as_posix()}'")


def titolo(t):
    print(f"\n{'=' * 80}\n{t}\n{'=' * 80}")


titolo("A. Misure senza stazione: da quale fonte vengono?")
con.execute(f"""CREATE TEMP TABLE orfane AS
                SELECT left(uid, 3) AS fonte, stazione, schema_id, count(*) AS misure
                FROM {MS} ANTI JOIN {ST} USING (stazione, schema_id)
                GROUP BY ALL""")
con.sql("SELECT fonte, sum(misure) AS misure, count(*) AS stazioni_mancanti FROM orfane GROUP BY 1").show()
print("Stazioni mancanti che esistono con un ALTRO schema_id (errore di abbinamento dello schema):")
con.sql(f"""SELECT fonte, count(*) AS stazioni, sum(misure) AS misure FROM orfane
            WHERE stazione IN (SELECT stazione FROM {ST}) GROUP BY 1""").show()
print("Le 10 stazioni mancanti con piu' misure:")
con.sql("SELECT * FROM orfane ORDER BY misure DESC LIMIT 10").show()

titolo("B. uid duplicati, per fonte")
con.sql(f"SELECT left(uid, 3) AS fonte, count(*) - count(DISTINCT uid) AS duplicati FROM {MS} GROUP BY 1").show()
print("WQP: nei gruppi con lo stesso (attivita, sostanza, frazione), quali colonne cambiano?")
con.execute(f"""CREATE TEMP TABLE gruppi AS
    SELECT attivita, sostanza_nome, coalesce(frazione, '') AS frazione, count(*) AS n,
           count(DISTINCT usgs_pcode)                 AS d_pcode,
           count(DISTINCT fornitore)                  AS d_fornitore,
           count(DISTINCT coalesce(tipo_valore, ''))  AS d_tipo_valore,
           count(DISTINCT valore_ug_l)                AS d_valore,
           count(DISTINCT stazione)                   AS d_stazione,
           count(DISTINCT data)                       AS d_data
    FROM {WQP} GROUP BY 1, 2, 3 HAVING count(*) > 1""")
con.sql("""SELECT count(*)                                        AS gruppi,
                  sum(n)                                          AS righe,
                  count(*) FILTER (WHERE d_pcode > 1)             AS cambia_pcode_usgs,
                  count(*) FILTER (WHERE d_fornitore > 1)         AS cambia_fornitore,
                  count(*) FILTER (WHERE d_tipo_valore > 1)       AS cambia_tipo_valore,
                  count(*) FILTER (WHERE d_valore > 1)            AS cambia_valore,
                  count(*) FILTER (WHERE d_stazione > 1)          AS cambia_stazione,
                  count(*) FILTER (WHERE d_data > 1)              AS cambia_data,
                  count(*) FILTER (WHERE d_pcode <= 1 AND d_fornitore <= 1 AND d_tipo_valore = 1
                                     AND d_valore <= 1 AND d_stazione = 1 AND d_data = 1) AS identici
           FROM gruppi""").show()
print("Tre gruppi di esempio:")
con.sql(f"""SELECT w.attivita, w.sostanza_nome, w.frazione, w.valore_ug_l, w.sotto_loq, w.usgs_pcode,
                   w.fornitore, w.tipo_valore, w.stato_risultato
            FROM {WQP} w
            JOIN (SELECT * FROM gruppi LIMIT 3) g
              ON g.attivita = w.attivita AND g.sostanza_nome = w.sostanza_nome
             AND g.frazione = coalesce(w.frazione, '')
            ORDER BY ALL""").show(max_width=250)

titolo("C. Medie annuali con lo stesso identificatore (stazione + sostanza + anno)")
con.sql(f"""SELECT * FROM {MA}
            WHERE (stazione, schema_id, sostanza_codice, anno) IN (
                SELECT (stazione, schema_id, sostanza_codice, anno) FROM {MA}
                GROUP BY ALL HAVING count(*) > 1 LIMIT 5)
            ORDER BY stazione, sostanza_codice, anno""").show(max_width=250)

titolo("D. WQP con esito 'altro' (ne' sotto LOQ ne' rilevato)")
con.sql(f"""SELECT count(*) AS righe,
                   count(*) FILTER (WHERE valore_ug_l IS NULL) AS senza_valore,
                   count(*) FILTER (WHERE loq_ug_l IS NULL)    AS senza_limite
            FROM {WQP} WHERE NOT sotto_loq AND NOT rilevato""").show()
con.sql(f"""SELECT tipo_valore, stato_risultato, tipo_limite, count(*) AS righe
            FROM {WQP} WHERE NOT sotto_loq AND NOT rilevato
            GROUP BY ALL ORDER BY righe DESC LIMIT 10""").show(max_width=250)