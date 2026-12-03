#!/usr/bin/env python3
"""
Ricognizione del Water Quality Portal (WQP) prima del download dei pesticidi misurati
nelle acque degli Stati Uniti: NON scarica le misure, chiede solo QUANTE sono.

Per ogni stato invia una richiesta HEAD e legge dalle intestazioni HTTP i conteggi
(misure e stazioni, totali e per fornitore: NWIS = USGS, STORET = EPA e agenzie statali).

Interroga due versioni del servizio:
  - legacy (formato WQX 2.2): https://www.waterqualitydata.us/data/Result/search
    NON contiene i dati USGS aggiunti dopo l'11 marzo 2024;
  - WQX 3.0 (beta):          https://www.waterqualitydata.us/wqx3/Result/search
    contiene anche i dati USGS recenti, con nomi dei campi diversi.
Il confronto serve a scegliere da quale servizio scaricare.

Filtri: gruppi di sostanze del vocabolario WQP che contengono "pesticide",
campioni d'acqua, anni 1990-2025.

Uso:   python scripts/07_wqp_ricognizione.py
Output: raw/wqp/ricognizione/conteggi_per_stato.csv  e  tipi_caratteristica.json
Durata: da qualche minuto a mezz'ora (i conteggi sono calcolati dal server).
"""
import csv, json, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import RAW, USER_AGENT

CARTELLA = RAW / "wqp" / "ricognizione"
WQP = "https://www.waterqualitydata.us"
SERVIZI = {"legacy": f"{WQP}/data/Result/search", "wqx3": f"{WQP}/wqx3/Result/search"}
# Stati USA + DC (codici FIPS); Alaska e Hawaii inclusi, filtrati dopo con le celle
STATI = {"01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
         "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
         "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
         "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
         "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
         "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY"}


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def tipi_pesticidi():
    dati = get_json(f"{WQP}/Codes/characteristictype?mimeType=json")
    (CARTELLA / "tipi_caratteristica.json").write_text(json.dumps(dati, indent=1, ensure_ascii=False), encoding="utf-8")
    valori = [c["value"] for c in dati.get("codes", [])]
    scelti = [v for v in valori if "pesticide" in v.lower()]
    print("Gruppi di sostanze disponibili:", len(valori))
    print("Gruppi scelti (contengono 'pesticide'):", scelti)
    if not scelti:
        sys.exit("Nessun gruppo con 'pesticide': controlla tipi_caratteristica.json e indica a mano i gruppi giusti.")
    return scelti


def conta(servizio, fips, tipi):
    params = {"countrycode": "US", "statecode": f"US:{fips}", "characteristicType": ";".join(tipi),
              "sampleMedia": "Water", "startDateLo": "01-01-1990", "startDateHi": "12-31-2025", "mimeType": "csv"}
    if servizio == "wqx3":
        params["dataProfile"] = "basicPhysChem"
    url = SERVIZI[servizio] + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            h = {k.lower(): v for k, v in r.headers.items()}
        esito = "ok"
    except urllib.error.HTTPError as e:
        h, esito = {k.lower(): v for k, v in e.headers.items()}, f"HTTP {e.code}"
    except Exception as e:
        h, esito = {}, f"errore: {e}"
    conteggi = {k: v for k, v in h.items() if k.endswith("-count")}
    return esito, round(time.time() - t0, 1), conteggi


def main():
    CARTELLA.mkdir(parents=True, exist_ok=True)
    tipi = tipi_pesticidi()
    out = CARTELLA / "conteggi_per_stato.csv"
    righe, chiavi = [], set()
    for servizio in SERVIZI:
        print(f"\nServizio {servizio}")
        for fips, sigla in STATI.items():
            esito, sec, c = conta(servizio, fips, tipi)
            righe.append({"servizio": servizio, "stato": sigla, "fips": fips, "esito": esito, "secondi": sec, **c})
            chiavi |= set(c)
            print(f"  {sigla}: {esito:8s} misure={c.get('total-result-count', '?'):>10}  stazioni={c.get('total-site-count', '?'):>7}  ({sec}s)")
            if servizio == "legacy" and sigla == "AL" and not c:
                print("  Attenzione: nessun conteggio nelle intestazioni. Intestazioni ricevute salvate nel CSV.")
    campi = ["servizio", "stato", "fips", "esito", "secondi"] + sorted(chiavi)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campi)
        w.writeheader()
        w.writerows(righe)
    meta = {"data": datetime.now(timezone.utc).isoformat(timespec="seconds"), "gruppi_sostanze": tipi,
            "filtri": "sampleMedia=Water, 1990-01-01..2025-12-31, countrycode=US", "servizi": SERVIZI}
    (CARTELLA / "ricognizione.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    for servizio in SERVIZI:
        tot = sum(int(r.get("total-result-count", 0) or 0) for r in righe if r["servizio"] == servizio)
        print(f"\nTotale misure {servizio}: {tot:,}".replace(",", "."))
    print(f"Risultati in {out}")


if __name__ == "__main__":
    main()
