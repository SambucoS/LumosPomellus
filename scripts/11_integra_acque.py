#!/usr/bin/env python3
"""
Integrazione delle due fonti sulla qualita' dell'acqua (EEA Waterbase + Water Quality Portal)
in tabelle uniche, una per entita' del modello concettuale.

Legge:  processed/waterbase/*  (script 05)  e  processed/wqp/*  (script 09)
Scrive: processed/acque/stazioni.parquet, sostanze.parquet,
        misure_singole.parquet, medie_annuali.parquet, report_integrazione.json

Scelte (da riportare nella documentazione):
  - stazioni: identificatore stazione + schema_id; per il WQP schema_id = 'WQP';
    categoria_acqua spostata dalle misure alla stazione (verificato: costante per stazione);
    cella H3 (risoluzione 5) calcolata dalle coordinate, vuota se mancano;
  - sostanze: codice EEA quando esiste, altrimenti 'WQP:' + nome; uso diviso in una lista;
  - misure: uid con il prefisso della fonte; esito_rilevamento comune alle due fonti
    (l'EEA distingue solo 'sotto_loq' e 'quantificato', il WQP anche 'rilevato_non_quantificato');
  - correzioni: anomalo vuoto -> false (EEA); limiti di quantificazione negativi (-9999) -> vuoti.

Uso:  python scripts/10_integra_acque.py      (richiede: pip install h3)
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT

import duckdb
import h3
import pandas as pd

EEA = ROOT / "processed" / "waterbase"
WQP = ROOT / "processed" / "wqp"
OUT = ROOT / "processed" / "acque"
RIS_H3 = 5


def p(path):
    """Percorso tra apici, pronto da inserire in una query DuckDB."""
    return "'" + Path(path).as_posix() + "'"


def main():
    for f in (EEA / "misure_pesticidi.parquet", WQP / "misure_pesticidi.parquet"):
        if not f.exists():
            sys.exit(f"Manca {f}: esegui prima lo script che lo produce (05 per l'EEA, 09 per il WQP).")
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET temp_directory={p(OUT / '_tmp_duckdb')}")
    con.execute("SET preserve_insertion_order=false")
    q = lambda sql: con.execute(sql).fetchone()[0]
    report = {}

    # ------------------------------------------------------------------ stazioni
    print("1. Stazioni")
    st = con.sql(f"""
        WITH cat_eea AS (          -- la categoria d'acqua e' costante per stazione: la si prende dalle misure
            SELECT stazione, schema_id, any_value(categoria_acqua) AS categoria_acqua
            FROM (SELECT stazione, schema_id, categoria_acqua FROM {p(EEA / 'misure_pesticidi.parquet')}
                  UNION ALL
                  SELECT stazione, schema_id, categoria_acqua FROM {p(EEA / 'medie_annuali_pesticidi.parquet')})
            GROUP BY ALL
        )
        SELECT s.stazione, s.schema_id, 'EEA' AS fonte, s.paese, s.nome, c.categoria_acqua,
               s.riservatezza, s.lat, s.lon
        FROM {p(EEA / 'stazioni.parquet')} s LEFT JOIN cat_eea c USING (stazione, schema_id)
        UNION ALL BY NAME
        SELECT stazione, 'WQP' AS schema_id, 'WQP' AS fonte, paese, nome, categoria_acqua,
               tipo_stazione, stato_fips, contea_fips, lat, lon
        FROM {p(WQP / 'stazioni.parquet')}
    """).df()
    st["cella"] = [h3.latlng_to_cell(la, lo, RIS_H3) if pd.notna(la) and pd.notna(lo) else None
                   for la, lo in zip(st["lat"], st["lon"])]
    con.register("st", st)
    con.execute(f"COPY st TO {p(OUT / 'stazioni.parquet')} (FORMAT PARQUET)")
    report["stazioni"] = {
        "totale": len(st),
        "per_fonte": st["fonte"].value_counts().to_dict(),
        "senza_cella": int(st["cella"].isna().sum()),
        "celle_distinte": int(st["cella"].nunique()),
        "identificatori_duplicati": int(st.duplicated(["stazione", "schema_id"]).sum()),
    }

    # ------------------------------------------------------------------ sostanze
    print("2. Sostanze")
    con.execute(rf"""
        COPY (
            WITH abbinate AS (
                SELECT DISTINCT sostanza_eea
                FROM read_csv({p(WQP / 'sostanze_wqp.csv')}, header=true, all_varchar=true)
                WHERE sostanza_eea IS NOT NULL
            )
            SELECT codice, nome,
                   CASE WHEN codice IN (SELECT sostanza_eea FROM abbinate) THEN 'EEA+WQP' ELSE 'EEA' END AS fonte,
                   regexp_split_to_array(uso, ',\s*')         AS uso,
                   TRY_CAST(approvata_ue AS BOOLEAN)          AS approvata_ue,
                   TRY_CAST(approvata_fino_a AS DATE)         AS approvata_fino_a,
                   TRY_CAST(aa_eqs_ug_l AS DOUBLE)            AS aa_eqs_ug_l,
                   TRY_CAST(mac_eqs_ug_l AS DOUBLE)           AS mac_eqs_ug_l
            FROM read_csv({p(EEA / 'sostanze_eea.csv')}, header=true, all_varchar=true)
            UNION ALL BY NAME
            SELECT 'WQP:' || sostanza_nome AS codice, sostanza_nome AS nome, 'WQP' AS fonte
            FROM read_csv({p(WQP / 'sostanze_wqp.csv')}, header=true, all_varchar=true)
            WHERE sostanza_eea IS NULL
        ) TO {p(OUT / 'sostanze.parquet')} (FORMAT PARQUET)
    """)
    so = p(OUT / "sostanze.parquet")
    report["sostanze"] = {
        "totale": q(f"SELECT count(*) FROM {so}"),
        "per_fonte": dict(con.execute(f"SELECT fonte, count(*) FROM {so} GROUP BY 1 ORDER BY 1").fetchall()),
        "codici_duplicati": q(f"SELECT count(*) - count(DISTINCT codice) FROM {so}"),
    }

    # ------------------------------------------------------------------ misure singole
    print("3. Misure singole (alcuni minuti)")
    con.execute(f"""
        COPY (
            SELECT 'EEA:' || uid_eea AS uid, stazione, schema_id, sostanza AS sostanza_codice, data, anno,
                   valore_ug_l,
                   CASE WHEN sotto_loq THEN 'sotto_loq' ELSE 'quantificato' END AS esito_rilevamento,
                   CASE WHEN loq_ug_l < 0 THEN NULL ELSE loq_ug_l END             AS loq_ug_l,
                   coalesce(anomalo_eea, false)                                  AS anomalo
            FROM {p(EEA / 'misure_pesticidi.parquet')}
            UNION ALL BY NAME
            SELECT 'WQP:' || coalesce(attivita, '') || '|' || sostanza_nome || '|' || coalesce(frazione, '') AS uid,
                   stazione, 'WQP' AS schema_id,
                   coalesce(sostanza_eea, 'WQP:' || sostanza_nome) AS sostanza_codice, data, anno,
                   valore_ug_l,
                   CASE WHEN sotto_loq AND rilevato THEN 'rilevato_non_quantificato'
                        WHEN sotto_loq              THEN 'sotto_loq'
                        WHEN rilevato               THEN 'quantificato'
                        ELSE 'altro'
                   END AS esito_rilevamento,
                   CASE WHEN loq_ug_l < 0 THEN NULL ELSE loq_ug_l END AS loq_ug_l,
                   frazione
            FROM {p(WQP / 'misure_pesticidi.parquet')}
        ) TO {p(OUT / 'misure_singole.parquet')} (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    ms = p(OUT / "misure_singole.parquet")
    report["misure_singole"] = {
        "totale": q(f"SELECT count(*) FROM {ms}"),
        "per_fonte_ed_esito": {f"{a} {b}": n for a, b, n in con.execute(
            f"SELECT left(uid, 3), esito_rilevamento, count(*) FROM {ms} GROUP BY ALL ORDER BY ALL").fetchall()},
        "uid_duplicati": q(f"SELECT count(*) - count(DISTINCT uid) FROM {ms}"),
        "senza_stazione": q(f"""SELECT count(*) FROM {ms} m
                                ANTI JOIN {p(OUT / 'stazioni.parquet')} s USING (stazione, schema_id)"""),
        "senza_sostanza": q(f"""SELECT count(*) FROM {ms} m
                                ANTI JOIN {so} s ON s.codice = m.sostanza_codice"""),
    }

    # ------------------------------------------------------------------ medie annuali (solo EEA)
    print("4. Medie annuali")
    con.execute(f"""
        COPY (
            SELECT stazione, schema_id, sostanza AS sostanza_codice, anno, n_campioni, n_sotto_loq,
                   media_ug_l, media_sotto_loq, massimo_ug_l, massimo_sotto_loq,
                   CASE WHEN loq_ug_l < 0 THEN NULL ELSE loq_ug_l END AS loq_ug_l,
                   coalesce(anomalo_eea, false)                      AS anomalo
            FROM {p(EEA / 'medie_annuali_pesticidi.parquet')}
        ) TO {p(OUT / 'medie_annuali.parquet')} (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    ma = p(OUT / "medie_annuali.parquet")
    report["medie_annuali"] = {
        "totale": q(f"SELECT count(*) FROM {ma}"),
        # identificatore esterno: stazione + sostanza + anno deve essere univoco
        "identificatori_duplicati": q(f"""SELECT count(*) FROM (SELECT 1 FROM {ma}
                                          GROUP BY stazione, schema_id, sostanza_codice, anno HAVING count(*) > 1)"""),
    }

    (OUT / "report_integrazione.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    for f in (OUT / "_tmp_duckdb").glob("*"):
        f.unlink(missing_ok=True)


if __name__ == "__main__":
    main()