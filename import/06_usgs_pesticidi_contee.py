#!/usr/bin/env python3
"""
Acquisizione delle stime USGS dell'uso agricolo di pesticidi per contea
(Stati Uniti contigui), 1992-2019.

Fonte: USGS Pesticide National Synthesis Project
  https://water.usgs.gov/nawqa/pnsp/usage/maps/county-level
Licenza: pubblico dominio (U.S. Government work).

I dati sono distribuiti in rilasci diversi:
  1992-2012          un file TXT per anno sul sito del NAWQA
  2013-2017 (v2.0)   ScienceBase, DOI 10.5066/P9F2SRYH
  2018 (preliminare) ScienceBase, DOI 10.5066/P920L09S
  2019 (preliminare) ScienceBase, DOI 10.5066/P9EDTHQL
Per i rilasci ScienceBase lo script segue il DOI, legge l'elenco dei file dal
servizio JSON di ScienceBase e scarica tutti i file allegati (tabelle e metadati).

Da documentare:
  - dal 2015 le stime non includono i semi conciati (trattamenti delle sementi);
  - 2018 e 2019 sono preliminari: l'USGS prevede le stime definitive 2018-2022
    per dicembre 2026, da integrare quando saranno pubblicate;
  - il numero di composti stimati varia da un anno all'altro.

Uso:
  python scripts/06_usgs_pesticidi_contee.py            # scarica e scrive il manifest
  python scripts/06_usgs_pesticidi_contee.py verifica   # controlla gli sha256
Output: raw/usgs_pesticidi/  +  manifest.json
"""
import json, re, sys, time, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import RAW, USER_AGENT, scarica, scrivi_manifest, verifica_manifest

CARTELLA = RAW / "usgs_pesticidi"
BASE_TXT = "https://water.usgs.gov/nawqa/pnsp/usage/maps/county-level/PesticideUseEstimates/EPest.county.estimates.{anno}.txt"
RILASCI_DOI = [
    {"doi": "10.5066/P9F2SRYH", "periodo": "2013-2017", "stato": "definitivo (ver. 2.0, maggio 2020)"},
    {"doi": "10.5066/P920L09S", "periodo": "2018", "stato": "preliminare"},
    {"doi": "10.5066/P9EDTHQL", "periodo": "2019", "stato": "preliminare"},
]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def destinazione_doi(doi):
    """Legge dove punta il DOI senza aprire la pagina di destinazione."""
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        opener.open(urllib.request.Request(f"https://doi.org/{doi}", method="HEAD",
                                           headers={"User-Agent": USER_AGENT}), timeout=60)
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            return e.headers["Location"]
        raise
    return None


def file_sciencebase(doi):
    """Trova l'item ScienceBase del DOI e restituisce (id_item, titolo, elenco dei file) dal servizio JSON."""
    dest = destinazione_doi(doi) or ""
    m = re.search(r"([0-9a-f]{24})", dest)
    if not m:
        raise RuntimeError(f"il DOI punta a {dest!r}, non riconosco l'item ScienceBase")
    item = m.group(1)
    req = urllib.request.Request(f"https://www.sciencebase.gov/catalog/item/{item}?format=json",
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        dati = json.load(r)
    files = [{"nome": f["name"], "url": f["url"], "dimensione": f.get("size")} for f in dati.get("files", [])]
    if not files:
        raise RuntimeError(f"nessun file elencato nell'item {item}")
    return item, dati.get("title"), files


def file_manuali(cartella):
    """File messi a mano nella cartella del rilascio (piano di riserva se ScienceBase rifiuta lo script)."""
    return sorted(p for p in cartella.glob("*") if p.is_file() and not p.name.endswith(".parziale"))


def scarica_con_tentativi(url, dest, tentativi=3):
    for i in range(1, tentativi + 1):
        try:
            return scarica(url, dest)
        except Exception as e:
            print(f"\n  tentativo {i} fallito: {e}")
            if i == tentativi:
                raise
            time.sleep(10 * i)


if __name__ == "__main__":
    if sys.argv[1:] == ["verifica"]:
        verifica_manifest(CARTELLA)
        sys.exit()
    info = []
    print("Rilascio 1992-2012 (un file per anno)")
    for anno in range(1992, 2013):
        url = BASE_TXT.format(anno=anno)
        p = scarica_con_tentativi(url, CARTELLA / "1992-2012" / f"EPest.county.estimates.{anno}.txt")
        info.append({"url": url, "file": p, "periodo": str(anno), "rilascio": "1992-2012 (DS 752 e DS 907)"})
    mancanti = []
    for r in RILASCI_DOI:
        print(f"Rilascio {r['periodo']} ({r['stato']}), DOI {r['doi']}")
        cartella_r = CARTELLA / r["periodo"]
        try:
            item, titolo, files = file_sciencebase(r["doi"])
            for f in files:
                p = scarica_con_tentativi(f["url"], cartella_r / f["nome"])
                info.append({"url": f["url"], "file": p, "periodo": r["periodo"], "rilascio": titolo,
                             "doi": r["doi"], "sciencebase_item": item, "stato": r["stato"]})
        except Exception as e:
            manuali = file_manuali(cartella_r)
            if manuali:
                print(f"  ScienceBase non raggiungibile dallo script ({e}); uso i file scaricati a mano:")
                for p in manuali:
                    print(f"    {p.name}")
                    info.append({"url": f"https://doi.org/{r['doi']} (download manuale dal browser)", "file": p,
                                 "periodo": r["periodo"], "doi": r["doi"], "stato": r["stato"]})
            else:
                print(f"  ScienceBase ha rifiutato la richiesta automatica ({e}).")
                mancanti.append(r)
    if mancanti:
        print("\nScarica a mano dal browser i file di questi rilasci (tabelle .txt/.zip e metadati .xml)")
        print("e salvali nella cartella indicata, poi rilancia lo script:")
        for r in mancanti:
            print(f"  https://doi.org/{r['doi']}  ->  {(CARTELLA / r['periodo']).relative_to(CARTELLA.parent.parent)}")
            (CARTELLA / r["periodo"]).mkdir(parents=True, exist_ok=True)
        sys.exit(1)
    scrivi_manifest(
        CARTELLA, "USGS - Estimated annual agricultural pesticide use for counties of the conterminous United States", info,
        pagina_origine="https://water.usgs.gov/nawqa/pnsp/usage/maps/county-level",
        licenza="pubblico dominio (U.S. Government work)",
        copertura_temporale="1992-2019",
        note="Dal 2015 esclusi i semi conciati; 2018-2019 preliminari (definitivi 2018-2022 previsti per dicembre 2026); "
             "numero di composti variabile negli anni; stime basse (EPEST-LOW) e alte (EPEST-HIGH).")
