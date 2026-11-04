#!/usr/bin/env python3
"""
Pulizia del Water Quality Portal: misure di pesticidi nelle acque degli Stati Uniti,
1990-2025, da raw/wqp/ a processed/wqp/, con report di qualita'.
Richiede di aver eseguito prima scripts/05_waterbase_pesticidi.py (usa l'elenco EEA
delle sostanze in processed/waterbase/sostanze_eea.csv).

Scelte (da riportare nella documentazione):
  - sostanze: tutte quelle del gruppo WQP "Organics, Pesticide" (definizione statunitense);
    ognuna e' abbinata, quando possibile, al codice dell'elenco EEA (stesso nome normalizzato
    o sinonimo noto) per i confronti con l'Europa -> colonna sostanza_eea;
  - solo campioni d'acqua ambientale: esclusi pioggia, percolato, acqua potabile, reflui, acque interstiziali;
  - esclusi i campioni di controllo qualita' (repliche, bianchi), i risultati respinti,
    quelli non riportati o segnalati come contaminazione sistematica;
  - unita' convertite in ug/L (ng/L, pg/L, mg/L, ppb, ppm); escluse percentuali di recupero e unita' su peso;
  - "non rilevato" e "sotto il limite di quantificazione": MAI zero; si conserva il limite
    (colonna loq_ug_l) e il flag sotto_loq, come per Waterbase;
  - le agenzie scrivono "non rilevato" in modi diversi, tutti riconosciuti (correzione del 04/11/2026):
      * testo nel campo condizione ("Not Detected", ...);
      * valore come testo con "<" (es. Oregon: "<4.35"), che non e' un numero;
      * codice U (undetected) nel campo MeasureQualifierCode (es. U, UJ, J;U: Washington State Dept. of Agriculture)
        o all'inizio dei commenti ("**U**": Florida DEP), con il limite scritto come valore;
      * valore zero o negativo (es. -0.01 = "< 0,01": SRA, INSTOR, CEDEN);
    in tutti questi casi la misura e' sotto_loq, non e' rilevata, valore_ug_l e' vuoto e il limite e' in loq_ug_l;
    la colonna qualificatore conserva il codice originale;
  - copie identiche della stessa analisi (stesso campione, sostanza, frazione, esito, valore e limite): se ne
    tiene una sola (correzione del 04/11/2026, decisione D5 in docs/decisioni_aperte.md). Le analisi diverse dello
    stesso campione (altra frazione, repliche, altri metodi) restano: e' lo script 32 a contarle per campione;
  - righe CSV illeggibili: scartate e contate (non dovrebbero esserci).
  - correzioni del 05/11/2026:
      * categoria d'acqua: zone umide e acque di marea/estuari controllate per prime (prima "Wetland Riverine"
        finiva tra i fiumi e "Wetland ... Pond" tra i laghi, perche' vince il primo WHEN che corrisponde);
      * stazioni: DISTINCT ON con ORDER BY, cosi' ogni esecuzione sceglie la stessa riga (requisito 13);
      * valori vuoti (NULL) nella condizione: le righe senza valore, senza limite e senza condizione passavano
        come 'ok' (NOT di un confronto con NULL e' NULL, non vero) e 'rilevato' poteva restare NULL.
        Ora sono 'valore assente' e 'rilevato' e' sempre vero o falso.

Uso:   python scripts/09_wqp_pesticidi.py
Output: processed/wqp/misure_pesticidi.parquet, stazioni.parquet, sostanze_wqp.csv, report_pulizia.md/.json
"""
import json, sys, time, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT, RAW

import duckdb

SRC = RAW / "wqp"
ESTR = SRC / "estratti"
OUT = ROOT / "processed" / "wqp"
EEA = ROOT / "processed" / "waterbase" / "sostanze_eea.csv"
ANNI = (1990, 2025)
UNITA = {"ug/l": 1.0, "ppb": 1.0, "ng/l": 0.001, "ppt": 0.001, "pg/l": 1e-6, "mg/l": 1000.0, "ppm": 1000.0}
SOTTODIVISIONI_ESCLUSE = ["Wet Fall Material", "Dry Fall Material", "Leachate", "Finished Water", "Waste Water",
                          "Interstitial", "Stormwater", "Treated Water", "Septic Effluent", "Ocean Water"]
COND_SOTTO_LOQ = ["Not Detected", "*Non-detect", "Below Reporting Limit", "Below Detection Limit",
                  "Present Below Quantification Limit", "Detected Not Quantified"]
COND_RILEVATO_SENZA_VALORE = ["Present Below Quantification Limit", "Detected Not Quantified",
                              "Present Above Quantification Limit"]
COND_ESCLUSE = ["Not Reported", "Systematic Contamination"]
# sinonimi WQP -> nome nell'elenco EEA (nomi diversi per la stessa sostanza)
SINONIMI = {
    "Methyl bromide": "Bromomethane", "Ethylene dibromide": "1,2-dibromoethane",
    "p-Dichlorobenzene": "1,4-dichlorobenzene", "o-Dichlorobenzene": "1,2-dichlorobenzene",
    ".alpha.-Hexachlorocyclohexane": "Alpha-HCH", ".beta.-Hexachlorocyclohexane": "Beta-HCH",
    "Lindane": "Gamma-HCH (Lindane)", ".alpha.-Endosulfan": "Alpha-Endosulfan", ".beta.-Endosulfan": "Beta-Endosulfan",
    "2,4-D": "2,4-dichlorophenoxyacetic acid, 2-4 D", "Aminomethylphosphonic acid": "Aminomethylphosphonic acid (AMPA)",
    "2-Chloro-4-isopropylamino-6-amino-s-triazine": "Desethylatrazine",
    "2-Chloro-6-ethylamino-4-amino-s-triazine": "Desisopropylatrazine",
}


def estrai_tutti(sottocartella):
    """Estrae il CSV di ogni ZIP in raw/wqp/estratti/<sottocartella>/<nome zip>.csv (salta i gia' estratti)."""
    dest_dir = ESTR / sottocartella
    dest_dir.mkdir(parents=True, exist_ok=True)
    zips = sorted((SRC / sottocartella).glob("*.zip"))
    if not zips:
        sys.exit(f"Nessuno ZIP in {SRC / sottocartella}: scarica prima i dati del WQP.")
    for i, zp in enumerate(zips, 1):
        with zipfile.ZipFile(zp) as z:
            info = z.infolist()[0]
            dest = dest_dir / f"{zp.stem}.csv"
            if dest.exists() and dest.stat().st_size == info.file_size:
                continue
            tmp = dest.with_suffix(".parziale")
            with z.open(info) as src, open(tmp, "wb") as out:
                while chunk := src.read(1 << 24):
                    out.write(chunk)
            tmp.replace(dest)
        print(f"\r  {sottocartella}: {i}/{len(zips)}", end="")
    print()
    return dest_dir


def lista_sql(valori):
    return ", ".join("'" + v.replace("'", "''") + "'" for v in valori)


def q(con, sql):
    return con.execute(sql).fetchall()


def main():
    if not EEA.exists():
        sys.exit("Manca processed/waterbase/sostanze_eea.csv: esegui prima scripts/05_waterbase_pesticidi.py")
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    report = {"fonte": "Water Quality Portal (WQX 2.2)", "anni": list(ANNI)}

    print("1. Estrazione dei CSV")
    dir_ris = estrai_tutti("risultati")
    dir_sta = estrai_tutti("stazioni")

    db = OUT / "_lavoro.duckdb"
    db.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    con.execute(f"SET temp_directory='{(OUT / '_tmp_duckdb').as_posix()}'")
    con.execute("SET preserve_insertion_order=false")
    # tutti i file hanno le stesse colonne (stesso profilo WQP); le righe illeggibili finiscono in reject_errors
    leggi = lambda d: (f"read_csv('{d.as_posix()}/*.csv', header=true, delim=',', quote='\"', escape='\"', all_varchar=true, "
                       f"filename=true, ignore_errors=true, store_rejects=true)")

    print("2. Stazioni")
    con.execute(f"""
        CREATE TABLE stazioni AS
        SELECT DISTINCT ON (MonitoringLocationIdentifier)
               'US' AS paese, StateCode AS stato_fips, CountyCode AS contea_fips,
               MonitoringLocationIdentifier AS stazione, MonitoringLocationName AS nome,
               MonitoringLocationTypeName AS tipo_stazione,
               CASE  -- vince il primo WHEN che corrisponde: prima i tipi che contengono parole di altri tipi
                 WHEN MonitoringLocationTypeName ILIKE '%wetland%' THEN 'WE'
                 WHEN MonitoringLocationTypeName ILIKE '%tidal%'
                      OR MonitoringLocationTypeName ILIKE '%estuary%' THEN 'TW'
                 WHEN MonitoringLocationTypeName ILIKE '%well%' OR MonitoringLocationTypeName ILIKE '%spring%'
                      OR MonitoringLocationTypeName ILIKE 'subsurface%' OR MonitoringLocationTypeName ILIKE '%aquifer%' THEN 'GW'
                 WHEN MonitoringLocationTypeName ILIKE '%lake%' OR MonitoringLocationTypeName ILIKE '%reservoir%'
                      OR MonitoringLocationTypeName ILIKE '%pond%' OR MonitoringLocationTypeName ILIKE '%impoundment%' THEN 'LW'
                 WHEN MonitoringLocationTypeName ILIKE '%stream%' OR MonitoringLocationTypeName ILIKE '%river%'
                      OR MonitoringLocationTypeName ILIKE '%canal%' OR MonitoringLocationTypeName ILIKE '%ditch%'
                      OR MonitoringLocationTypeName ILIKE '%channel%' THEN 'RW'
                 WHEN MonitoringLocationTypeName ILIKE '%ocean%' OR MonitoringLocationTypeName ILIKE '%bay%' THEN 'CW'
                 ELSE 'altro'
               END AS categoria_acqua,
               HUCEightDigitCode AS bacino_huc8,
               TRY_CAST(LatitudeMeasure AS DOUBLE) AS lat, TRY_CAST(LongitudeMeasure AS DOUBLE) AS lon,
               HorizontalCoordinateReferenceSystemDatumName AS datum,
               TRY_CAST("HorizontalAccuracyMeasure/MeasureValue" AS DOUBLE) AS accuratezza,
               "HorizontalAccuracyMeasure/MeasureUnitCode" AS accuratezza_unita,
               OrganizationIdentifier AS organizzazione
        FROM {leggi(dir_sta)}
        WHERE MonitoringLocationIdentifier IS NOT NULL
        ORDER BY MonitoringLocationIdentifier, OrganizationIdentifier, LatitudeMeasure, LongitudeMeasure
    """)
    report["stazioni"] = dict(zip(["totale", "con_coordinate"], q(con,
        "SELECT count(*), count(*) FILTER (WHERE lat IS NOT NULL AND lon IS NOT NULL) FROM stazioni")[0]))
    report["stazioni"]["per_categoria"] = dict(q(con, "SELECT categoria_acqua, count(*) FROM stazioni GROUP BY 1 ORDER BY 2 DESC"))
    report["stazioni"]["datum"] = dict(q(con, "SELECT coalesce(datum,'(vuoto)'), count(*) FROM stazioni GROUP BY 1 ORDER BY 2 DESC"))

    print("3. Tabelle di supporto (unita', elenco EEA, sinonimi)")
    con.execute("CREATE TABLE unita(u VARCHAR, fattore DOUBLE)")
    con.executemany("INSERT INTO unita VALUES (?, ?)", list(UNITA.items()))
    con.execute(f"""CREATE TABLE eea AS SELECT codice, nome,
                    regexp_replace(lower(nome), '[^a-z0-9]', '', 'g') AS chiave
                    FROM read_csv('{EEA.as_posix()}', header=true, all_varchar=true)""")
    con.execute("CREATE TABLE sinonimi(wqp VARCHAR, eea VARCHAR)")
    con.executemany("INSERT INTO sinonimi VALUES (?, ?)", list(SINONIMI.items()))

    print("4. Misure (lettura di ~12 GB, alcuni minuti)")
    sotto = lista_sql(COND_SOTTO_LOQ)
    con.execute(f"""
        CREATE TABLE ris AS
        SELECT r.MonitoringLocationIdentifier AS stazione, r.OrganizationIdentifier AS organizzazione,
               r.ProviderName AS fornitore, r.ActivityMediaName AS media, r.ActivityMediaSubdivisionName AS tipo_acqua_campione,
               r.ActivityTypeCode AS tipo_attivita, r.CharacteristicName AS sostanza_nome,
               r.ResultSampleFractionText AS frazione, r.ResultStatusIdentifier AS stato_risultato,
               r.ResultValueTypeName AS tipo_valore, r.ResultDetectionConditionText AS condizione,
               r.MeasureQualifierCode AS qualificatore,
               coalesce(r.ResultCommentText LIKE '**U**%', false) AS commento_u,
               TRY_CAST(r.ActivityStartDate AS DATE) AS data,
               TRY_CAST(r.ResultMeasureValue AS DOUBLE) AS valore,
               r.ResultMeasureValue AS valore_testo,
               r."ResultMeasure/MeasureUnitCode" AS unita, uv.fattore AS f_valore,
               TRY_CAST(r."DetectionQuantitationLimitMeasure/MeasureValue" AS DOUBLE) AS limite,
               r.DetectionQuantitationLimitTypeName AS tipo_limite, ul.fattore AS f_limite,
               r.USGSPCode AS usgs_pcode, r.ActivityIdentifier AS attivita, r.filename AS file_origine
        FROM {leggi(dir_ris)} r
        LEFT JOIN unita uv ON lower(trim(r."ResultMeasure/MeasureUnitCode")) = uv.u
        LEFT JOIN unita ul ON lower(trim(r."DetectionQuantitationLimitMeasure/MeasureUnitCode")) = ul.u
    """)
    righe_lette = q(con, "SELECT count(*) FROM ris")[0][0]
    try:
        scartate_csv = q(con, "SELECT count(*) FROM reject_errors")[0][0]
    except duckdb.Error:
        scartate_csv = 0
    con.execute(f"""
        CREATE TABLE ris2 AS
        SELECT *, extract(year FROM data) AS anno,
               coalesce(condizione IN ({sotto}), false)
                 OR (valore IS NULL AND condizione IS NULL AND limite IS NOT NULL)
                 OR codice_u OR coalesce(valore <= 0, false) AS sotto_loq,
               coalesce(
                 ((valore > 0 AND coalesce(condizione, '') NOT IN ({sotto}))
                   OR coalesce(condizione IN ({lista_sql(COND_RILEVATO_SENZA_VALORE)}), false))
                   AND NOT codice_u,
                 false) AS rilevato,
               CASE
                 WHEN media IS DISTINCT FROM 'Water'                                    THEN 'matrice diversa da acqua'
                 WHEN tipo_acqua_campione IN ({lista_sql(SOTTODIVISIONI_ESCLUSE)})       THEN 'acqua non ambientale (pioggia, reflui, potabile...)'
                 WHEN tipo_attivita NOT ILIKE 'Sample%'                                 THEN 'campione di controllo qualita'
                 WHEN data IS NULL                                                      THEN 'data non valida'
                 WHEN extract(year FROM data) NOT BETWEEN {ANNI[0]} AND {ANNI[1]}       THEN 'fuori periodo'
                 WHEN stato_risultato = 'Rejected'                                      THEN 'risultato respinto'
                 WHEN condizione IN ({lista_sql(COND_ESCLUSE)})                          THEN 'non riportato o contaminazione'
                 WHEN valore IS NOT NULL AND f_valore IS NULL                           THEN 'unita di misura non convertibile'
                 WHEN valore IS NULL AND NOT (coalesce(condizione IN ({sotto}), false) OR limite IS NOT NULL
                      OR coalesce(condizione IN ({lista_sql(COND_RILEVATO_SENZA_VALORE)}), false))
                                                                                        THEN 'valore assente'
                 ELSE 'ok'
               END AS esito
        FROM (SELECT *,
                     regexp_matches(coalesce(qualificatore, ''), '(^|[;,])\\s*(U|UJ|ND|<)\\s*($|[;,])')
                       OR commento_u AS codice_u
              FROM ris)
    """)
    con.execute("DROP TABLE ris")
    report["misure"] = {"righe_lette": righe_lette, "righe_csv_illeggibili": scartate_csv,
                        "esiti": dict(q(con, "SELECT esito, count(*) FROM ris2 GROUP BY 1 ORDER BY 2 DESC"))}

    print("5. Abbinamento all'elenco EEA e scrittura")
    con.execute("""
        CREATE TABLE abbinamento AS
        SELECT DISTINCT r.sostanza_nome,
               coalesce(e1.codice, e2.codice) AS sostanza_eea,
               CASE WHEN e1.codice IS NOT NULL THEN 'stesso nome' WHEN e2.codice IS NOT NULL THEN 'sinonimo' END AS metodo
        FROM (SELECT DISTINCT sostanza_nome FROM ris2 WHERE esito = 'ok') r
        LEFT JOIN eea e1 ON e1.chiave = regexp_replace(lower(r.sostanza_nome), '[^a-z0-9]', '', 'g')
        LEFT JOIN sinonimi s ON s.wqp = r.sostanza_nome
        LEFT JOIN eea e2 ON e2.chiave = regexp_replace(lower(s.eea), '[^a-z0-9]', '', 'g')
    """)
    con.execute(f"""
        COPY (
          SELECT * FROM (
          SELECT 'US' AS paese, st.stato_fips, r.stazione, st.categoria_acqua, r.tipo_acqua_campione,
                 r.sostanza_nome, a.sostanza_eea, r.data, r.anno,
                 CASE WHEN r.valore > 0 AND NOT r.codice_u THEN r.valore * r.f_valore END AS valore_ug_l,
                 r.sotto_loq, r.rilevato,
                 coalesce(r.limite * r.f_limite,
                          CASE WHEN (r.codice_u OR r.valore < 0) AND r.valore <> 0 THEN abs(r.valore) * r.f_valore END)
                   AS loq_ug_l,
                 r.tipo_limite, r.qualificatore,
                 r.unita AS unita_originale, r.frazione, r.tipo_valore, r.stato_risultato,
                 r.fornitore, r.organizzazione, r.usgs_pcode,
                 st.lat IS NOT NULL AND st.lon IS NOT NULL AS stazione_con_coordinate,
                 r.attivita
          FROM ris2 r
          LEFT JOIN abbinamento a USING (sostanza_nome)
          LEFT JOIN stazioni st USING (stazione)
          WHERE r.esito = 'ok'
          )
          -- copie identiche della stessa analisi (stesso campione, sostanza, frazione, esito, valore e limite):
          -- se ne tiene una sola (decisione D5 in docs/decisioni_aperte.md)
          QUALIFY row_number() OVER (
              PARTITION BY stazione, attivita, sostanza_nome, frazione, valore_ug_l, loq_ug_l, sotto_loq, rilevato
              ORDER BY fornitore, unita_originale, tipo_valore, usgs_pcode) = 1
        ) TO '{(OUT / "misure_pesticidi.parquet").as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    m = f"read_parquet('{(OUT / 'misure_pesticidi.parquet').as_posix()}')"
    report["misure"]["duplicati_identici_rimossi"] = (
        report["misure"]["esiti"].get("ok", 0) - q(con, f"SELECT count(*) FROM {m}")[0][0])
    report["misure"]["non_rilevati_per_codifica"] = dict(zip(
        ["codice_U_qualificatore_o_commento", "valore_zero_o_negativo"],
        q(con, "SELECT count(*) FILTER (WHERE codice_u), count(*) FILTER (WHERE valore <= 0) FROM ris2 WHERE esito = 'ok'")[0]))
    r = q(con, f"""SELECT count(*), count(*) FILTER (WHERE sotto_loq), count(*) FILTER (WHERE rilevato),
                          count(*) FILTER (WHERE sostanza_eea IS NOT NULL), count(*) FILTER (WHERE NOT stazione_con_coordinate),
                          count(DISTINCT stazione), count(DISTINCT sostanza_nome), count(DISTINCT sostanza_eea),
                          count(DISTINCT stato_fips), min(anno), max(anno) FROM {m}""")[0]
    report["misure"]["finali"] = dict(zip(["misure", "sotto_loq", "rilevate", "abbinate_eea", "stazione_senza_coordinate",
                                           "stazioni", "sostanze_wqp", "sostanze_eea", "stati", "anno_min", "anno_max"], r))
    report["misure"]["per_fornitore"] = dict(q(con, f"SELECT fornitore, count(*) FROM {m} GROUP BY 1 ORDER BY 2 DESC"))
    report["misure"]["per_categoria_acqua"] = dict(q(con, f"SELECT coalesce(categoria_acqua,'(senza stazione)'), count(*) FROM {m} GROUP BY 1 ORDER BY 2 DESC"))
    report["misure"]["per_decennio"] = dict(q(con, f"SELECT (anno // 10 * 10)::VARCHAR || 's', count(*) FROM {m} GROUP BY 1 ORDER BY 1"))
    report["misure"]["unita_originali"] = dict(q(con, f"SELECT coalesce(unita_originale,'(nessuna: non rilevato)'), count(*) FROM {m} GROUP BY 1 ORDER BY 2 DESC LIMIT 12"))
    con.execute(f"""
        COPY (SELECT sostanza_nome, any_value(a.sostanza_eea) AS sostanza_eea,
                     any_value(a.metodo) AS metodo_abbinamento, count(*) AS misure,
                     count(*) FILTER (WHERE rilevato) AS rilevate
              FROM {m} JOIN abbinamento a USING (sostanza_nome) GROUP BY 1 ORDER BY misure DESC)
        TO '{(OUT / "sostanze_wqp.csv").as_posix()}' (HEADER, DELIMITER ',')
    """)
    con.execute(f"""COPY (SELECT * FROM stazioni WHERE stazione IN (SELECT DISTINCT stazione FROM {m}))
                    TO '{(OUT / "stazioni.parquet").as_posix()}' (FORMAT PARQUET)""")
    report["chiavi"] = analisi_chiavi(con, m, f"read_parquet('{(OUT / 'stazioni.parquet').as_posix()}')")
    report["durata_minuti"] = round((time.time() - t0) / 60, 1)
    (OUT / "report_pulizia.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    scrivi_md(report)
    con.close()
    db.unlink(missing_ok=True)
    print(f"Fatto in {report['durata_minuti']} minuti. Vedi processed/wqp/report_pulizia.md")


def analisi_chiavi(con, m, s):
    """Chiavi dei dati puliti: quali identificano una riga, e se sono davvero univoche (requisito 16)."""
    r = q(con, f"""SELECT count(*), count(DISTINCT (attivita, sostanza_nome)),
                          count(DISTINCT (attivita, sostanza_nome, frazione)) FROM {m}""")[0]
    rip = q(con, f"""SELECT count(*), coalesce(sum(n), 0) FROM (
                       SELECT count(*) AS n FROM {m} GROUP BY attivita, sostanza_nome HAVING count(*) > 1)""")[0]
    st = q(con, f"SELECT count(*), count(DISTINCT stazione) FROM {s}")[0]
    nomi = q(con, f"SELECT count(DISTINCT sostanza_nome), count(DISTINCT sostanza_nome) FILTER (WHERE sostanza_eea IS NOT NULL) FROM {m}")[0]
    return {
        "misure": {"righe": r[0], "combinazioni_campione_sostanza": r[1],
                   "combinazioni_campione_sostanza_frazione": r[2],
                   "combinazioni_campione_sostanza_ripetute": rip[0], "righe_in_combinazioni_ripetute": int(rip[1])},
        "stazioni": {"righe": st[0], "codici_distinti": st[1]},
        "sostanze": {"nomi_distinti": nomi[0], "nomi_abbinati_eea": nomi[1]},
    }


def sezione_chiavi(k):
    ms, st, so = k["misure"], k["stazioni"], k["sostanze"]
    return ["## Chiavi dei dati", "",
            "| Tabella | Chiave | Verifica |", "|---|---|---|",
            f"| Misure | Nessuna: il portale non dà un identificativo al risultato. La candidata naturale è "
            f"(campione `ActivityIdentifier`, sostanza `CharacteristicName`) | {fmt(ms['combinazioni_campione_sostanza'])} "
            f"combinazioni distinte su {fmt(ms['righe'])} righe: {fmt(ms['combinazioni_campione_sostanza_ripetute'])} si ripetono "
            f"({fmt(ms['righe_in_combinazioni_ripetute'])} righe, per esempio la stessa sostanza con metodi o frazioni diversi); "
            f"aggiungendo la frazione: {fmt(ms['combinazioni_campione_sostanza_frazione'])} |",
            f"| Stazioni | Semplice: `MonitoringLocationIdentifier` (prefisso dell'organizzazione + codice) | "
            f"{fmt(st['codici_distinti'])} codici distinti su {fmt(st['righe'])} righe |",
            "",
            "Le misure vivono solo delle loro chiavi esterne: campione, stazione, organizzazione e sostanza. La sostanza è "
            f"indicata per NOME, non per codice: {fmt(so['nomi_distinti'])} nomi, di cui {fmt(so['nomi_abbinati_eea'])} "
            "abbinati all'elenco EEA tramite `sostanze_wqp.csv` (stesso nome normalizzato o sinonimo). Nei caricamenti MongoDB "
            "le misure non entrano una per una: sono aggregate per stazione e anno, e la chiave di aggregazione diventa "
            "l'identità del documento.", "",
            f"Le righe in combinazioni ripetute sono il "
            f"{100 * ms['righe_in_combinazioni_ripetute'] / ms['righe']:.1f}".replace(".", ",") + "% del "
            "totale. Possono essere analisi diverse dello stesso campione (frazione disciolta e totale, metodi diversi) o "
            "righe duplicate dalla fonte. Le copie identiche vengono rimosse da questo script; le altre restano e nel "
            "caricamento in MongoDB (script 32) si conta per campione, non per riga (decisione D5 in `docs/decisioni_aperte.md`).", ""]


def fmt(n):
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else str(n)


def scrivi_md(r):
    ms, f = r["misure"], r["misure"]["finali"]
    righe = [f"# Report di pulizia – {r['fonte']}", "",
             f"Pesticidi (gruppo WQP 'Organics, Pesticide') in acque ambientali degli Stati Uniti, {r['anni'][0]}–{r['anni'][1]}.", "",
             "| Passo | Righe |", "|---|---|", f"| Righe lette | {fmt(ms['righe_lette'])} |",
             f"| Righe CSV illeggibili (scartate) | {fmt(ms['righe_csv_illeggibili'])} |"]
    righe += [f"| – {k} | {fmt(v)} |" for k, v in ms["esiti"].items()]
    if "duplicati_identici_rimossi" in ms:
        righe += [f"| – di cui copie identiche della stessa analisi, rimosse | {fmt(ms['duplicati_identici_rimossi'])} |"]
    righe += ["", f"Misure finali: **{fmt(f['misure'])}** da {fmt(f['stazioni'])} stazioni in {f['stati']} stati, "
              f"{fmt(f['sostanze_wqp'])} sostanze (di cui {f['sostanze_eea']} abbinate all'elenco EEA, "
              f"pari a {fmt(f['abbinate_eea'])} misure), anni {f['anno_min']}–{f['anno_max']}.",
              f"Sotto il limite di quantificazione: {fmt(f['sotto_loq'])}; con sostanza rilevata: {fmt(f['rilevate'])}; "
              f"da stazioni senza coordinate: {fmt(f['stazione_senza_coordinate'])}.",
              "Non rilevati riconosciuti dalla codifica: codice U nel qualificatore o nei commenti "
              f"{fmt(ms['non_rilevati_per_codifica']['codice_U_qualificatore_o_commento'])}, "
              f"valore zero o negativo {fmt(ms['non_rilevati_per_codifica']['valore_zero_o_negativo'])}.", "",
              "Per fornitore: " + ", ".join(f"{k} {fmt(v)}" for k, v in ms["per_fornitore"].items()) + ".",
              "Per categoria d'acqua (RW fiumi, LW laghi, GW falde, WE zone umide): "
              + ", ".join(f"{k} {fmt(v)}" for k, v in ms["per_categoria_acqua"].items()) + ".", "",
              f"Stazioni: {fmt(r['stazioni']['totale'])}, con coordinate {fmt(r['stazioni']['con_coordinate'])}. "
              "Datum delle coordinate: " + ", ".join(f"{k} {fmt(v)}" for k, v in r["stazioni"]["datum"].items()) + ".", ""]
    if "chiavi" in r:
        righe += sezione_chiavi(r["chiavi"])
    (OUT / "report_pulizia.md").write_text("\n".join(righe), encoding="utf-8")


if __name__ == "__main__":
    main()