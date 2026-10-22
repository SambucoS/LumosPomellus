#!/usr/bin/env python3
"""
Pulizia del Canadian Water Monitoring Program for Pesticides (CWMPP): misure di pesticidi
nelle acque del Canada (fase pilota apr 2022 - apr 2024 e programma 2024), da raw/cwmpp/
a processed/cwmpp/, con report di qualita'.
Richiede processed/waterbase/sostanze_eea.csv (scripts/05_waterbase_pesticidi.py).

Scelte:
  - sostanze: solo le variabili con un tipo di pesticida nel file VariableInfo (esclusi pH,
    conducibilita', temperatura...); abbinamento all'elenco EEA tramite numero CAS (esatto);
  - flag "<": sotto il limite di rilevabilita' del campione (SDL) -> sotto_loq, valore non usato,
    limite in loq_ug_l (MAI zero); flag "T": traccia, rilevata ma sotto il limite di
    quantificazione -> rilevato e sotto_loq, valore stimato conservato;
  - siti con posizione protetta (solo riquadro >= 5x5 km): centro del riquadro, posizione_approssimata = true;
  - fase pilota e programma 2024 si sovrappongono (mar-apr 2024): a parita' di sito, data-ora e
    variabile prevale il file 2024 (versione piu' recente);
  - il file pilota e' in Latin-1, quello 2024 in UTF-8: letti ciascuno con la sua codifica.

Uso:   python scripts/11_cwmpp_pesticidi.py
Output: processed/cwmpp/misure_pesticidi.parquet, stazioni.parquet, sostanze_cwmpp.csv, report_pulizia.md/.json
"""
import json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT, RAW

import duckdb

SRC = RAW / "cwmpp"
OUT = ROOT / "processed" / "cwmpp"
EEA = ROOT / "processed" / "waterbase" / "sostanze_eea.csv"
COLONNE = ["SITE_NO", "DATA_ORA", "FLAG", "VALORE", "SDL", "MDL", "VMV_CODE", "UNITA", "VARIABILE",
           "VARIABILE_FR", "STATO", "CAMPIONE"]
FILE_MISURE = [("Water-Qual-Eau_PMRA-ARLA_2024.csv", "utf-8", "2024", 1),
               ("Water-Qual-Eau_PMRA-ARLA_Pilot-Pilote.csv", "latin-1", "pilota", 2)]
UNITA = {"µg/l": 1.0, "ug/l": 1.0, "ng/l": 0.001, "mg/l": 1000.0}


def q(con, sql):
    return con.execute(sql).fetchall()


def leggi(nome, codifica):
    nomi = ", ".join(f"'{c}'" for c in COLONNE)
    return (f"read_csv('{(SRC / nome).as_posix()}', header=true, names=[{nomi}], all_varchar=true, "
            f"delim=',', quote='\"', encoding='{codifica}')")


def main():
    if not EEA.exists():
        sys.exit("Manca processed/waterbase/sostanze_eea.csv: esegui prima scripts/05_waterbase_pesticidi.py")
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    con = duckdb.connect()
    report = {"fonte": "Canadian Water Monitoring Program for Pesticides (Health Canada PMRA / ECCC)"}

    print("1. Sostanze e siti")
    con.execute(f"""CREATE TABLE var AS SELECT VMV_CODE, CAS_NO, VARIABLE, PESTICIDE_TYPE_PMRA
                    FROM read_csv('{(SRC / 'Water-Qual-Eau-VariableInfo_PMRA-ARLA.csv').as_posix()}', header=true, all_varchar=true)""")
    con.execute(f"CREATE TABLE eea AS SELECT codice FROM read_csv('{EEA.as_posix()}', header=true, all_varchar=true)")
    con.execute("CREATE TABLE unita(u VARCHAR, fattore DOUBLE)")
    con.executemany("INSERT INTO unita VALUES (?, ?)", list(UNITA.items()))
    con.execute(f"""
        CREATE TABLE stazioni AS
        SELECT 'CA' AS paese, PROV_TERR AS provincia, SITE_NO AS stazione, SITE_NAME_PMRA AS nome,
               SITE_TYPE AS tipo_stazione,
               CASE WHEN SITE_TYPE ILIKE 'River%' THEN 'RW' WHEN SITE_TYPE ILIKE 'Groundwater%' THEN 'GW'
                    WHEN SITE_TYPE ILIKE 'Wetland%' THEN 'WE' WHEN SITE_TYPE ILIKE 'Lake%' THEN 'LW' ELSE 'altro' END AS categoria_acqua,
               coalesce(TRY_CAST(LATITUDE AS DOUBLE),
                        (TRY_CAST(BOX_LATITUDE_X_MIN AS DOUBLE) + TRY_CAST(BOX_LATITUDE_X_MAX AS DOUBLE)) / 2) AS lat,
               coalesce(TRY_CAST(LONGITUDE AS DOUBLE),
                        (TRY_CAST(BOX_LONGITUDE_Y_MIN AS DOUBLE) + TRY_CAST(BOX_LONGITUDE_Y_MAX AS DOUBLE)) / 2) AS lon,
               TRY_CAST(LATITUDE AS DOUBLE) IS NULL AS posizione_approssimata,
               DATUM AS datum, PEARSEDA AS bacino_idrografico
        FROM read_csv('{(SRC / 'Water-Qual-Eau-Sites_PMRA-ARLA.csv').as_posix()}', header=true, all_varchar=true)
    """)
    report["stazioni"] = dict(zip(["totale", "con_coordinate", "posizione_approssimata"], q(con,
        "SELECT count(*), count(*) FILTER (WHERE lat IS NOT NULL), count(*) FILTER (WHERE posizione_approssimata) FROM stazioni")[0]))
    report["stazioni"]["per_categoria"] = dict(q(con, "SELECT categoria_acqua, count(*) FROM stazioni GROUP BY 1 ORDER BY 2 DESC"))

    print("2. Misure")
    parti = [f"SELECT *, '{etichetta}' AS file_origine, {priorita} AS priorita FROM {leggi(nome, cod)}"
             for nome, cod, etichetta, priorita in FILE_MISURE]
    con.execute("CREATE TABLE grezze AS " + " UNION ALL ".join(parti))
    report["misure"] = {"righe_lette": dict(q(con, "SELECT file_origine, count(*) FROM grezze GROUP BY 1"))}
    con.execute("""
        CREATE TABLE mis AS
        SELECT g.*, v.CAS_NO, v.PESTICIDE_TYPE_PMRA AS tipo_pesticida, u.fattore,
               TRY_CAST(left(g.DATA_ORA, 10) AS DATE) AS data,
               row_number() OVER (PARTITION BY g.SITE_NO, g.DATA_ORA, g.VMV_CODE ORDER BY g.priorita) AS ordine
        FROM grezze g
        LEFT JOIN var v USING (VMV_CODE)
        LEFT JOIN unita u ON lower(trim(g.UNITA)) = u.u
    """)
    con.execute("""
        CREATE TABLE mis2 AS
        SELECT *, CASE
            WHEN tipo_pesticida IS NULL                        THEN 'non pesticida (pH, conducibilita, ...)'
            WHEN ordine > 1                                    THEN 'duplicato tra fase pilota e 2024'
            WHEN data IS NULL                                  THEN 'data non valida'
            WHEN fattore IS NULL                               THEN 'unita di misura non convertibile'
            WHEN TRY_CAST(VALORE AS DOUBLE) IS NULL AND TRY_CAST(SDL AS DOUBLE) IS NULL THEN 'valore e limite assenti'
            ELSE 'ok' END AS esito
        FROM mis
    """)
    report["misure"]["esiti"] = dict(q(con, "SELECT esito, count(*) FROM mis2 GROUP BY 1 ORDER BY 2 DESC"))
    con.execute(f"""
        COPY (
          SELECT 'CA' AS paese, s.provincia, m.SITE_NO AS stazione, s.categoria_acqua,
                 m.VARIABILE AS sostanza_nome, m.CAS_NO AS cas,
                 CASE WHEN 'CAS_' || m.CAS_NO IN (SELECT codice FROM eea) THEN 'CAS_' || m.CAS_NO END AS sostanza_eea,
                 m.tipo_pesticida, m.data, year(m.data) AS anno,
                 CASE WHEN coalesce(m.FLAG, '') <> '<' THEN TRY_CAST(m.VALORE AS DOUBLE) * m.fattore END AS valore_ug_l,
                 coalesce(m.FLAG, '') IN ('<', 'T')       AS sotto_loq,
                 coalesce(m.FLAG, '') <> '<'              AS rilevato,
                 m.FLAG = 'T'                             AS traccia,
                 TRY_CAST(m.SDL AS DOUBLE) * m.fattore    AS loq_ug_l,
                 TRY_CAST(m.MDL AS DOUBLE) * m.fattore    AS mdl_ug_l,
                 m.STATO AS stato_risultato, m.CAMPIONE AS campione, m.file_origine,
                 s.lat IS NOT NULL                        AS stazione_con_coordinate,
                 coalesce(s.posizione_approssimata, false) AS posizione_approssimata
          FROM mis2 m LEFT JOIN stazioni s ON s.stazione = m.SITE_NO
          WHERE m.esito = 'ok'
        ) TO '{(OUT / "misure_pesticidi.parquet").as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    m = f"read_parquet('{(OUT / 'misure_pesticidi.parquet').as_posix()}')"
    r = q(con, f"""SELECT count(*), count(*) FILTER (WHERE sotto_loq), count(*) FILTER (WHERE rilevato),
                          count(*) FILTER (WHERE traccia), count(*) FILTER (WHERE sostanza_eea IS NOT NULL),
                          count(*) FILTER (WHERE posizione_approssimata), count(*) FILTER (WHERE NOT stazione_con_coordinate),
                          count(DISTINCT stazione), count(DISTINCT sostanza_nome), count(DISTINCT sostanza_eea),
                          min(data), max(data) FROM {m}""")[0]
    report["misure"]["finali"] = dict(zip(["misure", "sotto_loq", "rilevate", "tracce", "abbinate_eea",
                                           "da_posizione_approssimata", "stazione_senza_coordinate", "stazioni",
                                           "sostanze", "sostanze_eea", "data_min", "data_max"], r))
    report["misure"]["per_tipo_pesticida"] = dict(q(con, f"SELECT tipo_pesticida, count(*) FROM {m} GROUP BY 1 ORDER BY 2 DESC"))
    report["misure"]["per_categoria_acqua"] = dict(q(con, f"SELECT coalesce(categoria_acqua,'(senza sito)'), count(*) FROM {m} GROUP BY 1 ORDER BY 2 DESC"))
    report["misure"]["per_provincia"] = dict(q(con, f"SELECT coalesce(provincia,'(senza sito)'), count(*) FROM {m} GROUP BY 1 ORDER BY 2 DESC"))
    con.execute(f"""COPY (SELECT sostanza_nome, cas, any_value(sostanza_eea) AS sostanza_eea, any_value(tipo_pesticida) AS tipo,
                                 count(*) AS misure, count(*) FILTER (WHERE rilevato) AS rilevate
                          FROM {m} GROUP BY 1, 2 ORDER BY misure DESC)
                    TO '{(OUT / "sostanze_cwmpp.csv").as_posix()}' (HEADER, DELIMITER ',')""")
    con.execute(f"""COPY (SELECT * FROM stazioni WHERE stazione IN (SELECT DISTINCT stazione FROM {m}))
                    TO '{(OUT / "stazioni.parquet").as_posix()}' (FORMAT PARQUET)""")
    report["durata_minuti"] = round((time.time() - t0) / 60, 1)
    (OUT / "report_pulizia.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    scrivi_md(report)
    print(f"Fatto in {report['durata_minuti']} minuti. Vedi processed/cwmpp/report_pulizia.md")


def fmt(n):
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else str(n)


def scrivi_md(r):
    ms, f = r["misure"], r["misure"]["finali"]
    righe = [f"# Report di pulizia – {r['fonte']}", "", "| Passo | Righe |", "|---|---|"]
    righe += [f"| Righe lette ({k}) | {fmt(v)} |" for k, v in ms["righe_lette"].items()]
    righe += [f"| – {k} | {fmt(v)} |" for k, v in ms["esiti"].items()]
    righe += ["", f"Misure finali: **{fmt(f['misure'])}** da {f['stazioni']} siti, {f['sostanze']} sostanze "
              f"(di cui {f['sostanze_eea']} nell'elenco EEA, pari a {fmt(f['abbinate_eea'])} misure), dal {f['data_min']} al {f['data_max']}.",
              f"Sotto il limite: {fmt(f['sotto_loq'])}; rilevate: {fmt(f['rilevate'])} (di cui tracce: {fmt(f['tracce'])}); "
              f"da siti con posizione protetta (centro del riquadro): {fmt(f['da_posizione_approssimata'])}; "
              f"da siti senza coordinate: {fmt(f['stazione_senza_coordinate'])}.", "",
              "Per tipo: " + ", ".join(f"{k} {fmt(v)}" for k, v in ms["per_tipo_pesticida"].items()) + ".",
              "Per categoria d'acqua: " + ", ".join(f"{k} {fmt(v)}" for k, v in ms["per_categoria_acqua"].items()) + ".",
              "Per provincia: " + ", ".join(f"{k} {fmt(v)}" for k, v in ms["per_provincia"].items()) + ".", "",
              f"Siti: {r['stazioni']['totale']}, con coordinate {r['stazioni']['con_coordinate']}, "
              f"di cui con posizione approssimata (riquadro) {r['stazioni']['posizione_approssimata']}.", ""]
    (OUT / "report_pulizia.md").write_text("\n".join(righe), encoding="utf-8")


if __name__ == "__main__":
    main()
