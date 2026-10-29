#!/usr/bin/env python3
"""
Acquisizione dei dati sul turismo (pressione "turismo" nelle celle).

Tre componenti:
  1. Europa: notti trascorse in strutture ricettive per regione NUTS2 (Eurostat tour_occ_nin2),
     scaricabili via API in modo automatico.
  2. USA: visite annuali dei parchi nazionali (National Park Service). Il sito delle
     statistiche e' uno strumento di interrogazione: il CSV si esporta A MANO e si copia in
     raw/turismo/nps_visite.csv. Lo script lo registra nel manifest (data e sha256).
  3. Elenco a mano delle zone note per le lucciole (USA ed Europa): raw/turismo/zone_lucciole_note.csv
     con colonne: zona, paese, lat, lon, fonte, url_fonte. Se manca, lo script crea il modello.

DA VERIFICARE prima dell'uso: codice del dataset Eurostat, URL e licenza di ogni fonte.

Uso:
  python 10_turismo_download.py
"""
import sys
from pathlib import Path

from comune import RAW, scarica, scrivi_manifest

CARTELLA = RAW / "turismo"

# DA VERIFICARE: indirizzo dell'API Eurostat (formato SDMX-CSV) e codice del dataset.
EUROSTAT_URL = ("https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/"
                "tour_occ_nin2?format=SDMX-CSV")

MODELLO_ZONE = "zona,paese,lat,lon,fonte,url_fonte\n"


def main():
    CARTELLA.mkdir(parents=True, exist_ok=True)
    file_info = []

    # 1. Eurostat: automatico
    euro = scarica(EUROSTAT_URL, CARTELLA / "eurostat_tour_occ_nin2.csv")
    file_info.append({"url": EUROSTAT_URL, "file": euro,
                      "descrizione": "Notti in strutture ricettive per regione NUTS2",
                      "licenza": "da verificare (Eurostat: riuso con citazione)"})

    # 2. NPS: manuale
    nps = CARTELLA / "nps_visite.csv"
    if nps.exists():
        file_info.append({"url": "https://irma.nps.gov/STATS/ (esportazione manuale)", "file": nps,
                          "descrizione": "Visite annuali per parco nazionale",
                          "licenza": "da verificare (dati federali USA)"})
    else:
        print("ATTENZIONE: manca raw/turismo/nps_visite.csv (esportazione manuale dal sito NPS).")

    # 3. Zone note: manuale
    zone = CARTELLA / "zone_lucciole_note.csv"
    if not zone.exists():
        zone.write_text(MODELLO_ZONE, encoding="utf-8")
        print(f"Creato il modello da compilare: {zone}")
    else:
        file_info.append({"url": "compilato a mano, fonti nel file", "file": zone,
                          "descrizione": "Zone note per le lucciole (USA ed Europa)",
                          "licenza": "lavoro del gruppo"})

    scrivi_manifest(CARTELLA, "Turismo (Eurostat, NPS, elenco manuale)", file_info,
                    note="Il turismo porta anche piu' osservatori: leggere sempre insieme alla quota di lucciole.")


if __name__ == "__main__":
    sys.exit(main())