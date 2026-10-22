#!/usr/bin/env python3
"""
Acquisizione dei dati del Canadian Water Monitoring Program for Pesticides (CWMPP):
pesticidi misurati in acque superficiali e sotterranee del Canada (Health Canada - PMRA,
pubblicati da Environment and Climate Change Canada).

Pagina: https://data-donnees.az.ec.gc.ca/data/sites/assess/Canadian-Water-Monitoring-Program-for-Pesticides-(CWMPP)-Data
Licenza: Open Government Licence - Canada.
Copertura: fase pilota (2 anni) e programma completo dal 2024: dato recente, non serie storica.

La pagina e' un'applicazione JavaScript: lo script prova a scaricare i file dal servizio
di download del portale ECCC. Se il portale rifiuta, scarica i file a mano dal browser
nella cartella indicata e rilancia: lo script li registra nel manifest.

Uso:
  python scripts/10_cwmpp_download.py            # scarica e scrive il manifest
  python scripts/10_cwmpp_download.py verifica   # controlla gli sha256
Output: raw/cwmpp/  +  manifest.json
"""
import sys, time, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import RAW, scarica, scrivi_manifest, verifica_manifest

CARTELLA = RAW / "cwmpp"
PAGINA = "https://data-donnees.az.ec.gc.ca/data/sites/assess/Canadian-Water-Monitoring-Program-for-Pesticides-(CWMPP)-Data"
PERCORSO = "/sites/assess/Canadian-Water-Monitoring-Program-for-Pesticides-(CWMPP)-Data/"
FILE = [
    ("Disclaimer_avis-exclusion-de-responsabilite.txt", "condizioni d'uso"),
    ("Water-Qual-Eau-TableDescriptions_PMRA-ARLA.csv", "descrizione delle tabelle e delle colonne"),
    ("Water-Qual-Eau-VariableInfo_PMRA-ARLA.csv", "descrizione delle variabili (sostanze, unita')"),
    ("Water-Qual-Eau-Sites_PMRA-ARLA.csv", "siti di campionamento con coordinate"),
    ("Water-Qual-Eau_PMRA-ARLA_Pilot-Pilote.csv", "misure della fase pilota"),
    ("Water-Qual-Eau_PMRA-ARLA_2024.csv", "misure 2024"),
]


def url_file(nome):
    # servizio di download del portale dati ECCC
    return "https://data-donnees.az.ec.gc.ca/api/file?path=" + urllib.parse.quote(PERCORSO + nome, safe="")


def file_valido(p):
    """Il portale potrebbe restituire una pagina HTML invece del file."""
    with open(p, "rb") as f:
        inizio = f.read(200).lstrip().lower()
    return not (inizio.startswith(b"<!doctype html") or inizio.startswith(b"<html"))


if __name__ == "__main__":
    if sys.argv[1:] == ["verifica"]:
        verifica_manifest(CARTELLA)
        sys.exit()
    CARTELLA.mkdir(parents=True, exist_ok=True)
    info, mancanti = [], []
    for nome, descr in FILE:
        dest = CARTELLA / nome
        if dest.exists() and file_valido(dest):
            origine = "gia' presente"
        else:
            try:
                if dest.exists():
                    dest.unlink()
                scarica(url_file(nome), dest)
                if not file_valido(dest):
                    dest.replace(dest.with_suffix(".non_valido"))
                    raise RuntimeError("il portale ha restituito una pagina web invece del file")
                origine = "script"
            except Exception as e:
                print(f"  {nome}: download non riuscito ({e})")
                mancanti.append(nome)
                time.sleep(2)
                continue
        print(f"  {nome}: ok ({origine})")
        info.append({"url": url_file(nome), "file": dest, "descrizione": descr})
    if mancanti:
        print(f"\nScarica a mano dalla pagina {PAGINA}\nquesti file e mettili in {CARTELLA}, poi rilancia lo script:")
        for n in mancanti:
            print("  ", n)
        sys.exit(1)
    scrivi_manifest(CARTELLA, "Canadian Water Monitoring Program for Pesticides (Health Canada PMRA / ECCC)", info,
                    pagina_origine=PAGINA, licenza="Open Government Licence - Canada",
                    note="Programma recente (pilota + 2024): dato attuale, non serie storica; i siti cambiano di anno in anno.")
