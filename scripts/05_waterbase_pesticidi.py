#!/usr/bin/env python3
"""
Pulizia di EEA Waterbase: estrae le misure di PESTICIDI nelle acque (1990-2025)
da raw/waterbase/ e le salva in processed/waterbase/ con un report di qualita'.

Definizione di "pesticida": le 302 sostanze dell'allegato 4 della metodologia EEA
dell'indicatore "Pesticides in rivers, lakes and groundwater" (25/10/2025),
identificate con lo stesso codice (CAS_... / EEA_...) usato in Waterbase.

Passi:
  1. estrae i CSV dagli ZIP in raw/waterbase/estratti/ (copie identiche, ~31 GB;
     il file delle misure e' compresso in Deflate64, letto con la libreria inflate64)
  2. sostanze  -> processed/waterbase/sostanze_eea.csv
  3. stazioni  -> processed/waterbase/stazioni.parquet   (solo siti con coordinate)
  4. misure singole (DisaggregatedData) -> processed/waterbase/misure_pesticidi.parquet
  5. medie annuali (AggregatedData)     -> processed/waterbase/medie_annuali_pesticidi.parquet
  6. report -> processed/waterbase/report_pulizia.md (+ .json)

Regole (allineate alla metodologia EEA dell'indicatore):
  - solo matrice acqua (W); anni 1990-2025; unita' convertite in ug/L (mg/L, ng/L);
  - valori mancanti (resultObservationStatus L, M, N, O, W, X) esclusi;
  - valori sotto il limite di quantificazione (LOQ): conservati con il flag, MAI come zero;
  - valori anomali segnalati dall'EEA (QC_OUTLIER_STDEV*, QC_OUTLIER_LIMIT_MAX, QC_UOM_ERROR):
    conservati ma marcati (colonna anomalo_eea), da escludere nelle medie;
  - stazioni senza coordinate: misure conservate ma marcate (non collocabili nelle celle).
Nessun file in raw/ viene modificato.

Uso (dalla cartella del progetto):
  pip install -r requirements.txt
  python scripts/05_waterbase_pesticidi.py
Durata indicativa: 15-40 minuti (il file delle misure estratto pesa ~28 GB).
"""
import json, struct, sys, time, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT, RAW

import duckdb
import pandas as pd

SRC = RAW / "waterbase"
ESTR = SRC / "estratti"
OUT = ROOT / "processed" / "waterbase"
ANNI = (1990, 2025)
STATI_MANCANTI = ("L", "M", "N", "O", "W", "X")
QC_ANOMALO = ("QC_OUTLIER_STDEV", "QC_OUTLIER_LIMIT_MAX", "QC_UOM_ERROR")
UNITA = {"ug/L": 1.0, "µg/L": 1.0, "mg/L": 1000.0, "ng/L": 0.001}


# ---------------------------------------------------------------- 1. estrazione
def estrai(zip_path):
    """Estrae l'unico CSV contenuto nello ZIP; salta se gia' estratto con la dimensione giusta."""
    with zipfile.ZipFile(zip_path) as z:
        info = z.infolist()[0]
        dest = ESTR / info.filename
        if dest.exists() and dest.stat().st_size == info.file_size:
            print(f"  gia' estratto: {dest.name}")
            return dest
        ESTR.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".parziale")
        t0 = time.time()
        print(f"  estraggo {info.filename} ({info.file_size / 1e9:.1f} GB)")
        if info.compress_type == zipfile.ZIP_DEFLATED or info.compress_type == zipfile.ZIP_STORED:
            with z.open(info) as src, open(tmp, "wb") as out:
                while chunk := src.read(1 << 24):
                    out.write(chunk)
        elif info.compress_type == 9:                      # Deflate64: zipfile non lo supporta
            import inflate64
            with open(zip_path, "rb") as f, open(tmp, "wb") as out:
                f.seek(info.header_offset)
                h = struct.unpack("<IHHHHHIIIHH", f.read(30))
                f.seek(h[9] + h[10], 1)                    # salta nome file e campo extra
                restanti, scritti, inf = info.compress_size, 0, inflate64.Inflater()
                while restanti > 0:
                    blocco = f.read(min(1 << 24, restanti))
                    restanti -= len(blocco)
                    dati = inf.inflate(blocco)
                    out.write(dati)
                    scritti += len(dati)
                    print(f"\r    {scritti / 1e9:6.2f} / {info.file_size / 1e9:.2f} GB", end="")
                print()
        else:
            sys.exit(f"Compressione {info.compress_type} non gestita in {zip_path.name}")
        if tmp.stat().st_size != info.file_size:
            sys.exit(f"Estrazione incompleta di {info.filename}: riprova.")
        tmp.replace(dest)
        print(f"  fatto in {time.time() - t0:.0f} s")
        return dest


# ---------------------------------------------------------------- utilita'
def q(con, sql):
    return con.execute(sql).fetchall()


def leggi(path):
    return f"read_csv('{Path(path).as_posix()}', header=true, all_varchar=true, quote='\"', escape='\"')"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"fonte": "EEA Waterbase - Water Quality ICM, 2026", "anni": list(ANNI)}
    t_inizio = time.time()

    print("1. Estrazione dei CSV")
    csv_dis = estrai(SRC / "WISE6_DisaggregatedData-csv.zip")
    csv_agg = estrai(SRC / "WISE6_AggregatedData-csv.zip")
    csv_sta = estrai(SRC / "WISE6_SpatialObjects_DerivedData-csv.zip")

    print("2. Elenco delle sostanze (allegato 4 EEA)")
    a = pd.read_excel(SRC / "EEA_annexes_methodology_pesticides_indicator.xlsx", sheet_name="Annex4")
    sost = pd.DataFrame({
        "codice": a["CAS"].astype(str).str.strip(),
        "nome": a["Label"],
        "uso": a["Usage"],
        "approvata_ue": a["approval"].map({"a.": True, "n.a.": False}),
        "approvata_fino_a": a["approved till"],
        "aa_eqs_ug_l": pd.to_numeric(a["AA-EQS [µg/l]"], errors="coerce"),
        "mac_eqs_ug_l": pd.to_numeric(a["MAC-EQS [µg/l]"], errors="coerce"),
    })
    sost["insetticida"] = sost["uso"].fillna("").str.contains("Insecticide")
    sost.to_csv(OUT / "sostanze_eea.csv", index=False, encoding="utf-8")
    report["sostanze"] = {"totale": len(sost), "insetticidi": int(sost.insetticida.sum()),
                          "per_uso": sost["uso"].value_counts().to_dict()}

    db_lavoro = OUT / "_lavoro.duckdb"            # database su disco: i dati intermedi non devono stare in RAM
    if db_lavoro.exists():
        db_lavoro.unlink()
    con = duckdb.connect(str(db_lavoro))
    tmpdir = OUT / "_tmp_duckdb"
    con.execute(f"SET temp_directory='{tmpdir.as_posix()}'")
    con.execute("SET preserve_insertion_order=false")
    con.register("sostanze_df", sost)
    con.execute("CREATE TABLE sostanze AS SELECT * FROM sostanze_df")
    con.execute("CREATE TABLE unita(uom VARCHAR, fattore DOUBLE)")
    con.executemany("INSERT INTO unita VALUES (?, ?)", list(UNITA.items()))
    anomalo = " OR ".join(f"metadata_statements LIKE '%{c}%'" for c in QC_ANOMALO)
    mancanti = ", ".join(f"'{s}'" for s in STATI_MANCANTI)

    print("3. Stazioni")
    con.execute(f"""
        CREATE TABLE stazioni AS
        SELECT DISTINCT ON (monitoringSiteIdentifier, monitoringSiteIdentifierScheme)
               countryCode AS paese, monitoringSiteIdentifier AS stazione,
               monitoringSiteIdentifierScheme AS schema_id, monitoringSiteName AS nome,
               waterBodyIdentifier AS corpo_idrico, waterBodyName AS nome_corpo_idrico,
               specialisedZoneType AS tipo_corpo_idrico, rbdName AS distretto_idrografico,
               TRY_CAST(lat AS DOUBLE) AS lat, TRY_CAST(lon AS DOUBLE) AS lon,
               confidentialityStatus AS riservatezza
        FROM {leggi(csv_sta)}
        WHERE monitoringSiteIdentifier IS NOT NULL
    """)
    tot_sta, con_coord = q(con, "SELECT count(*), count(*) FILTER (WHERE lat IS NOT NULL AND lon IS NOT NULL) FROM stazioni")[0]
    report["stazioni"] = {"totale": tot_sta, "con_coordinate": con_coord}

    print("4. Misure singole: conteggio iniziale (lettura completa del file, alcuni minuti)")
    tot, pest = q(con, f"""SELECT count(*), count(*) FILTER (WHERE observedPropertyDeterminandCode IN (SELECT codice FROM sostanze))
                           FROM {leggi(csv_dis)}""")[0]
    print(f"   righe totali {tot:,}  di cui pesticidi {pest:,}")
    print("   estrazione delle righe di pesticidi (seconda lettura)")
    con.execute(f"""
        CREATE TABLE dis_pest AS
        SELECT countryCode, monitoringSiteIdentifier, monitoringSiteIdentifierScheme, parameterWaterBodyCategory,
               observedPropertyDeterminandCode, procedureAnalysedMatrix, resultUom, phenomenonTimeSamplingDate,
               resultObservedValue, resultQualityObservedValueBelowLOQ, procedureLOQValue,
               resultObservationStatus, metadata_statements, UID
        FROM {leggi(csv_dis)}
        WHERE observedPropertyDeterminandCode IN (SELECT codice FROM sostanze)
    """)
    con.execute(f"""
        CREATE TABLE dis AS
        SELECT d.*,
               TRY_STRPTIME(phenomenonTimeSamplingDate, '%Y%m%d')::DATE AS data,
               TRY_CAST(left(phenomenonTimeSamplingDate, 4) AS INT)     AS anno,
               u.fattore,
               CASE
                 WHEN procedureAnalysedMatrix IS DISTINCT FROM 'W'                    THEN 'matrice diversa da acqua'
                 WHEN TRY_CAST(left(phenomenonTimeSamplingDate, 4) AS INT) IS NULL    THEN 'data non valida'
                 WHEN TRY_CAST(left(phenomenonTimeSamplingDate, 4) AS INT) NOT BETWEEN {ANNI[0]} AND {ANNI[1]} THEN 'fuori periodo'
                 WHEN resultObservationStatus IN ({mancanti})                         THEN 'valore mancante (stato osservazione)'
                 WHEN u.fattore IS NULL                                               THEN 'unita di misura non convertibile'
                 WHEN TRY_CAST(resultObservedValue AS DOUBLE) IS NULL
                      AND coalesce(resultQualityObservedValueBelowLOQ, '0') <> '1'     THEN 'valore assente'
                 ELSE 'ok'
               END AS esito
        FROM dis_pest d LEFT JOIN unita u ON d.resultUom = u.uom
    """)
    report["misure_singole"] = {
        "righe_totali_file": tot, "righe_pesticidi": pest,
        "esiti": dict(q(con, "SELECT esito, count(*) FROM dis GROUP BY 1 ORDER BY 2 DESC")),
    }
    con.execute(f"""
        COPY (
          SELECT d.countryCode AS paese, d.monitoringSiteIdentifier AS stazione,
                 d.monitoringSiteIdentifierScheme AS schema_id,
                 d.parameterWaterBodyCategory AS categoria_acqua,
                 d.observedPropertyDeterminandCode AS sostanza, d.data, d.anno,
                 TRY_CAST(d.resultObservedValue AS DOUBLE) * d.fattore AS valore_ug_l,
                 d.resultQualityObservedValueBelowLOQ = '1'           AS sotto_loq,
                 TRY_CAST(d.procedureLOQValue AS DOUBLE) * d.fattore  AS loq_ug_l,
                 d.resultUom AS unita_originale,
                 ({anomalo.replace('metadata_statements', 'd.metadata_statements')}) AS anomalo_eea,
                 d.metadata_statements AS controlli_eea,
                 s.lat IS NOT NULL AND s.lon IS NOT NULL AS stazione_con_coordinate,
                 d.UID AS uid_eea
          FROM dis d
          LEFT JOIN stazioni s ON s.stazione = d.monitoringSiteIdentifier AND s.schema_id = d.monitoringSiteIdentifierScheme
          WHERE d.esito = 'ok'
        ) TO '{(OUT / "misure_pesticidi.parquet").as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    m = f"read_parquet('{(OUT / 'misure_pesticidi.parquet').as_posix()}')"
    r = q(con, f"""SELECT count(*), count(*) FILTER (WHERE sotto_loq), count(*) FILTER (WHERE anomalo_eea),
                          count(*) FILTER (WHERE NOT stazione_con_coordinate), count(DISTINCT stazione),
                          count(DISTINCT sostanza), count(DISTINCT paese), min(anno), max(anno) FROM {m}""")[0]
    report["misure_singole"]["finali"] = dict(zip(
        ["misure", "sotto_loq", "anomale_eea", "stazione_senza_coordinate", "stazioni", "sostanze", "paesi",
         "anno_min", "anno_max"], r))
    report["misure_singole"]["per_categoria_acqua"] = dict(q(con, f"SELECT categoria_acqua, count(*) FROM {m} GROUP BY 1 ORDER BY 2 DESC"))
    report["misure_singole"]["per_paese"] = dict(q(con, f"SELECT paese, count(*) FROM {m} GROUP BY 1 ORDER BY 2 DESC"))
    report["misure_singole"]["per_decennio"] = dict(q(con, f"SELECT (anno // 10 * 10)::VARCHAR || 's', count(*) FROM {m} GROUP BY 1 ORDER BY 1"))
    con.execute("DROP TABLE dis_pest; DROP TABLE dis")

    print("5. Medie annuali (AggregatedData)")
    con.execute(f"""
        CREATE TABLE agg AS
        SELECT a.*, TRY_CAST(phenomenonTimeReferenceYear AS INT) AS anno, u.fattore,
               CASE
                 WHEN procedureAnalysedMatrix IS DISTINCT FROM 'W'                         THEN 'matrice diversa da acqua'
                 WHEN TRY_CAST(phenomenonTimeReferenceYear AS INT) IS NULL                 THEN 'anno non valido'
                 WHEN TRY_CAST(phenomenonTimeReferenceYear AS INT) NOT BETWEEN {ANNI[0]} AND {ANNI[1]} THEN 'fuori periodo'
                 WHEN resultObservationStatus IN ({mancanti})                              THEN 'valore mancante (stato osservazione)'
                 WHEN u.fattore IS NULL                                                    THEN 'unita di misura non convertibile'
                 WHEN TRY_CAST(resultMeanValue AS DOUBLE) IS NULL
                      AND TRY_CAST(resultMaximumValue AS DOUBLE) IS NULL                   THEN 'valore assente'
                 ELSE 'ok'
               END AS esito
        FROM {leggi(csv_agg)} a LEFT JOIN unita u ON a.resultUom = u.uom
        WHERE observedPropertyDeterminandCode IN (SELECT codice FROM sostanze)
    """)
    tot_agg = q(con, f"SELECT count(*) FROM {leggi(csv_agg)}")[0][0]
    report["medie_annuali"] = {"righe_totali_file": tot_agg,
                               "esiti_righe_pesticidi": dict(q(con, "SELECT esito, count(*) FROM agg GROUP BY 1 ORDER BY 2 DESC"))}
    con.execute(f"""
        COPY (
          SELECT a.countryCode AS paese, a.monitoringSiteIdentifier AS stazione,
                 a.monitoringSiteIdentifierScheme AS schema_id, a.parameterWaterBodyCategory AS categoria_acqua,
                 a.observedPropertyDeterminandCode AS sostanza, a.anno,
                 TRY_CAST(a.resultNumberOfSamples AS INT)               AS n_campioni,
                 TRY_CAST(a.resultQualityNumberOfSamplesBelowLOQ AS INT) AS n_sotto_loq,
                 TRY_CAST(a.resultMeanValue AS DOUBLE) * a.fattore      AS media_ug_l,
                 a.resultQualityMeanBelowLOQ = '1'                      AS media_sotto_loq,
                 TRY_CAST(a.resultMaximumValue AS DOUBLE) * a.fattore   AS massimo_ug_l,
                 a.resultQualityMaximumBelowLOQ = '1'                   AS massimo_sotto_loq,
                 TRY_CAST(a.procedureLOQValue AS DOUBLE) * a.fattore    AS loq_ug_l,
                 ({anomalo.replace('metadata_statements', 'a.metadata_statements')}) AS anomalo_eea,
                 a.metadata_statements AS controlli_eea,
                 s.lat IS NOT NULL AND s.lon IS NOT NULL AS stazione_con_coordinate,
                 a.UID AS uid_eea
          FROM agg a
          LEFT JOIN stazioni s ON s.stazione = a.monitoringSiteIdentifier AND s.schema_id = a.monitoringSiteIdentifierScheme
          WHERE a.esito = 'ok'
        ) TO '{(OUT / "medie_annuali_pesticidi.parquet").as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    g = f"read_parquet('{(OUT / 'medie_annuali_pesticidi.parquet').as_posix()}')"
    r = q(con, f"SELECT count(*), coalesce(sum(n_campioni),0), count(DISTINCT stazione), count(DISTINCT paese) FROM {g}")[0]
    report["medie_annuali"]["finali"] = dict(zip(["righe", "campioni_rappresentati", "stazioni", "paesi"], r))
    report["medie_annuali"]["per_paese"] = dict(q(con, f"SELECT paese, count(*) FROM {g} GROUP BY 1 ORDER BY 2 DESC"))
    # sovrapposizione attesa nulla secondo l'EEA: si verifica (stessa stazione, sostanza, anno)
    report["sovrapposizione_singole_medie"] = q(con, f"""
        SELECT count(*) FROM (SELECT DISTINCT stazione, sostanza, anno FROM {g}) a
        JOIN (SELECT DISTINCT stazione, sostanza, anno FROM {m}) b USING (stazione, sostanza, anno)""")[0][0]

    print("6. Stazioni usate e report")
    con.execute(f"""
        COPY (SELECT * FROM stazioni WHERE stazione IN (SELECT stazione FROM {m} UNION SELECT stazione FROM {g}))
        TO '{(OUT / "stazioni.parquet").as_posix()}' (FORMAT PARQUET)
    """)
    report["stazioni"]["usate_nei_pesticidi"] = q(con, f"SELECT count(*) FROM read_parquet('{(OUT / 'stazioni.parquet').as_posix()}')")[0][0]
    report["chiavi"] = analisi_chiavi(con, m, g, f"read_parquet('{(OUT / 'stazioni.parquet').as_posix()}')")
    report["durata_minuti"] = round((time.time() - t_inizio) / 60, 1)
    (OUT / "report_pulizia.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    scrivi_report_md(report)
    con.close()
    db_lavoro.unlink(missing_ok=True)
    for f in tmpdir.glob("*"):
        try: f.unlink()
        except OSError: pass
    print(f"Fatto in {report['durata_minuti']} minuti. Vedi processed/waterbase/report_pulizia.md")


def analisi_chiavi(con, m, g, s):
    """Chiavi dei dati puliti: quali identificano una riga, e se sono davvero univoche (requisito 16)."""
    r = q(con, f"SELECT count(*), count(DISTINCT uid_eea) FROM {m}")[0]
    rip = q(con, f"""SELECT count(*), coalesce(sum(n), 0) FROM (
                       SELECT count(*) AS n FROM {m} GROUP BY stazione, schema_id, sostanza, data HAVING count(*) > 1)""")[0]
    rg = q(con, f"SELECT count(*), count(DISTINCT (stazione, schema_id, sostanza, anno)) FROM {g}")[0]
    st = q(con, f"SELECT count(*), count(DISTINCT stazione), count(DISTINCT (stazione, schema_id)) FROM {s}")[0]
    due = q(con, f"SELECT count(*) FROM (SELECT stazione FROM {s} GROUP BY 1 HAVING count(DISTINCT schema_id) > 1)")[0][0]
    due_mis = q(con, f"SELECT count(*) FROM (SELECT stazione FROM {m} GROUP BY 1 HAVING count(DISTINCT schema_id) > 1)")[0][0]
    return {
        "misure_singole": {"righe": r[0], "uid_eea_distinti": r[1],
                           "combinazioni_stazione_schema_sostanza_data_ripetute": rip[0],
                           "righe_in_combinazioni_ripetute": int(rip[1])},
        "medie_annuali": {"righe": rg[0], "combinazioni_stazione_schema_sostanza_anno": rg[1]},
        "stazioni": {"righe": st[0], "codici_distinti": st[1], "coppie_codice_schema": st[2],
                     "codici_in_due_schemi": due, "codici_con_misure_in_due_schemi": due_mis},
    }


def sezione_chiavi(k):
    ms, ma, st = k["misure_singole"], k["medie_annuali"], k["stazioni"]
    return ["## Chiavi dei dati", "",
            "| Tabella | Chiave | Verifica |", "|---|---|---|",
            f"| Misure singole | Nessuna chiave naturale; chiave artificiale dell'EEA `uid_eea` | "
            f"{fmt(ms['uid_eea_distinti'])} valori distinti su {fmt(ms['righe'])} righe. La combinazione naturale "
            f"(stazione, schema, sostanza, data) si ripete in {fmt(ms['combinazioni_stazione_schema_sostanza_data_ripetute'])} casi "
            f"({fmt(ms['righe_in_combinazioni_ripetute'])} righe), per esempio più campioni nello stesso giorno, a profondità o con procedure diverse |",
            f"| Medie annuali | Composta: (stazione, schema, sostanza, anno) | "
            f"{fmt(ma['combinazioni_stazione_schema_sostanza_anno'])} combinazioni distinte su {fmt(ma['righe'])} righe "
            "(le medie annuali non sono caricate in MongoDB) |",
            f"| Stazioni | Composta: (codice, schema di codifica) | {fmt(st['coppie_codice_schema'])} coppie su {fmt(st['righe'])} righe, "
            f"ma {fmt(st['codici_distinti'])} codici: {fmt(st['codici_in_due_schemi'])} codici compaiono in entrambi gli schemi "
            f"(euMonitoringSiteCode, eionetMonitoringSiteCode), {fmt(st['codici_con_misure_in_due_schemi'])} con misure in entrambi |",
            "",
            "Chiavi esterne: le misure rimandano alla stazione con (codice, schema) e alla sostanza con il codice EEA "
            "(`CAS_…`), che coincide esattamente con l'elenco delle sostanze. Le stazioni con misure in entrambi gli schemi "
            "sono la stessa stazione (stessa posizione, anni di misura che non si sovrappongono): in MongoDB diventano un "
            "solo documento con chiave = codice (vedi `docs/diario_mongodb.md`).", ""]


def fmt(n):
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else str(n)


def scrivi_report_md(r):
    ms, ma = r["misure_singole"], r["medie_annuali"]
    righe = [f"# Report di pulizia – {r['fonte']}", "",
             f"Perimetro: pesticidi dell'allegato 4 EEA ({r['sostanze']['totale']} sostanze, di cui "
             f"{r['sostanze']['insetticidi']} insetticidi), matrice acqua, anni {r['anni'][0]}–{r['anni'][1]}.", "",
             "## Misure singole (DisaggregatedData)", "",
             "| Passo | Righe |", "|---|---|",
             f"| Righe nel file | {fmt(ms['righe_totali_file'])} |",
             f"| Righe di pesticidi | {fmt(ms['righe_pesticidi'])} |"]
    righe += [f"| – {k} | {fmt(v)} |" for k, v in ms["esiti"].items()]
    f = ms["finali"]
    righe += ["", f"Misure finali: **{fmt(f['misure'])}** da {fmt(f['stazioni'])} stazioni in {f['paesi']} paesi, "
              f"{f['sostanze']} sostanze, anni {f['anno_min']}–{f['anno_max']}.",
              f"Sotto il limite di quantificazione: {fmt(f['sotto_loq'])}; segnalate come anomale dall'EEA: "
              f"{fmt(f['anomale_eea'])}; da stazioni senza coordinate: {fmt(f['stazione_senza_coordinate'])}.", "",
              "## Medie annuali (AggregatedData)", "", "| Passo | Righe |", "|---|---|",
              f"| Righe nel file | {fmt(ma['righe_totali_file'])} |"]
    righe += [f"| – {k} | {fmt(v)} |" for k, v in ma["esiti_righe_pesticidi"].items()]
    g = ma["finali"]
    righe += ["", f"Medie annuali finali: **{fmt(g['righe'])}** (rappresentano {fmt(g['campioni_rappresentati'])} campioni) "
              f"da {fmt(g['stazioni'])} stazioni in {g['paesi']} paesi.",
              f"Combinazioni stazione–sostanza–anno presenti in entrambe le tabelle: {fmt(r['sovrapposizione_singole_medie'])} "
              "(l'EEA dichiara che le tabelle non si sovrappongono; in caso contrario prevalgono le misure singole).", "",
              "## Stazioni", "",
              f"Stazioni nel file: {fmt(r['stazioni']['totale'])}; con coordinate: {fmt(r['stazioni']['con_coordinate'])}; "
              f"usate dai dati sui pesticidi: {fmt(r['stazioni']['usate_nei_pesticidi'])}.", ""]
    if "chiavi" in r:
        righe += sezione_chiavi(r["chiavi"])
    (OUT / "report_pulizia.md").write_text("\n".join(righe), encoding="utf-8")


if __name__ == "__main__":
    main()
