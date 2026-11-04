#!/usr/bin/env python3
"""
Pulizia unica delle lucciole (fase F2): GBIF (Lampyridae) e Firefly Watch, da raw/ a processed/lucciole/.
Una riga per record, con le due fonti nella stessa tabella; i campi propri di Firefly Watch sono vuoti per GBIF.

Principio: nessun record nel perimetro viene cancellato. I casi dubbi restano, con un motivo nell'elenco
`problemi`, e si escludono nelle analisi con un filtro (come per le stazioni in MongoDB).

Scelte (decisioni D13-D16 in docs/decisioni_aperte.md):
  - perimetro (D3, D4, D13):
      * USA = codice paese US, 48 stati contigui e DC (Alaska e Hawaii fuori, anche se riconosciute solo dalle coordinate);
      * Europa = continente EUROPE di GBIF, esclusi Russia, Ucraina, Bielorussia e Georgia (fuori dalla rete
        europea di monitoraggio delle acque e coperte solo in parte). Il Regno Unito resta: per le sue celle i
        pesticidi misurati sono una variabile mancante;
      * il resto del mondo (Canada compreso, D3) non entra nel file; e' contato nel report;
  - coordinate: quelle interpretate da GBIF (decimalLatitude/decimalLongitude). incertezza_alta = incertezza
    oltre 10 km (D15): il record si usa nelle celle H3 di risoluzione 3, non in quelle di risoluzione 5.
    coordinate_generalizzate = posizione oscurata o generalizzata dall'editore (iNaturalist, quadrati da 5 km
    della Svizzera...), letta da informationWithheld e dataGeneralizations. errore_grave_posizione (in problemi) =
    uno dei tre errori di posizione piu' gravi segnalati da GBIF, gli stessi esclusi dai pixel di luce e suolo (D18);
  - doppioni (D14): stesso taxon (specie, o taxon se la specie manca), stesso giorno, stesso punto arrotondato a
    0,01 gradi (circa 1 km). Solo date note al giorno: un intervallo ("giugno 2003") non forma gruppi. Nessuna riga e' tolta: ogni gruppo ha un identificativo (gruppo_doppione) e un
    rappresentante (la posizione piu' precisa). Presenza e numero di eventi si contano sui rappresentanti;
  - conteggio per la quota di lucciole sugli insetti (M2): conta_come_cubo = la riga passa gli stessi filtri del
    cubo dello sforzo (scripts/sql/02_gbif_cube_sforzo_insetti.sql), che conta le occorrenze senza togliere i
    doppioni, e con incertezza fino a 10 km (incertezza_alta = falso; lo script 23 tiene i quadrati del cubo con
    incertezza minima fino a 10 km, D15). Numeratore e denominatore si contano cosi' nello stesso modo;
  - osservatori: recordedBy sostituito da uno pseudonimo stabile (sha256 con un sale segreto in lumos.env,
    variabile LUMOS_SALE_PSEUDONIMI; se manca viene creato). Il nome non entra in processed/;
  - Firefly Watch (D16): rilievi con conteggio, compreso lo zero. Le due versioni del protocollo si armonizzano
    sulla presenza (si/no), che e' l'unica misura comune; i conteggi originali restano nei loro campi:
      * 2008-2016: codice "Number Seen in 10 s" da 0 a 5 (0 = nessuna lucciola);
      * 2018-2023: classi None (= 0), 1-5, 6-10, 11-25, oltre 25 nella prima conta; conta vuota e schema di lampi
        "none" = nessuna lucciola; conta vuota e schema diverso = presenza non nota. Attenzione: "None" e' una
        risposta, non una cella vuota (correzione del 04/11/2026: pandas la leggeva come valore mancante);
    righe con i campi spostati (un orario nella colonna dei conteggi) e date impossibili: problemi, non cancellate;
    longitudini fuori scala (mappa web fatta scorrere oltre il bordo, es. -432,7): riportate in [-180, 180] e segnalate.

Uso:    python scripts/11_lucciole_pulizia.py
Output: processed/lucciole/osservazioni.parquet, report_pulizia.json, report_pulizia.md
"""
import hashlib, json, os, secrets, sys, tempfile, time, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import ROOT, RAW

import duckdb
import pandas as pd

GBIF_ZIP = RAW / "gbif" / "0036638-260928105237408.zip"
FFW_1 = RAW / "fireflywatch" / "FFW_Data_2008-2016.xlsx"
FFW_2 = RAW / "fireflywatch" / "FFW_Data_2018-2023.xlsx"
OUT = ROOT / "processed" / "lucciole"
ENV = ROOT / "lumos.env"

EUROPA_ESCLUSI = ["RU", "UA", "BY", "GE"]
INCERTEZZA_MAX_M = 10_000
# errori di posizione piu' gravi segnalati da GBIF: gli stessi esclusi dai pixel di luce e suolo (script 21, D18)
ERRORI_GRAVI = ["COUNTRY_COORDINATE_MISMATCH", "COORDINATE_INVALID", "COORDINATE_OUT_OF_RANGE"]
# rettangolo largo dei 48 stati contigui: serve solo a riconoscere Alaska e Hawaii senza stato indicato
USA_CONTIGUI = dict(lat_min=24.0, lat_max=49.6, lon_min=-125.0, lon_max=-66.5)
# sigle degli stati (Firefly Watch 2008-2016) -> nome, come in GBIF (GADM)
STATI_USA = dict(AL="Alabama", AK="Alaska", AZ="Arizona", AR="Arkansas", CA="California", CO="Colorado",
                 CT="Connecticut", DE="Delaware", DC="District of Columbia", FL="Florida", GA="Georgia",
                 HI="Hawaii", ID="Idaho", IL="Illinois", IN="Indiana", IA="Iowa", KS="Kansas", KY="Kentucky",
                 LA="Louisiana", ME="Maine", MD="Maryland", MA="Massachusetts", MI="Michigan", MN="Minnesota",
                 MS="Mississippi", MO="Missouri", MT="Montana", NE="Nebraska", NV="Nevada", NH="New Hampshire",
                 NJ="New Jersey", NM="New Mexico", NY="New York", NC="North Carolina", ND="North Dakota",
                 OH="Ohio", OK="Oklahoma", OR="Oregon", PA="Pennsylvania", RI="Rhode Island",
                 SC="South Carolina", SD="South Dakota", TN="Tennessee", TX="Texas", UT="Utah", VT="Vermont",
                 VA="Virginia", WA="Washington", WV="West Virginia", WI="Wisconsin", WY="Wyoming")


def sale():
    """Sale segreto per gli pseudonimi: variabile d'ambiente, poi lumos.env; se manca lo crea in lumos.env."""
    if os.environ.get("LUMOS_SALE_PSEUDONIMI"):
        return os.environ["LUMOS_SALE_PSEUDONIMI"]
    if ENV.exists():
        for riga in ENV.read_text(encoding="utf-8").splitlines():
            if riga.startswith("LUMOS_SALE_PSEUDONIMI=") and riga.split("=", 1)[1].strip():
                return riga.split("=", 1)[1].strip()
    valore = secrets.token_hex(16)
    with open(ENV, "a", encoding="utf-8") as f:
        f.write(f"\n# Sale per gli pseudonimi degli osservatori (script 11): non cambiarlo, non pubblicarlo\n"
                f"LUMOS_SALE_PSEUDONIMI={valore}\n")
    print(f"  creato il sale degli pseudonimi in {ENV.name} (escluso da Git)")
    return valore


def pseudonimo(nome, s):
    if nome is None or (isinstance(nome, float) and pd.isna(nome)) or not str(nome).strip():
        return None
    norm = " ".join(str(nome).lower().split())
    return "oss_" + hashlib.sha256((s + "|" + norm).encode("utf-8")).hexdigest()[:12]


def gbif(con, cartella_tmp, s):
    print("1. GBIF: estraggo occurrence.txt dall'archivio Darwin Core")
    with zipfile.ZipFile(GBIF_ZIP) as z:
        z.extract("occurrence.txt", cartella_tmp)
    occ = Path(cartella_tmp) / "occurrence.txt"
    con.execute(f"""
        create table grezzo as select * from read_csv('{occ.as_posix()}', delim='\t', quote='', escape='',
            header=true, all_varchar=true, max_line_size=10000000)""")
    occ.unlink()
    n_tot = con.execute("select count(*) from grezzo").fetchone()[0]

    print("2. GBIF: perimetro, coordinate, incertezza, filtri del cubo")
    esclusi = ", ".join(f"'{p}'" for p in EUROPA_ESCLUSI)
    b = USA_CONTIGUI
    con.execute(f"""
        create table g as
        with x as (
            select *, try_cast(decimalLatitude as double) as lat, try_cast(decimalLongitude as double) as lon,
                   try_cast(year as int) as anno_, try_cast(month as int) as mese_, try_cast(day as int) as giorno_,
                   try_cast(coordinateUncertaintyInMeters as double) as inc,
                   try_cast(distanceFromCentroidInMeters as double) as dist_centroide,
                   case when countryCode = 'US' then 'USA' when continent = 'EUROPE' then 'Europa' end as area
            from grezzo)
        select *,
               case when area = 'USA' then
                        not (coalesce(level1Name, stateProvince, '') in ('Alaska', 'Hawaii')
                             or (lat is not null and not (lat between {b['lat_min']} and {b['lat_max']}
                                                          and lon between {b['lon_min']} and {b['lon_max']})))
                    when area = 'Europa' then coalesce(countryCode, '') not in ({esclusi})
               end as nel_perimetro,
               (occurrenceStatus = 'PRESENT' and coalesce(hasGeospatialIssues, 'false') = 'false'
                and coalesce(taxonomicIssue, '') not like '%TAXON_MATCH_FUZZY%'
                and coalesce(issue, '') not like '%TAXON_MATCH_FUZZY%'
                and (dist_centroide >= 2000 or dist_centroide is null)
                and coalesce(basisOfRecord, '') not in ('FOSSIL_SPECIMEN', 'LIVING_SPECIMEN')
                and anno_ is not null and lat is not null and lon is not null) as conta_come_cubo
        from x where area is not null""")
    n_area = con.execute("select count(*) from g").fetchone()[0]

    print("3. GBIF: gruppi di doppioni")
    con.execute("""
        create table gd as
        with k as (
            select gbifID, coalesce(speciesKey, taxonKey) as taxon, left(eventDate, 10) as giorno_data,
                   round(lat, 2) as la, round(lon, 2) as lo, inc
            from g
            where nel_perimetro and occurrenceStatus = 'PRESENT' and lat is not null
              and giorno_ is not null and length(left(eventDate, 10)) = 10 and position('/' in eventDate) = 0
              and taxon is not null),
        w as (
            select gbifID, count(*) over p as n_gruppo,
                   first_value(gbifID) over (partition by taxon, giorno_data, la, lo
                                             order by inc asc nulls last, try_cast(gbifID as bigint)) as rappr,
                   min(try_cast(gbifID as bigint)) over p as id_min
            from k window p as (partition by taxon, giorno_data, la, lo))
        select gbifID, 'GBIF:' || id_min as gruppo, n_gruppo, gbifID = rappr as rappresentante
        from w where n_gruppo > 1""")

    righe = con.execute("""
        select g.gbifID, g.area, g.countryCode, g.level1Name, g.level2Name, g.level2Gid, g.stateProvince,
               g.lat, g.lon, g.inc, g.informationWithheld, g.dataGeneralizations,
               g.anno_, g.mese_, g.giorno_, g.eventDate, g.occurrenceStatus, g.basisOfRecord,
               g.taxonRank, g.species, g.genus, g.speciesKey, g.taxonKey, g.acceptedScientificName,
               g.individualCount, g.lifeStage, g.datasetKey, g.datasetName, g.publisher, g.license,
               g.recordedBy, g.issue, g.nel_perimetro, g.conta_come_cubo, g.dist_centroide,
               d.gruppo, d.n_gruppo, d.rappresentante
        from g left join gd d using (gbifID)""").df()

    def problemi(r):
        p = []
        if not r.nel_perimetro: p.append("fuori_perimetro")
        if r.occurrenceStatus != "PRESENT": p.append("assenza_dichiarata")
        if pd.isna(r.lat) or pd.isna(r.lon): p.append("senza_coordinate")
        if any(e in str(r.issue or "") for e in ERRORI_GRAVI): p.append("errore_grave_posizione")
        if pd.isna(r.inc): p.append("incertezza_ignota")
        elif r.inc > INCERTEZZA_MAX_M: p.append("incertezza_alta")
        if pd.notna(r.informationWithheld) or pd.notna(r.dataGeneralizations): p.append("coordinate_generalizzate")
        if pd.isna(r.anno_): p.append("senza_anno")
        elif pd.isna(r.giorno_): p.append("data_senza_giorno")
        if r.taxonRank not in ("SPECIES", "SUBSPECIES"): p.append("non_identificata_a_specie")
        if pd.notna(r.gruppo): p.append("doppione" if not r.rappresentante else "rappresentante_doppioni")
        if not r.conta_come_cubo: p.append("fuori_filtri_cubo")
        return p

    out = pd.DataFrame({
        "id": "GBIF:" + righe["gbifID"],
        "fonte": "GBIF",
        "tipo": "presenza",
        "area": righe["area"],
        "paese": righe["countryCode"],
        "stato": righe["level1Name"].fillna(righe["stateProvince"]),
        "contea": righe["level2Name"],
        "contea_gadm": righe["level2Gid"],
        "lat": righe["lat"], "lon": righe["lon"],
        "incertezza_m": righe["inc"],
        "anno": righe["anno_"].astype("Int64"), "mese": righe["mese_"].astype("Int64"),
        "giorno": righe["giorno_"].astype("Int64"),
        "data": righe["eventDate"].str.slice(0, 10),
        "presente": righe["occurrenceStatus"] == "PRESENT",
        "specie": righe["species"], "genere": righe["genus"], "rango": righe["taxonRank"],
        "taxon_gbif": righe["speciesKey"].fillna(righe["taxonKey"]),
        "nome_accettato": righe["acceptedScientificName"],
        "tipo_record": righe["basisOfRecord"],
        "individui": pd.to_numeric(righe["individualCount"], errors="coerce"),
        "stadio": righe["lifeStage"],
        "dataset": righe["datasetKey"], "nome_dataset": righe["datasetName"], "editore": righe["publisher"],
        "licenza": righe["license"],
        "osservatore": [pseudonimo(v, s) for v in righe["recordedBy"]],
        "nel_perimetro": righe["nel_perimetro"].astype(bool),
        "incertezza_alta": righe["inc"] > INCERTEZZA_MAX_M,
        "coordinate_generalizzate": righe["informationWithheld"].notna() | righe["dataGeneralizations"].notna(),
        "gruppo_doppione": righe["gruppo"],
        "rappresentante": righe["rappresentante"].fillna(True).astype(bool),
        "conta_come_cubo": righe["conta_come_cubo"].astype(bool),
        "problemi": [problemi(r) for r in righe.itertuples()],
    })
    return out, {"record_nel_download": int(n_tot), "record_usa_europa": int(n_area),
                 "record_resto_del_mondo": int(n_tot - n_area)}


def ffw(s):
    print("4. Firefly Watch: due protocolli, armonizzati sulla presenza")
    # keep_default_na=False: per pandas "None", "NA", "NULL" sarebbero celle vuote, ma qui sono risposte
    # ("None" = nessuna lucciola, nessuna luce). Solo la cella davvero vuota e' un valore mancante.
    d1 = pd.read_excel(FFW_1, sheet_name="Observation Details", dtype=str, keep_default_na=False, na_values=[""])
    d2 = pd.read_excel(FFW_2, sheet_name=0, dtype=str, keep_default_na=False, na_values=[""])

    # 2008-2016: una riga per rilievo, con i dati del sito ripetuti
    cod = pd.to_numeric(d1["Number Seen in 10 s"], errors="coerce")
    data1 = pd.to_datetime(d1["Observation Date"], errors="coerce")
    v1 = pd.DataFrame({
        "id": "FFW1:" + d1["Habitat ID"].astype(str) + ":" + data1.dt.strftime("%Y%m%d%H%M").fillna("na")
              + ":" + d1.groupby(["Habitat ID", "Observation Date"]).cumcount().astype(str),
        "protocollo": "FFW 2008-2016",
        "sito": "FFW1:" + d1["Habitat ID"].astype(str),
        "paese": d1["Country"], "stato": d1["State"].str.strip().str.upper().map(STATI_USA).fillna(d1["State"]),
        "lat": pd.to_numeric(d1["Latitude"], errors="coerce"), "lon": pd.to_numeric(d1["Longitude"], errors="coerce"),
        "data_ora": data1,
        "presente": cod.gt(0).where(cod.notna()),
        "conteggio_codice": cod.astype("Int64"),
        "conteggio_classe": pd.Series(pd.NA, index=d1.index, dtype="string"),
        "habitat": d1["Location"],
        "sfalcio": d1["Is the Grass Mowed?"],
        "fertilizzanti": d1["Fertilized"], "diserbanti": d1["Weed Killer"], "pesticidi": d1["Pesticides"],
        "luce_artificiale": d1["Cast Light"],
        "temperatura_f": pd.to_numeric(d1["Temperature (F)"], errors="coerce"),
        "riga_disallineata": False,
    })
    # 2018-2023: classi di conteggio; colonne spostate in alcune righe
    classi = {"None", "1-5", "6-10", "11-25", "More than 25"}
    e1 = d2["Number of flashing fireflies - Entry 1"]
    schema = d2["Most common flash pattern"].str.strip().str.lower()
    disall = (e1.notna() & ~e1.isin(classi)) | ~d2["Habitat Type"].isin(
        ["Mowed Lawn", "Open Field", "Forest", "Other", "Wetlands", "Pavement"]) & d2["Habitat Type"].notna()
    presente2 = pd.Series(pd.NA, index=d2.index, dtype="boolean")
    presente2[e1.isin(classi - {"None"})] = True
    presente2[(e1 == "None") | e1.isna() & schema.isin(["none", "no answer"]) | e1.isna() & schema.isna()] = False
    presente2[disall] = pd.NA
    data2 = pd.to_datetime(d2["Date of Observation"].str.slice(0, 10) + " " + d2["Observation Start Time"].fillna(""),
                           errors="coerce")
    data2 = data2.fillna(pd.to_datetime(d2["Date of Observation"], errors="coerce"))
    v2 = pd.DataFrame({
        "id": "FFW2:" + d2["observationID"].astype(str),
        "protocollo": "FFW 2018-2023",
        "sito": "FFW2:" + d2["locationID"].astype(str),
        "paese": pd.Series("US", index=d2.index), "stato": pd.Series(pd.NA, index=d2.index, dtype="string"),
        "lat": pd.to_numeric(d2["latitude"], errors="coerce"), "lon": pd.to_numeric(d2["longitude"], errors="coerce"),
        "data_ora": data2,
        "presente": presente2,
        "conteggio_codice": pd.Series(pd.NA, index=d2.index, dtype="Int64"),
        "conteggio_classe": e1.where(e1.isin(classi)).replace({"More than 25": ">25", "None": "0"}).astype("string"),
        "habitat": d2["Habitat Type"], "sfalcio": d2["Habitat Mowing"],
        "fertilizzanti": pd.NA, "diserbanti": pd.NA, "pesticidi": pd.NA,
        "luce_artificiale": d2["Artificial light source"].replace({"None": "Nessuna"}),
        "temperatura_f": pd.to_numeric(d2["Temperature (F)"], errors="coerce"),
        "riga_disallineata": disall,
    })
    v = pd.concat([v1, v2], ignore_index=True)
    # longitudini fuori scala (es. -432,7): mappa web fatta scorrere oltre il bordo del mondo; stesso punto spostato
    # di giri interi, si riporta in [-180, 180] e si segnala
    fuori_scala = v["lon"].abs() > 180
    v.loc[fuori_scala, "lon"] = (v.loc[fuori_scala, "lon"] + 180) % 360 - 180
    v["lon_normalizzata"] = fuori_scala
    b = USA_CONTIGUI
    v["nel_perimetro"] = ((v["paese"] == "US") & v["lat"].between(b["lat_min"], b["lat_max"])
                          & v["lon"].between(b["lon_min"], b["lon_max"]))
    v["anno"] = v["data_ora"].dt.year.astype("Int64")
    data_ok = v["anno"].between(2008, 2023).fillna(False).astype(bool)

    def problemi(r, ok):
        p = []
        if not r.nel_perimetro: p.append("fuori_perimetro")
        if pd.isna(r.lat) or pd.isna(r.lon): p.append("senza_coordinate")
        if not ok: p.append("data_impossibile")
        if r.riga_disallineata: p.append("riga_disallineata")
        if r.lon_normalizzata: p.append("longitudine_normalizzata")
        if pd.isna(r.presente): p.append("presenza_non_nota")
        return p

    out = pd.DataFrame({
        "id": v["id"], "fonte": "Firefly Watch", "tipo": "rilievo",
        "area": "USA", "paese": v["paese"], "stato": v["stato"],
        "lat": v["lat"], "lon": v["lon"],
        "anno": v["anno"].where(data_ok), "mese": v["data_ora"].dt.month.astype("Int64").where(data_ok),
        "giorno": v["data_ora"].dt.day.astype("Int64").where(data_ok),
        "data": v["data_ora"].dt.strftime("%Y-%m-%d").where(data_ok),
        "presente": v["presente"].astype("boolean"),
        "nel_perimetro": v["nel_perimetro"].astype(bool),
        "rappresentante": True, "conta_come_cubo": False,
        "incertezza_alta": False, "coordinate_generalizzate": False,
        "protocollo": v["protocollo"], "sito": v["sito"],
        "conteggio_codice": v["conteggio_codice"], "conteggio_classe": v["conteggio_classe"],
        "habitat": v["habitat"], "sfalcio": v["sfalcio"], "fertilizzanti": v["fertilizzanti"],
        "diserbanti": v["diserbanti"], "pesticidi": v["pesticidi"], "luce_artificiale": v["luce_artificiale"],
        "temperatura_f": v["temperatura_f"],
        "problemi": [problemi(r, ok) for r, ok in zip(v.itertuples(), data_ok)],
    })
    return out, {"rilievi_2008_2016": int(len(v1)), "rilievi_2018_2023": int(len(v2))}


def riepilogo(df):
    """Conteggi per la relazione e per il controllo: per fonte e area, e nel periodo principale 2012-2023."""
    df = df.assign(periodo_A=df["anno"].between(2012, 2023).fillna(False))
    # presenze GBIF; per Firefly Watch tutti i rilievi con esito noto, compresi quelli senza lucciole
    esito = df["presente"].fillna(False).astype(bool) | ((df["tipo"] == "rilievo") & df["presente"].notna())
    base = df["nel_perimetro"] & esito & df["lat"].notna()
    usabili_5 = base & ~df["incertezza_alta"].fillna(False)
    r = {}
    for (fonte, area), x in df.groupby(["fonte", "area"]):
        k = f"{fonte} {area}"
        m = (df["fonte"] == fonte) & (df["area"] == area)
        r[k] = {
            "righe": int(m.sum()),
            "nel_perimetro": int((m & df["nel_perimetro"]).sum()),
            "con_coordinate_nel_perimetro (GBIF: presenze; FFW: rilievi con esito)": int((m & base).sum()),
            "di_cui_2012_2023": int((m & base & df["periodo_A"]).sum()),
            "usabili_risoluzione_5_2012_2023": int((m & usabili_5 & df["periodo_A"]).sum()),
            "eventi_2012_2023 (rappresentanti)": int((m & usabili_5 & df["periodo_A"] & df["rappresentante"]).sum()),
            "righe_per_M2_2012_2023 (filtri del cubo, incertezza fino a 10 km)": int(
                (m & df["conta_come_cubo"] & ~df["incertezza_alta"].fillna(False) & df["nel_perimetro"]
                 & df["periodo_A"]).sum()),
        }
        if fonte == "Firefly Watch":
            r[k]["rilievi_con_presenza_nota"] = int((m & df["presente"].notna()).sum())
            r[k]["rilievi_senza_lucciole"] = int((m & (df["presente"] == False)).sum())
    problemi = df.explode("problemi").groupby(["fonte", "area", "problemi"]).size()
    return r, {f"{f} {a}: {p}": int(n) for (f, a, p), n in problemi.items()}


def report_md(rep):
    righe = ["# Pulizia delle lucciole: report", "",
             f"Eseguito il {rep['eseguito_il']} da `scripts/11_lucciole_pulizia.py` ({rep['durata_s']} s).", "",
             "## Origine", ""]
    righe += [f"- {k.replace('_', ' ')}: {v:,}".replace(",", ".") for k, v in {**rep["gbif"], **rep["ffw"]}.items()]
    righe += ["", "## Conteggi per fonte e area", ""]
    chiavi = list(next(iter(rep["riepilogo"].values())).keys())
    righe += ["| Fonte e area | " + " | ".join(rep["riepilogo"]) + " |",
              "|---|" + "---|" * len(rep["riepilogo"])]
    tutte = list(dict.fromkeys(k for v in rep["riepilogo"].values() for k in v))
    for k in tutte:
        righe.append(f"| {k.replace('_', ' ')} | " + " | ".join(
            f"{v.get(k, ''):,}".replace(",", ".") if v.get(k, "") != "" else "" for v in rep["riepilogo"].values()) + " |")
    righe += ["", "## Problemi segnalati (un record puo' averne piu' d'uno)", "", "| Fonte, area: problema | Record |",
              "|---|---|"]
    righe += [f"| {k} | {v:,} |".replace(",", ".") for k, v in rep["problemi"].items()]
    righe += ["", "## Doppioni GBIF (nel perimetro, presenze con data al giorno e coordinate)", ""]
    righe += [f"- {k.replace('_', ' ')}: {v:,}".replace(",", ".") for k, v in rep["doppioni"].items()]
    return "\n".join(righe) + "\n"


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    s = sale()
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{(Path(tempfile.gettempdir()) / 'lucciole_duckdb').as_posix()}'")
    with tempfile.TemporaryDirectory() as tmp:
        g, info_g = gbif(con, tmp, s)
    f, info_f = ffw(s)
    df = pd.concat([g, f], ignore_index=True)
    df["problemi"] = df["problemi"].apply(list)

    gp = g[g["gruppo_doppione"].notna()]
    doppioni = {"gruppi": int(gp["gruppo_doppione"].nunique()), "righe_nei_gruppi": int(len(gp)),
                "righe_in_eccesso": int((~gp["rappresentante"]).sum())}
    for area in ("Europa", "USA"):
        x = gp[gp["area"] == area]
        doppioni[f"righe_in_eccesso_{area}"] = int((~x["rappresentante"]).sum())
    r, p = riepilogo(df)
    rep = {"eseguito_il": time.strftime("%Y-%m-%d %H:%M"), "durata_s": round(time.time() - t0),
           "gbif": info_g, "ffw": info_f, "riepilogo": r, "doppioni": doppioni, "problemi": p,
           "regole": {"incertezza_max_m_risoluzione_5": INCERTEZZA_MAX_M, "europa_esclusi": EUROPA_ESCLUSI,
                      "doppione": "stesso taxon, stesso giorno, coordinate arrotondate a 0,01 gradi"}}

    # ordine fisso (per id): due esecuzioni con gli stessi dati danno lo stesso file, verificabile con sha256
    df = df.sort_values("id", kind="stable").reset_index(drop=True)
    df.to_parquet(OUT / "osservazioni.parquet", index=False)
    (OUT / "report_pulizia.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT / "report_pulizia.md").write_text(report_md(rep), encoding="utf-8")
    print(f"Scritte {len(df):,} righe in processed/lucciole/osservazioni.parquet ({rep['durata_s']} s)")
    for k, v in r.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
