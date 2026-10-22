#!/usr/bin/env python3
"""
Download dal Water Quality Portal (WQP) delle misure di pesticidi nelle acque degli
Stati Uniti, 1990-2025, e delle relative stazioni di monitoraggio.

Servizio: WQP "legacy" (formato WQX 2.2), https://www.waterqualitydata.us
  - contiene i dati di EPA e agenzie statali (STORET) fino ad oggi;
  - NON contiene i dati USGS (NWIS) aggiunti dopo l'11 marzo 2024 (limite da dichiarare).
Filtri: characteristicType = "Organics, Pesticide", sampleMedia = Water, countrycode = US.
Ricognizione dei volumi: scripts/07_wqp_ricognizione.py (21,6 milioni di misure attese).

Organizzazione: una richiesta per stato e per periodo, cosi' ogni file resta gestibile;
se una richiesta fallisce si ripete solo quella. Lo script si puo' interrompere e
rilanciare: i file gia' completi non vengono riscaricati.

Uso:
  python scripts/08_wqp_download.py            # scarica tutto (alcune ore)
  python scripts/08_wqp_download.py CA FL      # solo alcuni stati
  python scripts/08_wqp_download.py verifica   # controlla gli sha256 del manifest
Output:
  raw/wqp/stazioni/<STATO>.zip                  stazioni con coordinate
  raw/wqp/risultati/<STATO>_<anni>.zip          misure
  raw/wqp/manifest.json
"""
import csv, io, json, sys, time, urllib.parse, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import RAW, USER_AGENT, scarica, scrivi_manifest, verifica_manifest

CARTELLA = RAW / "wqp"
WQP = "https://www.waterqualitydata.us/data"
TIPI = "Organics, Pesticide"
PERIODI = [("1990", "1999"), ("2000", "2009"), ("2010", "2019"), ("2020", "2025")]
STATI = {"01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
         "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
         "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
         "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
         "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
         "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY"}


def url_wqp(servizio, fips, inizio, fine):
    params = {"countrycode": "US", "statecode": f"US:{fips}", "characteristicType": TIPI, "sampleMedia": "Water",
              "startDateLo": f"01-01-{inizio}", "startDateHi": f"12-31-{fine}", "mimeType": "csv", "zip": "yes"}
    return f"{WQP}/{servizio}/search?" + urllib.parse.urlencode(params)


def zip_valido(p):
    try:
        with zipfile.ZipFile(p) as z:
            return z.testzip() is None and len(z.namelist()) > 0
    except zipfile.BadZipFile:
        return False


def scarica_zip(url, dest, tentativi=3):
    """Scarica e controlla che sia uno ZIP integro; altrimenti riprova."""
    for i in range(1, tentativi + 1):
        try:
            p = scarica(url, dest, sovrascrivi=(i > 1), timeout=900)
            if zip_valido(p):
                return p
            print(f"\n  file non valido (tentativo {i})")
        except Exception as e:
            print(f"\n  tentativo {i} fallito: {e}")
        if dest.exists():
            dest.replace(dest.with_suffix(".non_valido"))
        time.sleep(30 * i)
    return None


def scarica_stazioni(fips, sigla):
    """Elenco delle stazioni dello stato. Se la richiesta unica viene interrotta dal server
    (succede per alcuni stati), si chiede l'elenco per periodi: i duplicati si tolgono in pulizia."""
    cartella = CARTELLA / "stazioni"
    unico = cartella / f"{sigla}.zip"
    parti = [cartella / f"{sigla}_{a}-{b}.zip" for a, b in PERIODI]
    if (unico.exists() and zip_valido(unico)) or all(p.exists() and zip_valido(p) for p in parti):
        return True
    if not any(p.exists() for p in parti):
        if scarica_zip(url_wqp("Station", fips, 1990, 2025), unico, tentativi=2):
            return True
        print("  elenco unico non riuscito: provo per periodi")
    if stazioni_per_identificativo_complete(sigla):
        return True
    ok = True
    for (a, b), p in zip(PERIODI, parti):
        if not (p.exists() and zip_valido(p)) and not scarica_zip(url_wqp("Station", fips, a, b), p):
            ok = False
            break
    if ok:
        return True
    for p in parti:                                   # periodi incompleti: non servono
        if p.exists():
            p.replace(p.with_suffix(".non_valido"))
    print("  elenco per periodi non riuscito: chiedo le stazioni per identificativo")
    return scarica_stazioni_per_identificativo(sigla)


LOTTO = 200          # identificativi per richiesta


def identificativi_dalle_misure(sigla):
    ids = set()
    for p in sorted((CARTELLA / "risultati").glob(f"{sigla}_*.zip")):
        with zipfile.ZipFile(p) as z:
            with z.open(z.namelist()[0]) as f:
                for riga in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                    ids.add(riga["MonitoringLocationIdentifier"])
    return sorted(ids)


def stazioni_per_identificativo_complete(sigla):
    indice = CARTELLA / "stazioni" / f"{sigla}_per_identificativo.json"
    if not indice.exists():
        return False
    lotti = json.loads(indice.read_text(encoding="utf-8"))["lotti"]
    return all(zip_valido(CARTELLA / "stazioni" / l["file"]) for l in lotti)


def scarica_stazioni_per_identificativo(sigla):
    """Piano di riserva: identificativi presi dai file delle misure, richiesti a lotti con POST."""
    ids = identificativi_dalle_misure(sigla)
    lotti, ok = [], True
    url = f"{WQP}/Station/search?" + urllib.parse.urlencode({"mimeType": "csv", "zip": "yes"})
    for i in range(0, len(ids), LOTTO):
        n = i // LOTTO + 1
        dest = CARTELLA / "stazioni" / f"{sigla}_id_{n:03d}.zip"
        lotti.append({"file": dest.name, "identificativi": ids[i:i + LOTTO]})
        if dest.exists() and zip_valido(dest):
            continue
        corpo = json.dumps({"siteid": ids[i:i + LOTTO]}).encode()
        for t in range(1, 4):
            try:
                req = urllib.request.Request(url, data=corpo, method="POST",
                                             headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=600) as r, open(dest, "wb") as out:
                    out.write(r.read())
                if zip_valido(dest):
                    print(f"  lotto {n}: {len(ids[i:i + LOTTO])} stazioni")
                    break
                print(f"  lotto {n}: file non valido (tentativo {t})")
            except Exception as e:
                print(f"  lotto {n}: tentativo {t} fallito: {e}")
            if dest.exists():
                dest.replace(dest.with_suffix(".non_valido"))
            time.sleep(20 * t)
        else:
            ok = False
    (CARTELLA / "stazioni" / f"{sigla}_per_identificativo.json").write_text(
        json.dumps({"stato": sigla, "metodo": "POST Station/search con siteid, identificativi presi dai file delle misure",
                    "url": url, "lotti": lotti}, indent=1), encoding="utf-8")
    return ok


def conteggi_attesi():
    f = CARTELLA / "ricognizione" / "conteggi_per_stato.csv"
    if not f.exists():
        return {}
    return {r["stato"]: int(r.get("total-result-count") or 0)
            for r in csv.DictReader(open(f, encoding="utf-8")) if r["servizio"] == "legacy"}


def main(stati_scelti):
    attesi = conteggi_attesi()
    falliti, t0 = [], time.time()
    stati = {f: s for f, s in STATI.items() if not stati_scelti or s in stati_scelti}
    for n, (fips, sigla) in enumerate(stati.items(), 1):
        if attesi and attesi.get(sigla, 1) == 0:
            print(f"[{n}/{len(stati)}] {sigla}: nessuna misura attesa, salto")
            continue
        atteso = attesi.get(sigla)
        print(f"[{n}/{len(stati)}] {sigla}  (misure attese: {f'{atteso:,}'.replace(',', '.') if atteso is not None else '?'})")
        if not scarica_stazioni(fips, sigla):
            falliti.append(f"{sigla} stazioni")
        for inizio, fine in PERIODI:
            dest = CARTELLA / "risultati" / f"{sigla}_{inizio}-{fine}.zip"
            if dest.exists() and zip_valido(dest):
                continue
            if not scarica_zip(url_wqp("Result", fips, inizio, fine), dest):
                falliti.append(f"{sigla} {inizio}-{fine}")
        print(f"  tempo trascorso: {(time.time() - t0) / 60:.0f} min")

    if falliti:
        print("\nRichieste non riuscite (rilancia lo script per riprovare solo queste):")
        for f in falliti:
            print("  ", f)
        sys.exit(1)

    print("\nTutti i file presenti: calcolo il manifest (sha256 di tutti i file, qualche minuto)")
    info = []
    for p in sorted((CARTELLA / "stazioni").glob("*.zip")):
        sigla, _, resto = p.stem.partition("_")
        if resto.startswith("id_"):
            info.append({"url": f"{WQP}/Station/search (POST, siteid: vedi stazioni/{sigla}_per_identificativo.json)",
                         "file": p, "tipo": "stazioni", "stato": sigla, "lotto": resto})
            continue
        fips = {v: k for k, v in STATI.items()}[sigla]
        inizio, fine = resto.split("-") if resto else ("1990", "2025")
        info.append({"url": url_wqp("Station", fips, inizio, fine), "file": p, "tipo": "stazioni", "stato": sigla,
                     "periodo": f"{inizio}-{fine}"})
    for p in sorted((CARTELLA / "risultati").glob("*.zip")):
        sigla, anni = p.stem.split("_")
        fips = {v: k for k, v in STATI.items()}[sigla]
        inizio, fine = anni.split("-")
        info.append({"url": url_wqp("Result", fips, inizio, fine), "file": p, "tipo": "misure", "stato": sigla, "periodo": anni})
    scrivi_manifest(
        CARTELLA, "Water Quality Portal (USGS, EPA, National Water Quality Monitoring Council) - servizio WQX 2.2", info,
        pagina_origine="https://www.waterqualitydata.us",
        licenza="dati pubblici del governo USA; citazione richiesta (National Water Quality Monitoring Council)",
        filtri={"characteristicType": TIPI, "sampleMedia": "Water", "countrycode": "US", "anni": "1990-2025"},
        citazione=f"National Water Quality Monitoring Council (2026). Water Quality Portal. "
                  f"https://doi.org/10.5066/P9QRKUVJ (accesso {datetime.now(timezone.utc):%Y-%m-%d})",
        note="Servizio legacy WQX 2.2: non include i dati USGS (NWIS) aggiunti dopo l'11 marzo 2024.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["verifica"]:
        verifica_manifest(CARTELLA)
    else:
        main({a.upper() for a in args})
