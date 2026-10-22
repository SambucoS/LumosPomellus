#!/usr/bin/env python3
"""
Acquisizione dei download GBIF del progetto:
  - 0036638-260928105237408  occorrenze di Lampyridae (lucciole), mondo, Darwin Core Archive
  - 0036968-260928105237408  occurrence cube degli insetti (sforzo di osservazione), SQL TSV

Tre modi d'uso:

  # 1) scarica un download GIA' richiesto (es. quello fatto a mano dal sito)
  python 01_gbif_download.py fetch 0036638-260928105237408

  # 2) riesegue da zero la stessa richiesta via API (rieseguibilita', req. 13)
  export GBIF_USER=... GBIF_PASSWORD=... GBIF_EMAIL=...
  python 01_gbif_download.py request

  # 3) mostra lo stato di un download senza scaricare nulla
  python 01_gbif_download.py status 0036638-260928105237408

  # 4) verifica che lo ZIP in raw/gbif/ sia identico all'originale (sha256 del manifest)
  python 01_gbif_download.py verifica 0036638-260928105237408

Solo libreria standard di Python (3.9+). Le credenziali GBIF non stanno mai nel
codice: si leggono dalle variabili d'ambiente.

Output:
  raw/gbif/<chiave>.zip            archivio Darwin Core, mai modificato
  raw/gbif/<chiave>.manifest.json  provenienza: chiave, DOI, data, filtri, sha256
  raw/gbif/<chiave>.request.json   la richiesta inviata a GBIF, per rifarla da zero
"""
import argparse, base64, hashlib, json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.gbif.org/v1"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw" / "gbif"

# Richiesta identica a quella fatta a mano (chiave 0036638-260928105237408).
# TAXON_KEY "BRN" e' l'identificativo di Lampyridae nel Catalogue of Life
# (checklist 7ddf754f-..., versione XR indicata sul sito al momento della richiesta).
REQUEST = {
    "type": "OCCURRENCE",
    "format": "DWCA",
    "checklistKey": "7ddf754f-d193-4cc9-b351-99906754a03b",
    "predicate": {"type": "in", "key": "TAXON_KEY", "values": ["BRN"],
                  "checklistKey": "7ddf754f-d193-4cc9-b351-99906754a03b"},
    "verbatimExtensions": [
        "http://rs.tdwg.org/dwc/terms/MeasurementOrFact",
        "http://rs.gbif.org/terms/1.0/Reference",
        "http://rs.tdwg.org/dwc/terms/Identification",
        "http://rs.tdwg.org/dwc/terms/ResourceRelationship",
        "http://rs.iobis.org/obis/terms/ExtendedMeasurementOrFact",
    ],
    "interpretedExtensions": [],
}


def http(url, data=None, auth=None, method=None):
    headers = {"User-Agent": "corso-dms-lucciole/1.0 (progetto universitario)"}
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    if auth:
        headers["Authorization"] = "Basic " + base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    return urllib.request.urlopen(req, timeout=120)


def metadata(key):
    with http(f"{API}/occurrence/download/{key}") as r:
        return json.load(r)


def submit():
    try:
        user, pwd, mail = (os.environ[k] for k in ("GBIF_USER", "GBIF_PASSWORD", "GBIF_EMAIL"))
    except KeyError as e:
        sys.exit(f"Manca la variabile d'ambiente {e}. Servono GBIF_USER, GBIF_PASSWORD, GBIF_EMAIL.")
    body = dict(REQUEST, creator=user, notificationAddresses=[mail], sendNotification=True)
    with http(f"{API}/occurrence/download/request", data=body, auth=(user, pwd)) as r:
        key = r.read().decode().strip().strip('"')
    print(f"Richiesta inviata. Chiave del download: {key}")
    return key


def wait(key, every=60, max_hours=4):
    deadline = time.time() + max_hours * 3600
    while time.time() < deadline:
        m = metadata(key)
        print(f"  stato: {m['status']}  record: {m.get('totalRecords')}")
        if m["status"] == "SUCCEEDED":
            return m
        if m["status"] in ("KILLED", "CANCELLED", "FAILED", "ERROR"):
            sys.exit(f"Download terminato con stato {m['status']}.")
        time.sleep(every)
    sys.exit("Tempo di attesa scaduto; riprova piu' tardi con: fetch <chiave>")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_manifest(meta, zip_path, requested_by):
    req = meta.get("request", {})
    sql = req.get("format") == "SQL_TSV_ZIP"
    return {
        "fonte": "GBIF occurrence cube (servizio SQL)" if sql else "GBIF occurrence download (Darwin Core Archive)",
        "chiave_download": meta["key"],
        "doi": meta.get("doi"),
        "licenza_download": meta.get("license"),
        "data_richiesta": meta.get("created"),
        "data_completamento": meta.get("modified"),
        "data_acquisizione_locale": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "citazione": f"GBIF.org ({datetime.fromisoformat(meta['created'][:10]).strftime('%d %B %Y')}) GBIF Occurrence Download https://doi.org/{meta.get('doi')}" if meta.get("doi") else None,
        "tassonomia": {"checklistKey": req.get("checklistKey"),
                       "descrizione": "Catalogue of Life, versione XR indicata sul sito al momento della richiesta"},
        "filtri": req.get("sql") if sql else req.get("predicate"),
        "estensioni_verbatim": req.get("verbatimExtensions"),
        "formato": req.get("format"),
        "numero_record": meta.get("totalRecords"),
        "numero_dataset": meta.get("numberDatasets"),
        "file": Path(zip_path).relative_to(ROOT).as_posix(),
        "dimensione_byte": Path(zip_path).stat().st_size,
        "sha256": sha256(zip_path),
        "link_originale": meta.get("downloadLink"),
        "perimetro_applicato_dopo": None if sql else "USA ed Europa (Canada escluso, docs/decisioni_aperte.md D3): filtro applicato in fase di pulizia, non nel download",
        "richiesta_da": requested_by,
    }


def fetch(key):
    RAW.mkdir(parents=True, exist_ok=True)
    meta = wait(key)
    zip_path = RAW / f"{key}.zip"
    print(f"Scarico {meta['downloadLink']} -> {zip_path}")
    with http(meta["downloadLink"]) as r, open(zip_path, "wb") as out:
        while chunk := r.read(1 << 20):
            out.write(chunk)
    man = build_manifest(meta, zip_path, os.environ.get("GBIF_USER", "download manuale dal sito"))
    (RAW / f"{key}.manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
    (RAW / f"{key}.request.json").write_text(json.dumps(meta.get("request", {}), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Fatto. {man['numero_record']} record, sha256 {man['sha256'][:12]}...")
    if not man["doi"]:
        print("Nota: il DOI non risulta ancora nei metadati; rilancia 'status' piu' tardi e riportalo nel manifest.")


def verifica(key):
    zip_path, man_path = RAW / f"{key}.zip", RAW / f"{key}.manifest.json"
    if not man_path.exists():
        sys.exit(f"Manca il manifest {man_path}")
    if not zip_path.exists():
        sys.exit(f"Manca lo ZIP {zip_path}: copialo in raw/gbif/ oppure scaricalo con 'fetch {key}'")
    atteso = json.loads(man_path.read_text(encoding="utf-8"))["sha256"]
    trovato = sha256(zip_path)
    if trovato == atteso:
        print(f"OK: {zip_path.name} e' identico all'originale (sha256 {trovato[:12]}...)")
    else:
        sys.exit(f"ATTENZIONE: sha256 diverso.\n  atteso  {atteso}\n  trovato {trovato}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("request")
    for name in ("fetch", "status", "verifica"):
        sub.add_parser(name).add_argument("key")
    a = ap.parse_args()
    if a.cmd == "request":
        fetch(submit())
    elif a.cmd == "fetch":
        fetch(a.key)
    elif a.cmd == "verifica":
        verifica(a.key)
    else:
        m = metadata(a.key)
        print(json.dumps({k: m.get(k) for k in ("key", "status", "doi", "totalRecords", "size", "created", "modified")}, indent=2))
