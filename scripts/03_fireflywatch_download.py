#!/usr/bin/env python3
"""
Acquisizione dei dati Firefly Watch: rilievi serali standardizzati sulle lucciole,
inclusi i rilievi con zero lucciole, raccolti da volontari soprattutto negli USA.

  2008-2016  Museum of Science, Boston
  2018-2023  Mass Audubon

Fonte: https://www.massaudubon.org/get-involved/community-science/firefly-watch/view-explore-data
La pagina non indica una licenza: i dati sono usati a fini didattici citando la fonte,
e la mancanza di una licenza esplicita e' dichiarata nella documentazione.

Uso:
  python scripts/03_fireflywatch_download.py            # scarica e scrive il manifest
  python scripts/03_fireflywatch_download.py verifica   # controlla gli sha256

Output: raw/fireflywatch/*.xlsx + raw/fireflywatch/manifest.json
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # per trovare comune.py
from comune import RAW, scarica, scrivi_manifest, verifica_manifest

CARTELLA = RAW / "fireflywatch"
PAGINA = "https://www.massaudubon.org/get-involved/community-science/firefly-watch/view-explore-data"
FILE = [
    {"url": "https://www.massaudubon.org/content/download/27894/file/FFW_Data_2016.xlsx?inLanguage=eng-US&version=2",
     "nome": "FFW_Data_2008-2016.xlsx", "periodo": "2008-2016", "editore": "Museum of Science, Boston"},
    {"url": "https://www.massaudubon.org/content/download/65947/file/firefly-observations-2023-09-28.xlsx?inLanguage=eng-US&version=1",
     "nome": "FFW_Data_2018-2023.xlsx", "periodo": "2018-2023", "editore": "Mass Audubon"},
]

if __name__ == "__main__":
    if sys.argv[1:] == ["verifica"]:
        verifica_manifest(CARTELLA)
        sys.exit()
    info = []
    for f in FILE:
        print(f"Scarico {f['periodo']} ({f['editore']})")
        p = scarica(f["url"], CARTELLA / f["nome"])
        info.append({"url": f["url"], "file": p, "periodo": f["periodo"], "editore": f["editore"]})
    scrivi_manifest(CARTELLA, "Firefly Watch (Museum of Science Boston; Mass Audubon)", info,
                    pagina_origine=PAGINA,
                    licenza="non indicata sulla pagina di origine; uso didattico con citazione",
                    note="Manca il 2017: il progetto e' passato dal Museum of Science a Mass Audubon.")
