#!/usr/bin/env python3
"""
Collega le osservazioni di lucciole (GBIF) alla luce notturna NASA Black Marble
(VNP46A4, annuale) e produce DUE tabelle separate, collegate da `cella_id`:

  osservazioni.csv  una riga per osservazione (coordinate pulite + cella_id)
  luce_celle.csv    una riga per cella e anno (luce, qualita', numero di osservazioni)
  (facoltativo: lucciole_con_luce.csv = le due tabelle unite, comodo per QGIS)

Una "cella" e' un pixel (circa 500 m) di una tessera Black Marble: cella_id = tessera_riga_colonna.

Cosa fa, in ordine:
  1. legge il file delle osservazioni (archivio .zip di GBIF, CSV/TSV, oppure xlsx) e pulisce le coordinate
  2. per ogni osservazione calcola tessera (h, v), pixel (riga, colonna) e cella_id
  3. scarica da LAADS solo le tessere necessarie (una per ogni coppia anno + tessera)
  4. legge la luce di ogni cella: nell'anno dell'osservazione, oppure in tutti gli anni
     disponibili (--tutti-gli-anni), utile per vedere l'evoluzione nel tempo
  5. scrive le tabelle nella cartella di output

Modifiche del 04/11/2026:
  - --anni limita gli anni misurati: intervallo (2012-2023) o elenco (2012,2017,2023);
  - cartelle predefinite del progetto: processed/ per le tabelle, raw/blackmarble/ per le tessere;
  - ogni tessera letta viene registrata in raw/blackmarble/manifest_blackmarble.csv
    (anno, tessera, file, URL, dimensione, data): anche se la tessera viene cancellata
    con --elimina-h5, resta la provenienza esatta per riscaricarla (requisito 15).

Uso tipico:
  python scripts/20_luce_blackmarble.py --input osservazioni.csv --token IL_TUO_TOKEN
Prima di scaricare, per vedere quante tessere e quanti GB servono:
  python scripts/20_luce_blackmarble.py --input osservazioni.csv --solo-controllo
Pixel di controllo (script 24), solo tre anni:
  python scripts/20_luce_blackmarble.py --input processed/controllo/punti_controllo.csv \\
         --cartella-output processed/controllo --tutti-gli-anni --anni 2012,2017,2023 --elimina-h5

Dipendenze: pip install pandas numpy h5py requests openpyxl
"""
import argparse
import csv
import os
import re
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import requests

BASE = "https://ladsweb.modaps.eosdis.nasa.gov"
COLLEZIONE = "5200"            # Collection 2 (file con ".002.")
PRODOTTO = "VNP46A4"           # luce notturna annuale
STRATO = "NearNadir_Composite_Snow_Free"
GIORNO = "001"                 # i file annuali stanno nella cartella 001
GRADI_TESSERA = 10
PIXEL_TESSERA = 2400
GRADI_PIXEL = GRADI_TESSERA / PIXEL_TESSERA

# Solo per --ripara-excel: (lat_min, lat_max, lon_min, lon_max, lon_centrale) del continente
BOX = {
    "EUROPE": (34, 72, -25, 45, 10),
    "NORTH_AMERICA": (7, 84, -170, -50, -95),
}

sessione = requests.Session()


# ----------------------------------------------------------------------------
# 1. Lettura e pulizia dei dati
# ----------------------------------------------------------------------------
# Colonne che servono davvero (il file GBIF ne ha oltre 200): leggerle tutte sprecherebbe memoria
COLONNE_UTILI = ["gbifID", "basisOfRecord", "occurrenceStatus", "continent", "countryCode",
                 "stateProvince", "decimalLatitude", "decimalLongitude",
                 "coordinateUncertaintyInMeters", "eventDate", "year", "month", "day",
                 "taxonRank", "species", "genus", "acceptedScientificName",
                 "verbatimScientificName", "individualCount", "lifeStage", "license",
                 "datasetKey", "issue"]


def leggi_input(percorso: Path, tutte_le_colonne=False) -> pd.DataFrame:
    """Legge tutto come testo, per evitare che Excel/pandas cambino i numeri.
    Accetta: archivio Darwin Core di GBIF (.zip, usa occurrence.txt), CSV/TSV, xlsx."""
    if percorso.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        return pd.read_excel(percorso, dtype=str)

    def leggi(flusso_apri, nome):
        with flusso_apri() as f:
            intestazione = f.readline().decode("utf-8", errors="replace")
        sep = "\t" if "\t" in intestazione else ","
        colonne = intestazione.rstrip("\r\n").split(sep)
        usa = None if tutte_le_colonne else [c for c in colonne if c in COLONNE_UTILI]
        extra = dict(quoting=csv.QUOTE_NONE) if sep == "\t" else {}
        with flusso_apri() as f:
            return pd.read_csv(f, sep=sep, dtype=str, usecols=usa, encoding="utf-8",
                               encoding_errors="replace", on_bad_lines="warn", **extra)

    if percorso.suffix.lower() == ".zip":
        with zipfile.ZipFile(percorso) as z:
            if "occurrence.txt" not in z.namelist():
                sys.exit("Nello zip manca occurrence.txt: non sembra un archivio Darwin Core di GBIF.")
        return leggi(lambda: zipfile.ZipFile(percorso).open("occurrence.txt"), "occurrence.txt")
    return leggi(lambda: open(percorso, "rb"), percorso.name)


def leggi_coordinata(valore, tipo):
    """Restituisce (numero, stato). stato: ok, mancante, corrotta, fuori_intervallo."""
    if valore is None or (isinstance(valore, float) and np.isnan(valore)):
        return np.nan, "mancante"
    testo = str(valore).strip().replace(",", ".")
    if testo == "" or testo.lower() == "nan":
        return np.nan, "mancante"
    if re.fullmatch(r"-?\d+\.\d*([eE][-+]?\d+)?", testo) or re.fullmatch(r"-?\d+[eE][-+]?\d+", testo):
        numero = float(testo)                       # decimale o notazione scientifica (es. -4.84E-4): ok
    elif re.fullmatch(r"-?\d+", testo):             # solo cifre: sospetto
        numero = float(testo)
        limite = 90 if tipo == "lat" else 180
        if abs(numero) > limite:                    # es. 52183469: la virgola è sparita
            return np.nan, "corrotta"
    else:
        return np.nan, "corrotta"
    limite = 90 if tipo == "lat" else 180
    if abs(numero) > limite:
        return np.nan, "fuori_intervallo"
    return numero, "ok"


def ripara_coordinata(valore, tipo, continente):
    """Tentativo (euristico!) di rimettere la virgola decimale persa da Excel."""
    if continente not in BOX:
        return np.nan
    testo = str(valore).strip()
    segno = -1 if testo.startswith("-") else 1
    cifre = testo.lstrip("-")
    if not cifre.isdigit():
        return np.nan
    lat_min, lat_max, lon_min, lon_max, lon_c = BOX[continente]
    minimo, massimo, centro = ((lat_min, lat_max, (lat_min + lat_max) / 2) if tipo == "lat"
                               else (lon_min, lon_max, lon_c))
    candidati = []
    for k in (1, 2, 3):                              # quante cifre ha la parte intera
        if len(cifre) > k:
            v = segno * float(cifre[:k] + "." + cifre[k:])
            if minimo <= v <= massimo:
                candidati.append(v)
    return min(candidati, key=lambda v: abs(v - centro)) if candidati else np.nan


def estrai_anno(riga):
    anno = str(riga.get("year", "")).strip()
    if re.fullmatch(r"\d{4}(\.0)?", anno):
        return int(float(anno))
    m = re.match(r"(\d{4})", str(riga.get("eventDate", "")))
    return int(m.group(1)) if m else None


def prepara(df, ripara, max_incertezza):
    lat, lon, stati, anni = [], [], [], []
    for _, r in df.iterrows():
        a, sa = leggi_coordinata(r.get("decimalLatitude"), "lat")
        o, so = leggi_coordinata(r.get("decimalLongitude"), "lon")
        stato = "ok" if sa == so == "ok" else (sa if sa != "ok" else so)
        if stato == "corrotta" and ripara:
            cont = str(r.get("continent", ""))
            a2 = a if sa == "ok" else ripara_coordinata(r.get("decimalLatitude"), "lat", cont)
            o2 = o if so == "ok" else ripara_coordinata(r.get("decimalLongitude"), "lon", cont)
            if not (np.isnan(a2) or np.isnan(o2)):
                a, o, stato = a2, o2, "riparata"
        lat.append(a); lon.append(o); stati.append(stato); anni.append(estrai_anno(r))
    df = df.copy()
    df["lat_originale"] = df.get("decimalLatitude")
    df["lon_originale"] = df.get("decimalLongitude")
    df["decimalLatitude"], df["decimalLongitude"] = lat, lon
    df["coord_stato"] = stati
    df["anno"] = pd.array(anni, dtype="Int64")
    incert = pd.to_numeric(df.get("coordinateUncertaintyInMeters"), errors="coerce")
    df["incertezza_m"] = incert
    df["incertezza_alta"] = incert > max_incertezza
    return df


def calcola_tessera(df):
    """Tessera (h, v) e pixel (riga, colonna) dentro la tessera, per ogni punto."""
    ok = df["decimalLatitude"].notna() & df["decimalLongitude"].notna()
    lat = df.loc[ok, "decimalLatitude"].astype(float)
    lon = df.loc[ok, "decimalLongitude"].astype(float)
    h = np.floor((lon + 180) / GRADI_TESSERA).astype(int).clip(0, 35)
    v = np.floor((90 - lat) / GRADI_TESSERA).astype(int).clip(0, 17)
    ovest = h * GRADI_TESSERA - 180
    nord = 90 - v * GRADI_TESSERA
    col = np.floor((lon - ovest) / GRADI_PIXEL).astype(int).clip(0, PIXEL_TESSERA - 1)
    riga = np.floor((nord - lat) / GRADI_PIXEL).astype(int).clip(0, PIXEL_TESSERA - 1)
    for nome, serie in (("h", h), ("v", v), ("riga", riga), ("colonna", col)):
        df[nome] = pd.array([pd.NA] * len(df), dtype="Int64")
        df.loc[ok, nome] = serie.values
    df["tessera"] = np.where(ok, "h" + df["h"].astype(str).str.zfill(2)
                             + "v" + df["v"].astype(str).str.zfill(2), None)
    return df


def scegli_anni(testo, disponibili):
    """--anni: intervallo '2012-2023' oppure elenco '2012,2017,2023'."""
    if not testo:
        return disponibili
    if "-" in testo:
        a0, a1 = (int(x) for x in testo.split("-"))
        scelti = set(range(a0, a1 + 1))
    else:
        scelti = {int(x) for x in testo.split(",")}
    mancanti = sorted(scelti - set(disponibili))
    if mancanti:
        print(f"ATTENZIONE: anni non disponibili su LAADS, ignorati: {mancanti}")
    return [x for x in disponibili if x in scelti]


# ----------------------------------------------------------------------------
# 2. Elenco e download dei file da LAADS
# ----------------------------------------------------------------------------
def elenca(percorso=""):
    url = f"{BASE}/api/v2/content/details/allData/{COLLEZIONE}/{PRODOTTO}"
    if percorso:
        url += f"/{percorso}"
    for tentativo in range(3):
        try:
            r = sessione.get(url, params={"fields": "all", "format": "json"}, timeout=60)
            r.raise_for_status()
            return r.json()["content"]
        except requests.RequestException:
            if tentativo == 2:
                raise
            time.sleep(3)


def anni_disponibili():
    return sorted(int(c["name"]) for c in elenca() if c["name"].isdigit())


_cache_anno = {}
def file_dell_anno(anno):
    """{ 'h19v04': (nome_file, dimensione_byte), ... } per un anno."""
    if anno not in _cache_anno:
        mappa = {}
        for c in elenca(f"{anno}/{GIORNO}"):
            m = re.search(r"\.(h\d\dv\d\d)\.", c["name"])
            if m:
                mappa[m.group(1)] = (c["name"], int(c["size"]))
        _cache_anno[anno] = mappa
    return _cache_anno[anno]


def url_file(anno, nome):
    return f"{BASE}/archive/allData/{COLLEZIONE}/{PRODOTTO}/{anno}/{GIORNO}/{nome}"


def scarica(anno, nome, dimensione, cartella, token):
    destinazione = cartella / nome
    if destinazione.exists() and destinazione.stat().st_size == dimensione:
        return destinazione
    url = url_file(anno, nome)
    parziale = destinazione.with_suffix(".part")
    for tentativo in range(3):
        try:
            with sessione.get(url, headers={"Authorization": f"Bearer {token}"},
                              stream=True, timeout=120) as r:
                if r.status_code in (401, 403, 429):
                    risposta = " ".join(r.text[:200].split())
                    print(f"   LAADS ha risposto {r.status_code}: {risposta}")
                    if tentativo < 2:
                        print("   attendo 30 secondi e riprovo (potrebbe essere un blocco temporaneo)...")
                        time.sleep(30)
                        continue
                    sys.exit(f"Accesso rifiutato da LAADS (codice {r.status_code}). "
                             "401 = token scaduto o non valido: rigeneralo e aggiorna lumos.env. "
                             "403/429 = troppe richieste o accesso negato: aspetta e rilancia. "
                             "I file gia' elaborati sono salvati: rilanciando riprendi da dove eri.")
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
    sys.exit(f"Impossibile scaricare {nome}")


def registra_manifest(cartella, anno, tessera, nome, dimensione):
    """Una riga per tessera letta: resta anche se la tessera viene cancellata (requisito 15)."""
    manifest = cartella / "manifest_blackmarble.csv"
    nuovo = not manifest.exists()
    with open(manifest, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuovo:
            w.writerow(["prodotto", "collezione", "strato", "anno", "tessera", "file", "url",
                        "dimensione_byte", "data_lettura_utc"])
        w.writerow([PRODOTTO, COLLEZIONE, STRATO, anno, tessera, nome, url_file(anno, nome), dimensione,
                    datetime.now(timezone.utc).isoformat(timespec="seconds")])


# ----------------------------------------------------------------------------
# 3. Lettura dei pixel dal file .h5
# ----------------------------------------------------------------------------
def _attr(ds, nome, default):
    valore = ds.attrs.get(nome, default)
    return np.ravel(valore)[0] if valore is not None else default


def _leggi_strato(f, percorso, righe, colonne, applica_scala):
    ds = f[percorso]
    arr = ds[...]
    grezzo = arr[righe, colonne].astype(float)
    vuoto = _attr(ds, "_FillValue", None)
    if vuoto is not None:
        grezzo[arr[righe, colonne] == vuoto] = np.nan
    if applica_scala:
        grezzo = grezzo * float(_attr(ds, "scale_factor", 1.0)) + float(_attr(ds, "add_offset", 0.0))
    return grezzo


def leggi_pixel(percorso_h5, righe, colonne):
    """Luce, qualità e numero di osservazioni nei pixel richiesti."""
    with h5py.File(percorso_h5, "r") as f:
        strati = {}
        f.visititems(lambda nome, o: strati.__setitem__(nome.split("/")[-1], nome)
                     if isinstance(o, h5py.Dataset) else None)
        if STRATO not in strati:
            raise KeyError(f"Strato '{STRATO}' non trovato. Strati presenti: {sorted(strati)}")
        luce = _leggi_strato(f, strati[STRATO], righe, colonne, True)
        qualita = (_leggi_strato(f, strati[STRATO + "_Quality"], righe, colonne, False)
                   if STRATO + "_Quality" in strati else np.full(len(righe), np.nan))
        n_oss = (_leggi_strato(f, strati[STRATO + "_Num"], righe, colonne, False)
                 if STRATO + "_Num" in strati else np.full(len(righe), np.nan))
    return luce, qualita, n_oss


# ----------------------------------------------------------------------------
# 4. Programma principale
# ----------------------------------------------------------------------------
def scrivi(df, percorso, per_excel):
    if per_excel:
        df.to_csv(percorso, index=False, sep=";", decimal=",", encoding="utf-8-sig")
    else:
        df.to_csv(percorso, index=False, encoding="utf-8")
    print(f"Scritto {percorso} ({len(df)} righe)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", required=True,
                   help="archivio .zip di GBIF (Darwin Core), oppure CSV/TSV o xlsx con le osservazioni")
    p.add_argument("--continenti", nargs="+", metavar="CONTINENTE",
                   help="tiene solo questi continenti (campo GBIF 'continent'), es. EUROPE NORTH_AMERICA")
    p.add_argument("--tutte-le-colonne", action="store_true",
                   help="legge tutte le colonne del file invece di quelle utili (usa piu' memoria)")
    p.add_argument("--cartella-output", default="processed", help="dove scrivere le tabelle")
    p.add_argument("--token", default=os.environ.get("LAADS_TOKEN"),
                   help="token LAADS (oppure variabile d'ambiente LAADS_TOKEN)")
    p.add_argument("--cartella-h5", default="raw/blackmarble", help="dove salvare i file scaricati")
    p.add_argument("--elimina-h5", action="store_true", help="cancella ogni .h5 dopo l'uso")
    p.add_argument("--tutti-gli-anni", action="store_true",
                   help="misura ogni cella in tutti gli anni disponibili (2012-oggi), non solo "
                        "nell'anno dell'osservazione: piu' dati e piu' download")
    p.add_argument("--anni", help="limita gli anni: intervallo 2012-2023 oppure elenco 2012,2017,2023")
    p.add_argument("--anche-unito", action="store_true",
                   help="scrive anche lucciole_con_luce.csv (osservazioni + luce nello stesso file)")
    p.add_argument("--max-incertezza", type=float, default=1000,
                   help="oltre questi metri di incertezza la coordinata non e' affidabile (default 1000)")
    p.add_argument("--anno-vicino", action="store_true",
                   help="se l'anno dell'osservazione non esiste su LAADS usa l'anno piu' vicino")
    p.add_argument("--ripara-excel", action="store_true",
                   help="prova a rimettere la virgola decimale persa da Excel (euristico)")
    p.add_argument("--solo-controllo", action="store_true",
                   help="non scarica: mostra tessere e GB necessari e scrive le tabelle senza luce")
    p.add_argument("--per-excel", action="store_true",
                   help="scrive i CSV con ';' e virgola decimale, per aprirli in Excel italiano")
    a = p.parse_args()

    df = leggi_input(Path(a.input), a.tutte_le_colonne)
    print(f"Letti {len(df)} record")
    if a.continenti:
        df = df[df["continent"].isin(a.continenti)].reset_index(drop=True)
        print(f"Dopo il filtro sui continenti {a.continenti}: {len(df)} record")
    df = prepara(df, a.ripara_excel, a.max_incertezza)
    print("Stato coordinate:", df["coord_stato"].value_counts().to_dict())
    if (df["coord_stato"] == "corrotta").any():
        print("ATTENZIONE: coordinate senza virgola decimale (tipico di un file passato da Excel).\n"
              "  Usa il file originale scaricato da GBIF, oppure prova --ripara-excel.")
    df = calcola_tessera(df)
    df["cella_id"] = [None if pd.isna(t) else f"{t}_{int(r):04d}_{int(c):04d}"
                      for t, r, c in zip(df["tessera"], df["riga"], df["colonna"])]

    disponibili = anni_disponibili()
    print(f"Anni disponibili su LAADS: {disponibili[0]}-{disponibili[-1]}")
    disponibili = scegli_anni(a.anni, disponibili)
    if a.anni:
        print(f"Anni misurati: {disponibili}")

    def anno_luce(anno):
        if pd.isna(anno):
            return None
        anno = int(anno)
        if anno in disponibili:
            return anno
        return min(disponibili, key=lambda x: abs(x - anno)) if a.anno_vicino else None

    df["anno_luce"] = pd.array([anno_luce(x) for x in df["anno"]], dtype="Int64")

    # --- tabella delle misure di luce: una riga per (cella, anno) -------------------------
    celle = (df.loc[df["cella_id"].notna(), ["cella_id", "tessera", "riga", "colonna"]]
             .drop_duplicates("cella_id"))
    if a.tutti_gli_anni:
        misure = celle.merge(pd.DataFrame({"anno": disponibili}), how="cross")
    else:
        misure = (df.loc[df["cella_id"].notna() & df["anno_luce"].notna(),
                         ["cella_id", "tessera", "riga", "colonna", "anno_luce"]]
                  .drop_duplicates().rename(columns={"anno_luce": "anno"}))
    misure = misure.reset_index(drop=True)
    misure["anno"] = misure["anno"].astype(int)
    misure["riga"] = misure["riga"].astype(int)
    misure["colonna"] = misure["colonna"].astype(int)
    hv = misure["tessera"].str.extract(r"h(\d\d)v(\d\d)").astype(int)
    misure["lat_centro"] = 90 - hv[1] * GRADI_TESSERA - (misure["riga"] + 0.5) * GRADI_PIXEL
    misure["lon_centro"] = hv[0] * GRADI_TESSERA - 180 + (misure["colonna"] + 0.5) * GRADI_PIXEL
    misure["luce_nw_cm2_sr"] = np.nan
    misure["luce_qualita"] = np.nan
    misure["luce_n_osservazioni"] = np.nan
    misure["luce_stato"] = "da_calcolare"

    out = Path(a.cartella_output); out.mkdir(parents=True, exist_ok=True)
    parziale = out / "luce_celle.parziale.csv"          # risultati gia' calcolati (checkpoint)
    completati_file = out / "luce_celle.completati.txt"  # elenco anno,tessera gia' elaborati
    fatti = set()
    if not a.solo_controllo and parziale.exists() and completati_file.exists():
        p0 = pd.read_csv(parziale).drop_duplicates(["cella_id", "anno"], keep="last")
        misure = misure.merge(p0, on=["cella_id", "anno"], how="left", suffixes=("", "_p"))
        for c in ("luce_nw_cm2_sr", "luce_qualita", "luce_n_osservazioni"):
            misure[c] = misure[c + "_p"].combine_first(misure[c])
        misure["luce_stato"] = misure["luce_stato_p"].fillna(misure["luce_stato"])
        misure = misure.drop(columns=[c for c in misure.columns if c.endswith("_p")])
        fatti = {(int(r.split(",")[0]), r.split(",")[1]) for r in completati_file.read_text().split()}
        print(f"Ripresa: {len(fatti)} file gia' elaborati in una esecuzione precedente")

    fallite = []
    piano, totale = [], 0
    for (anno, tessera), gruppo in misure.groupby(["anno", "tessera"]):
        voce = file_dell_anno(int(anno)).get(tessera)
        if voce is None:
            misure.loc[gruppo.index, "luce_stato"] = "tessera_assente"
        elif (int(anno), tessera) not in fatti:
            piano.append((int(anno), tessera, voce[0], voce[1])); totale += voce[1]
    print(f"{len(celle)} celle distinte, {len(misure)} misure da fare")
    print(f"Servono {len(piano)} file (anno + tessera), circa {totale / 1e9:.1f} GB")

    if not a.solo_controllo:
        if not a.token:
            sys.exit("Manca il token: usa --token oppure la variabile LAADS_TOKEN.")
        cartella = Path(a.cartella_h5); cartella.mkdir(parents=True, exist_ok=True)
        for i, (anno, tessera, nome, dimensione) in enumerate(piano, 1):
            print(f"[{i}/{len(piano)}] {anno} {tessera} ({dimensione / 1e6:.0f} MB)")
            idx = misure[(misure["anno"] == anno) & (misure["tessera"] == tessera)].index
            risultato = None
            for tentativo in (1, 2, 3):
                percorso = scarica(anno, nome, dimensione, cartella, a.token)
                try:
                    risultato = leggi_pixel(percorso, misure.loc[idx, "riga"].values,
                                            misure.loc[idx, "colonna"].values)
                    break
                except (OSError, RuntimeError) as e:       # file .h5 danneggiato o incompleto
                    print(f"   file illeggibile ({e}): lo cancello e lo riscarico "
                          f"(tentativo {tentativo}/3)")
                    percorso.unlink(missing_ok=True)
            if risultato is None:                          # non e' stato possibile leggerlo
                print(f"   ATTENZIONE: {nome} resta illeggibile, passo al prossimo")
                misure.loc[idx, "luce_stato"] = "file_illeggibile"
                fallite.append((anno, tessera))
                continue                                   # non lo segno come completato
            registra_manifest(cartella, anno, tessera, nome, dimensione)
            luce, qual, n = risultato
            misure.loc[idx, "luce_nw_cm2_sr"] = luce
            misure.loc[idx, "luce_qualita"] = qual
            misure.loc[idx, "luce_n_osservazioni"] = n
            misure.loc[idx, "luce_stato"] = np.where(np.isnan(luce), "nessun_dato", "ok")
            misure.loc[idx, ["cella_id", "anno", "luce_nw_cm2_sr", "luce_qualita",
                             "luce_n_osservazioni", "luce_stato"]].to_csv(
                parziale, mode="a", header=not parziale.exists(), index=False)
            with open(completati_file, "a") as f:
                f.write(f"{anno},{tessera}\n")
            if a.elimina_h5:
                percorso.unlink(missing_ok=True)
        if fallite:
            print(f"\nATTENZIONE: {len(fallite)} file non letti: {fallite}\n"
                  "Rilancia lo stesso comando per riprovare solo quelli.")

    # --- tabella delle osservazioni ---------------------------------------------------------
    df["coord_affidabile"] = (df["coord_stato"] == "ok") & ~df["incertezza_alta"].fillna(False).astype(bool)
    osservazioni = df.drop(columns=["h", "v", "incertezza_alta"])
    prima = ["decimalLatitude", "decimalLongitude", "coord_stato", "coord_affidabile", "anno",
             "incertezza_m", "tessera", "riga", "colonna", "cella_id", "anno_luce"]
    osservazioni = osservazioni[[c for c in osservazioni.columns if c not in prima] + prima]

    out = Path(a.cartella_output); out.mkdir(parents=True, exist_ok=True)
    scrivi(osservazioni, out / "osservazioni.csv", a.per_excel)
    scrivi(misure, out / "luce_celle.csv", a.per_excel)
    if a.anche_unito:
        m = misure.rename(columns={"anno": "anno_luce"})[
            ["cella_id", "anno_luce", "luce_nw_cm2_sr", "luce_qualita", "luce_n_osservazioni", "luce_stato"]]
        m["anno_luce"] = m["anno_luce"].astype("Int64")
        unito = osservazioni.merge(m, on=["cella_id", "anno_luce"], how="left")
        unito["luce_stato"] = unito["luce_stato"].fillna("senza_misura")
        unito["affidabile_luce"] = (unito["luce_stato"] == "ok") & unito["coord_affidabile"]
        scrivi(unito, out / "lucciole_con_luce.csv", a.per_excel)
    if not a.solo_controllo and not fallite:
        parziale.unlink(missing_ok=True); completati_file.unlink(missing_ok=True)
    print("Stato misure di luce:", misure["luce_stato"].value_counts().to_dict())
    print("Osservazioni senza cella (coordinate mancanti o corrotte):", int(df["cella_id"].isna().sum()))
    print("Osservazioni senza anno su LAADS:", int(df["anno_luce"].isna().sum()))


if __name__ == "__main__":
    main()