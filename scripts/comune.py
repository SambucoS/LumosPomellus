"""
Funzioni comuni agli script di acquisizione: download di un file con barra di
avanzamento, impronta sha256 e scrittura del manifest di provenienza.

Ogni fonte salva i suoi file in raw/<fonte>/ e un manifest.json che registra
URL, data di acquisizione, dimensione e sha256 di ogni file (requisiti 14 e 15).
Solo libreria standard di Python.
"""
import hashlib, json, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # cartella del progetto
RAW = ROOT / "raw"
USER_AGENT = "progetto-universitario-lucciole/1.0 (Data Management Systems)"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scarica(url, dest, sovrascrivi=False, timeout=120):
    """Scarica url in dest. Se il file esiste gia' non lo riscarica (i grezzi non si toccano)."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not sovrascrivi:
        print(f"  gia' presente, non riscarico: {dest.relative_to(ROOT)}")
        return dest
    tmp = dest.with_suffix(dest.suffix + ".parziale")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as out:
        totale = int(r.headers.get("Content-Length") or 0)
        letti, t0 = 0, time.time()
        while chunk := r.read(1 << 20):
            out.write(chunk)
            letti += len(chunk)
            if totale:
                print(f"\r  {dest.name}: {letti / 1e6:7.1f} / {totale / 1e6:.1f} MB", end="")
            else:
                print(f"\r  {dest.name}: {letti / 1e6:7.1f} MB", end="")
        print(f"  ({time.time() - t0:.0f} s)")
    tmp.replace(dest)                 # il file finale compare solo a download completo
    return dest


def scrivi_manifest(cartella, fonte, file_info, **extra):
    """file_info: lista di dict con almeno 'url' e 'file' (Path). Calcola dimensione e sha256."""
    cartella = Path(cartella)
    voci = []
    for fi in file_info:
        p = Path(fi["file"])
        voci.append({**{k: v for k, v in fi.items() if k != "file"},
                     "file": p.relative_to(ROOT).as_posix(),
                     "dimensione_byte": p.stat().st_size,
                     "sha256": sha256(p)})
    data = datetime.now(timezone.utc).isoformat(timespec="seconds")
    precedente = cartella / "manifest.json"
    if precedente.exists():           # file identici a prima: si conserva la data del download originale
        vecchio = json.loads(precedente.read_text(encoding="utf-8"))
        if sorted(v["sha256"] for v in vecchio.get("file", [])) == sorted(v["sha256"] for v in voci):
            data = vecchio.get("data_acquisizione", data)
    man = {"fonte": fonte,
           "data_acquisizione": data,
           **extra,
           "file": voci}
    out = cartella / "manifest.json"
    out.write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Manifest scritto: {out.relative_to(ROOT)}")
    return man


def verifica_manifest(cartella):
    """Ricalcola lo sha256 di ogni file del manifest e segnala differenze."""
    man = json.loads((Path(cartella) / "manifest.json").read_text(encoding="utf-8"))
    ok = True
    for v in man["file"]:
        p = ROOT / v["file"]
        if not p.exists():
            print(f"MANCA   {v['file']}"); ok = False
        elif sha256(p) != v["sha256"]:
            print(f"DIVERSO {v['file']}"); ok = False
        else:
            print(f"OK      {v['file']}")
    if not ok:
        sys.exit(1)
