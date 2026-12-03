#!/usr/bin/env python3
"""
Acquisizione di EEA Waterbase - Water Quality ICM, 2026 (copertura 1900-2025)
e dell'elenco ufficiale EEA delle sostanze dell'indicatore sui pesticidi.

Fonte: https://sdi.eea.europa.eu/catalogue/srv/api/records/82e194cc-2506-411c-b341-9eb50b6ad5e0
Licenza: CC BY 4.0 (European Environment Agency).

Il dataset e' diviso in tabelle che NON si sovrappongono: alcuni paesi inviano le
singole misure (DisaggregatedData), altri solo le medie annuali (AggregatedData).
Servono quindi entrambe. AggregatedDataByWaterBody e' quasi solo storica e non si usa.

Uso:
  python scripts/04_waterbase_download.py            # scarica (~1,7 GB) e scrive il manifest
  python scripts/04_waterbase_download.py verifica   # controlla gli sha256

Output: raw/waterbase/*  +  raw/waterbase/manifest.json
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comune import RAW, scarica, scrivi_manifest, verifica_manifest

CARTELLA = RAW / "waterbase"
BASE = "https://sdi.eea.europa.eu/webdav/datastore/public/eea_t_waterbase-water-quality-icm-2026_p_1900-2025_v01_r00/"
FILE = [
    # (nome del file, descrizione)
    ("README.md", "descrizione del dataset"),
    ("Waterbase_-_Water_Quality_ICM_2026_metadata_82e194cc-2506-411c-b341-9eb50b6ad5e0.xml", "metadati ISO del dataset"),
    ("WISE6_dataset_definition.zip", "definizione delle colonne di tutte le tabelle"),
    ("WISE6_SpatialObjects_DerivedData-csv.zip", "stazioni di monitoraggio con coordinate"),
    ("WISE6_AggregatedData-csv.zip", "medie annuali per stazione e sostanza (paesi che non inviano le singole misure)"),
    ("WISE6_DisaggregatedData-csv.zip", "singole misure per campione (file principale, ~1,5 GB)"),
]
ALLEGATO_EEA = {
    "url": "https://water.europa.eu/freshwater/europe-freshwater/pesticides/documentation/annexes_methodology_pesticides_indicator.xlsx/@@display-file/file",
    "nome": "EEA_annexes_methodology_pesticides_indicator.xlsx",
    "descrizione": "allegati alla metodologia dell'indicatore EEA sui pesticidi nelle acque (25/10/2025): elenco delle sostanze",
}


def scarica_con_tentativi(url, dest, tentativi=3):
    for i in range(1, tentativi + 1):
        try:
            return scarica(url, dest)
        except Exception as e:                      # rete instabile: si riprova da capo
            print(f"\n  tentativo {i} fallito: {e}")
            if i == tentativi:
                raise
            time.sleep(10 * i)


if __name__ == "__main__":
    if sys.argv[1:] == ["verifica"]:
        verifica_manifest(CARTELLA)
        sys.exit()
    info = []
    for nome, descr in FILE:
        print(f"{nome}  ({descr})")
        p = scarica_con_tentativi(BASE + nome, CARTELLA / nome)
        info.append({"url": BASE + nome, "file": p, "descrizione": descr})
    print(ALLEGATO_EEA["nome"])
    p = scarica_con_tentativi(ALLEGATO_EEA["url"], CARTELLA / ALLEGATO_EEA["nome"])
    info.append({"url": ALLEGATO_EEA["url"], "file": p, "descrizione": ALLEGATO_EEA["descrizione"]})
    scrivi_manifest(
        CARTELLA, "EEA Waterbase - Water Quality ICM, 2026", info,
        pagina_origine="https://sdi.eea.europa.eu/catalogue/srv/api/records/82e194cc-2506-411c-b341-9eb50b6ad5e0",
        licenza="CC BY 4.0 (European Environment Agency)",
        copertura_temporale="1900-2025",
        citazione="European Environment Agency (2026). Waterbase - Water Quality ICM, 2026. https://sdi.eea.europa.eu/catalogue/srv/api/records/82e194cc-2506-411c-b341-9eb50b6ad5e0",
        note="DisaggregatedData e AggregatedData non si sovrappongono: si usano entrambe. "
             "AggregatedDataByWaterBody (dati storici per corpo idrico) e i file SQLite (duplicati dei CSV) non sono scaricati.")
