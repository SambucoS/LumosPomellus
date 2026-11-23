#!/usr/bin/env python3
"""
Celle H3 delle unita' NPS e delle regioni NUTS 2: da dove sono le visite e le notti del turismo.

Senza confini, `zone_turistiche` e `regioni_turismo` non si collegano a nessun esagono, e quindi a nessun pixel,
lucciola o stazione. Qui ogni unita' NPS e ogni regione NUTS 2 riceve le celle H3 (risoluzione 5) che copre, con
un peso = quota della sua superficie in quella cella. E' lo stesso metodo dei corpi idrici delle stazioni
(script 14, D25): un'unita' piccola (un sito storico, un memoriale) finisce in una cella sola con peso 1, come un
punto; una grande o lunga (un parco dell'Alaska, una strada panoramica) si distribuisce su tutte le celle che
tocca. Visite o notti attribuite a una cella = valore annuale x peso: si assume che siano distribuite in modo
uniforme sulla superficie, ed e' un limite da dichiarare (vale soprattutto per le regioni grandi).

Niente limite di 49 celle: là serviva perche' la stazione misura in un punto solo e una zona troppo grande non
dice dove; qui il dato e' gia' un totale sull'area, e i pesi lo ripartiscono.

Fonti (con --scarica, registrate in raw/turismo/manifest_confini.csv con sha256 e data):
  - NPS Land Resources Division, "NPS Boundary and Tract Data Service", strato nps_boundary (pubblico dominio),
    servizio ArcGIS del National Park Service, scaricato in GeoJSON a pagine;
  - Eurostat GISCO, regioni NUTS livello 2, scala 1:1 milione, EPSG:4326, versioni 2010, 2013, 2016, 2021, 2024
    (© EuroGeographics per i confini amministrativi; uso consentito con citazione). Le notti dei primi anni usano
    i codici di allora: ogni codice prende il confine della sua versione e i doppioni si scartano (regioni_nuts).

Collegamento visite -> confini: il report NPS scrive il nome con la sigla in fondo ("Indiana Dunes NP"), il
confine il nome per esteso ("Indiana Dunes National Park"). La sigla si espande con TIPI_UNITA e i nomi si
confrontano senza maiuscole, punteggiatura e "&". I nomi non riconosciuti finiscono nel report con i candidati
piu' simili; si correggono a mano in raw/turismo/nps_codici_manuali.csv (colonne: zona,codice_nps).

Output in processed/turismo/ (letti dallo script 35):
  unita_nps.parquet     zona, sigla, tipo, categoria, codice_nps, nome_nps, nel_perimetro, area_km2, lon, lat,
                        n_celle, esito
  regioni_nuts2.parquet nuts2, nome, versione_nuts, nel_perimetro, area_km2, lon, lat, n_celle, esito
  confini_turismo.parquet     collezione, id, geometry: confini semplificati per il campo `confine` (script 35)
  regioni_nuts2_anni.parquet  nuts2, anno, usata (False = doppione di regioni piu' recenti nello stesso anno)

Perimetro (come lo script 21, D3, D4, D13): le celle si calcolano solo per le unita' nei 48 stati contigui e per
le regioni nel riquadro europeo, senza Russia, Ucraina, Bielorussia, Georgia e Turchia. Le altre hanno esito
fuori_perimetro, nessuna cella, e lo script 35 non le carica.
  celle_turismo.parquet collezione, id, h3, h3_r3, peso
  report_celle_turismo.md

Uso (dalla cartella del progetto):
  python scripts/15_celle_turismo.py --scarica     # confini NPS e NUTS in raw/turismo/ (solo i file mancanti)
  python scripts/15_celle_turismo.py               # celle e report
"""
import argparse
import csv
import difflib
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import h3
import pandas as pd
import shapely
from pyproj import Transformer
from shapely.geometry import MultiPolygon, Polygon

from comune import ROOT

RAW = ROOT / "raw" / "turismo"
OUT = ROOT / "processed" / "turismo"
RIS_H3 = 5
PERIODO = (2012, 2023)          # anni dell'analisi (D1): il report delle visite usa l'ultimo
CRS_AREE = "EPSG:6933"          # superficie equivalente mondiale (metri): vale per USA, Alaska, Hawaii ed Europa
PESO_MINIMO = 0.001             # come nello script 14: schegge di bordo sotto lo 0,1% si scartano
TENTATIVI = 5

NPS_SERVIZIO = ("https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/"
                "NPS_Land_Resources_Division_Boundary_and_Tract_Data_Service/FeatureServer/2/query")
NPS_FILE = RAW / "nps_confini.geojson"
NUTS_URL = "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_01M_{v}_4326_LEVL_2.geojson"
NUTS_VERSIONI = ("2024", "2021", "2016", "2013", "2010")   # dalla piu' recente
# perimetro di lavoro, come nello script 21 (D3, D4, D13): USA = 48 stati contigui (il riquadro esclude Alaska,
# Hawaii, Porto Rico, Isole Vergini, Guam, Samoa); Europa = riquadro europeo senza Russia, Ucraina, Bielorussia e
# Georgia (il riquadro esclude Canarie, Madeira, Azzorre e le regioni francesi d'oltremare). La Turchia resta fuori
# perche' lo script 21 tiene solo il continente EUROPE di GBIF, che per GBIF non comprende la Turchia.
# Un'unita' o regione e' nel perimetro se il suo punto interno lo e'.
USA48 = (24.0, 50.0, -125.0, -66.0)            # lat_min, lat_max, lon_min, lon_max
EUROPA = (34.0, 72.0, -25.0, 45.0)
ESCLUSI_EUROPA = {"RU", "UA", "BY", "GE", "TR"}


def dentro(lon, lat, r):
    return r[0] <= lat <= r[1] and r[2] <= lon <= r[3]

# sigla NPS in fondo al nome -> (nome per esteso, categoria per l'analisi)
# categoria: naturale = area naturale estesa; storico = sito storico, memoriale, campo di battaglia;
# lineare = strada o sentiero; misto = il tipo comprende sia luoghi naturali sia storici (es. i National Monument:
# Dinosaur NM e' naturale, Statue of Liberty NM no), da decidere caso per caso.
# un solo codice NPS (e un solo confine) per due unita' del report a migliaia di km: si tengono le parti giuste
SUDDIVISIONI = {
    "Klondike Gold Rush NHP Alaska": ("KLGO", lambda lon: lon < -130),      # Skagway
    "Klondike Gold Rush NHP Seattle": ("KLGO", lambda lon: lon > -130),     # Pioneer Square
}
TIPI_UNITA = {
    "NP": ("National Park", "naturale"),
    "NP & PRES": ("National Park and Preserve", "naturale"),
    "NPRES": ("National Preserve", "naturale"),
    "NM": ("National Monument", "misto"),
    "NM & PRES": ("National Monument and Preserve", "naturale"),
    "NM & HS": ("National Monument and Historic Shrine", "storico"),
    "NHP": ("National Historical Park", "storico"),
    "NHP & PRES": ("National Historical Park and Preserve", "misto"),
    "NHP & EPRES": ("National Historical Park and Ecological Preserve", "misto"),
    "NHS": ("National Historic Site", "storico"),
    "IHS": ("International Historic Site", "storico"),
    "EHP": ("Ecological and Historic Preserve", "misto"),
    "NMEM": ("National Memorial", "storico"),
    "MEM": ("Memorial", "storico"),
    "MEM PKWY": ("Memorial Parkway", "lineare"),
    "PKWY": ("Parkway", "lineare"),
    "NB": ("National Battlefield", "storico"),
    "NBP": ("National Battlefield Park", "storico"),
    "NMP": ("National Military Park", "storico"),
    "NL": ("National Lakeshore", "naturale"),
    "NS": ("National Seashore", "naturale"),
    "NR": ("National River", "naturale"),
    "NRA": ("National Recreation Area", "naturale"),
    "NRRA": ("National River and Recreation Area", "naturale"),
    "NRR": ("National Recreational River", "naturale"),
    "NSR": ("National Scenic River", "naturale"),
    "S&RR": ("Scenic and Recreational River", "naturale"),
    "W&SR": ("Wild and Scenic River", "naturale"),
    "WR": ("Wild River", "naturale"),
    "NRES": ("National Reserve", "naturale"),
    "NST": ("National Scenic Trail", "lineare"),
}


# ---------------------------------------------------------------- download

def sha256(f):
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        for blocco in iter(lambda: fh.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def registra_manifest(f, fonte, url):
    m = RAW / "manifest_confini.csv"
    nuovo = not m.exists()
    with open(m, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if nuovo:
            w.writerow(["fonte", "file", "url", "dimensione_byte", "sha256", "data_download_utc"])
        w.writerow([fonte, f.name, url, f.stat().st_size, sha256(f),
                    datetime.now(timezone.utc).isoformat(timespec="seconds")])


def richiesta(sessione, url, **kw):
    import requests
    for tentativo in range(1, TENTATIVI + 1):
        try:
            r = sessione.get(url, timeout=300, **kw)
            r.raise_for_status()
            return r
        except (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError,
                requests.exceptions.Timeout) as e:
            print(f"    connessione interrotta ({type(e).__name__}), tentativo {tentativo}: riprovo tra 15 s")
            time.sleep(15)
    raise SystemExit(f"Download non riuscito: {url}")


def scarica():
    import requests
    RAW.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    if NPS_FILE.exists():
        print(f"  gia' scaricato: {NPS_FILE.name}")
    else:
        scarica_nps(s)
    for v in NUTS_VERSIONI:
        url = NUTS_URL.format(v=v)
        f = RAW / f"nuts2_{v}_01m.geojson"
        if f.exists():
            print(f"  gia' scaricato: {f.name}")
            continue
        f.write_bytes(richiesta(s, url).content)
        registra_manifest(f, f"Eurostat GISCO, NUTS {v} livello 2, 1:1 milione (© EuroGeographics)", url)
        print(f"  NUTS {v}: {f.stat().st_size / 1e6:.1f} MB")


def scarica_nps(s):
    # NPS: il servizio restituisce al massimo 2000 elementi per volta; con geometrie pesanti si va a pagine piccole
    elementi, inizio, pagina = [], 0, 100
    while True:
        r = richiesta(s, NPS_SERVIZIO, params={
            "where": "1=1", "outFields": "*", "returnGeometry": "true", "outSR": 4326,
            "geometryPrecision": 6, "f": "geojson", "resultOffset": inizio, "resultRecordCount": pagina})
        d = r.json()
        if "error" in d:
            raise SystemExit(f"Il servizio NPS ha risposto con un errore: {d['error']}")
        nuovi = d.get("features", [])
        elementi += nuovi
        print(f"  NPS: {len(elementi)} confini")
        if len(nuovi) < pagina and not d.get("exceededTransferLimit") and not d.get("properties", {}).get(
                "exceededTransferLimit"):
            break
        inizio += len(nuovi)
        if not nuovi:
            break
    NPS_FILE.write_text(json.dumps({"type": "FeatureCollection", "features": elementi}), encoding="utf-8")
    registra_manifest(NPS_FILE, "NPS Land Resources Division, NPS Boundary and Tract Data Service, nps_boundary "
                                "(pubblico dominio)", NPS_SERVIZIO)


# ---------------------------------------------------------------- celle (metodo dello script 14)

verso_gradi = Transformer.from_crs(CRS_AREE, "EPSG:4326", always_xy=True)
verso_metri = Transformer.from_crs("EPSG:4326", CRS_AREE, always_xy=True)


def cella_di(x, y):
    lon, lat = verso_gradi.transform(x, y)
    return h3.latlng_to_cell(lat, lon, RIS_H3)


def poligono_cella(c):
    return Polygon([verso_metri.transform(lon, lat) for lat, lon in h3.cell_to_boundary(c)])


def solo_aree(g):
    """Solo le parti con superficie. make_valid puo' restituire una GeometryCollection con poligoni insieme a linee
    o punti (bordi che si toccano, confini disegnati a doppio tratto): linee e punti non hanno area e si tolgono."""
    if g is None or g.is_empty:
        return None
    if isinstance(g, (Polygon, MultiPolygon)):
        return g
    poligoni = []
    for parte in getattr(g, "geoms", []):
        a = solo_aree(parte)
        if a is not None:
            poligoni += list(getattr(a, "geoms", [a]))
    return MultiPolygon(poligoni) if poligoni else None


def celle_area(geom):
    """Superficie (m2) in ogni cella. Si parte dalle celle di alcuni vertici di ogni parte e del punto interno,
    poi si allarga ai vicini finche' toccano la geometria (cosi' si riempie l'interno senza contare tutto)."""
    da_vedere = {cella_di(*geom.representative_point().coords[0])}
    for parte in getattr(geom, "geoms", [geom]):
        coords = list(parte.exterior.coords)
        for x, y in coords[::max(1, len(coords) // 400)]:
            da_vedere.add(cella_di(x, y))
    aree = {}
    while da_vedere:
        c = da_vedere.pop()
        if c in aree:
            continue
        aree[c] = poligono_cella(c).intersection(geom).area
        if aree[c] > 0:
            da_vedere |= set(h3.grid_disk(c, 1)) - set(aree)
    return Counter({c: a for c, a in aree.items() if a > 0})


def pesi(conta):
    tot = sum(conta.values())
    if tot <= 0:
        return {}
    quote = {c: v / tot for c, v in conta.items()}
    tenute = {c: q for c, q in quote.items() if q >= PESO_MINIMO} or {max(quote, key=quote.get): 1.0}
    somma = sum(tenute.values())
    return {c: q / somma for c, q in tenute.items()}


def calcola(gdf, collezione, colonna_id):
    """gdf in EPSG:4326 con una riga per id. Restituisce (righe delle celle, info per id)."""
    metri = gdf.to_crs(CRS_AREE)
    metri["geometry"] = metri.geometry.make_valid().map(solo_aree)
    righe, info = [], {}
    for i, (ident, geom, geom_gradi) in enumerate(zip(metri[colonna_id], metri.geometry, gdf.geometry), 1):
        if geom is None or geom.is_empty or geom.area == 0:
            info[ident] = {"esito": "senza_geometria"}
            continue
        p = pesi(celle_area(geom))
        for c, w in sorted(p.items()):
            righe.append({"collezione": collezione, "id": ident, "h3": c, "h3_r3": h3.cell_to_parent(c, 3),
                          "peso": round(w, 6)})
        rp = geom_gradi.representative_point()
        info[ident] = {"esito": "confine", "area_km2": round(geom.area / 1e6, 3),
                       "lon": round(rp.x, 6), "lat": round(rp.y, 6), "n_celle": len(p)}
        if i % 50 == 0:
            print(f"    {collezione}: {i}/{len(metri)}")
    return righe, info


# ---------------------------------------------------------------- confini per MongoDB

# confini semplificati da salvare nei documenti (campo `confine`, indice 2dsphere): bastano per dire in quale
# parco o regione cade un punto, senza pesare megabyte. Tolleranza in gradi: ~100 m per i parchi, ~1 km regioni.
TOLLERANZA = {"zone_turistiche": 0.001, "regioni_turismo": 0.01}
CONFINI = []                     # righe {collezione, id, geometry}, riempite da unita_nps e regioni_nuts


def per_mongo(g, tolleranza):
    """Semplifica senza rompere la topologia, arrotonda a 1e-6 gradi (~10 cm) e ripara: MongoDB rifiuta i
    poligoni con lati che si incrociano o vertici doppi."""
    g = solo_aree(shapely.make_valid(g))
    if g is None:
        return None
    s = shapely.set_precision(g.simplify(tolleranza, preserve_topology=True), 1e-6)
    s = solo_aree(shapely.make_valid(s))
    return s if s is not None and not s.is_empty else g


def salva_confini(collezione, geometrie):
    for ident, g in geometrie.items():
        c = per_mongo(g, TOLLERANZA[collezione])
        if c is not None:
            CONFINI.append({"collezione": collezione, "id": ident, "geometry": c})


# ---------------------------------------------------------------- collegamento nomi NPS

def sigla(nome):
    for s in sorted(TIPI_UNITA, key=len, reverse=True):
        if nome == s or nome.endswith(" " + s):
            return s
    return None


ABBREVIAZIONI = {"intl": "international", "hq": "headquarters", "wwii": "world war ii"}
# parole del tipo di unita': tolte, resta il "nome proprio" (es. "denali", "craters of moon")
PAROLE_TIPO = {w for n, _ in TIPI_UNITA.values() for w in n.lower().split()} | {
    "parks", "riverway", "riverways", "monuments", "preserves", "sites", "memorials"}


def chiave(testo):
    """Nome confrontabile: senza accenti (Cesar Chavez), apostrofi e okina (Hawai'i), "&", "the", punteggiatura;
    con le abbreviazioni del report NPS sciolte (Intl., HQ, WWII)."""
    t = unicodedata.normalize("NFKD", str(testo))
    t = "".join(ch for ch in t if not unicodedata.combining(ch)).lower()
    t = re.sub(r"['\u2019\u02bb`]", "", t).replace("&", " and ")
    parole = []
    for w in re.sub(r"[^a-z0-9]+", " ", t).split():
        parole += ABBREVIAZIONI.get(w, w).split()
    return " ".join(w for w in parole if w != "the")


def nome_proprio(testo):
    return " ".join(w for w in chiave(testo).split() if w not in PAROLE_TIPO)


def senza_sigla(zona):
    s = sigla(zona)
    return zona[: -len(s)].strip() if s else zona


def chiave_visite(zona):
    s = sigla(zona)
    if s is None:
        return chiave(zona)
    return chiave(senza_sigla(zona) + " " + TIPI_UNITA[s][0])


def singolare(testo):
    """Il tipo nei confini e' al plurale ("National Parks"): parola per parola al singolare."""
    return " ".join(w[:-1] if w.endswith("s") and not w.endswith("ss") else w for w in chiave(testo).split())


def colonna(gdf, nome):
    for c in gdf.columns:
        if c.lower() == nome.lower():
            return c
    return None


def unita_nps():
    nps = gpd.read_file(NPS_FILE)
    c_cod, c_nome = colonna(nps, "UNIT_CODE"), colonna(nps, "UNIT_NAME")
    if not c_cod or not c_nome:
        raise SystemExit(f"Nel file NPS mancano UNIT_CODE/UNIT_NAME; colonne presenti: {list(nps.columns)}")
    c_park, c_tipo = colonna(nps, "PARKNAME"), colonna(nps, "UNIT_TYPE")
    nps = nps[nps.geometry.notna()].copy()
    nps["geometry"] = nps.geometry.make_valid().map(solo_aree)
    nps = nps[nps.geometry.notna()]
    nomi = nps.groupby(c_cod)[c_nome].first()
    confini = nps[[c_cod, "geometry"]].dissolve(by=c_cod).geometry          # codice NPS -> geometria

    indice, per_nome_proprio = {}, {}                    # nome -> codice; nome proprio -> codici
    for r in nps.itertuples():
        cod = getattr(r, c_cod)
        indice.setdefault(chiave(getattr(r, c_nome)), cod)
        per_nome_proprio.setdefault(nome_proprio(getattr(r, c_nome)), set()).add(cod)

    manuali = {}
    f = RAW / "nps_codici_manuali.csv"
    if f.exists():
        m = pd.read_csv(f, dtype=str, comment="#").dropna(subset=["zona", "codice_nps"])
        manuali = dict(zip(m.zona.str.strip(), m.codice_nps.str.strip().str.upper()))

    # nomi senza sigla nel report (es. "Lincoln Memorial"): il tipo si prende dal confine
    da_nome_tipo = {chiave(n): s for s, (n, _) in TIPI_UNITA.items()}
    tipo_confine = nps.groupby(c_cod)[c_tipo].first().to_dict() if c_tipo else {}

    zone = sorted(pd.read_parquet(OUT / "nps_visite.parquet").zona.dropna().unique())
    tab, geometrie = [], {}
    for z in zone:
        s = sigla(z)
        codici, modo = None, None
        if z in manuali:
            codici, modo = manuali[z].split("+"), "manuale"
        elif z in SUDDIVISIONI:
            codici, modo = [SUDDIVISIONI[z][0]], "suddivisione"
        elif chiave_visite(z) in indice:
            codici, modo = [indice[chiave_visite(z)]], "nome"
        else:
            # stesso nome proprio: Denali NP & PRES -> DENA (parco e riserva hanno nomi separati nei confini);
            # piu' codici solo per le unita' doppie (sigla con "&"): Craters of the Moon NM & PRES -> CRMO+CRMP
            trovati = per_nome_proprio.get(nome_proprio(senza_sigla(z)), set())
            if len(trovati) == 1 or (len(trovati) > 1 and s and "&" in s):
                codici, modo = sorted(trovati), "nome proprio"
        if s is None and codici and tipo_confine.get(codici[0]):
            s = da_nome_tipo.get(singolare(tipo_confine[codici[0]]))
        esito = None
        if codici:
            mancanti = [c for c in codici if c not in confini.index]
            if mancanti:
                esito = f"codice inesistente: {'+'.join(mancanti)}"
            else:
                g = shapely.union_all(list(confini.loc[codici])) if len(codici) > 1 else confini.loc[codici[0]]
                if z in SUDDIVISIONI:                        # un codice per due unita' lontane (Klondike)
                    _, tieni = SUDDIVISIONI[z]
                    parti = [p for p in getattr(g, "geoms", [g]) if tieni(p.representative_point().x)]
                    g = MultiPolygon(parti) if parti else None
                geometrie[z] = g
        tab.append({"zona": z, "sigla": s, "tipo": TIPI_UNITA[s][0] if s else None,
                    "categoria": TIPI_UNITA[s][1] if s else None,
                    "codice_nps": "+".join(codici) if codici else None,
                    "nome_nps": " + ".join(str(nomi.get(c)) for c in codici) if codici else None,
                    "collegamento": modo, "esito": esito})
    tab = pd.DataFrame(tab)
    # perimetro: le celle si calcolano solo per le unita' nei 48 stati contigui
    punti = {z: g.representative_point() for z, g in geometrie.items() if g is not None and not g.is_empty}
    nel = {z: dentro(p.x, p.y, USA48) for z, p in punti.items()}
    tab["nel_perimetro"] = tab.zona.map(nel)
    dentro_ = {z: g for z, g in geometrie.items() if nel.get(z)}
    gdf = gpd.GeoDataFrame({"zona": list(dentro_)}, geometry=list(dentro_.values()), crs="EPSG:4326")
    righe, info = calcola(gdf, "zone_turistiche", "zona")
    salva_confini("zone_turistiche", dentro_)
    for k in ("area_km2", "lon", "lat", "n_celle"):
        tab[k] = tab.zona.map(lambda z: info.get(z, {}).get(k))
    tab["esito"] = tab.esito.fillna(tab.zona.map(lambda z: info.get(z, {}).get("esito")))
    tab.loc[tab.nel_perimetro.eq(False) & tab.esito.isna(), "esito"] = "fuori_perimetro"
    tab.loc[tab.codice_nps.isna(), "esito"] = "non_trovato"
    candidati = {z: difflib.get_close_matches(chiave_visite(z), list(indice), n=3, cutoff=0.6)
                 for z in tab.zona[tab.esito == "non_trovato"]}
    return tab, righe, candidati, {k: indice[k] for v in candidati.values() for k in v}


SOVRAPPOSIZIONE_MAX = 0.05      # una regione si sovrappone a quelle gia' scelte per piu' del 5%: e' un doppione
COPERTURA_MIN = 0.95            # sotto il 95% della superficie del paese l'anno e' scoperto


def regioni_nuts():
    """Le notti Eurostat usano, per gli anni vecchi, i codici NUTS di allora (le regioni francesi prima del 2016,
    HR04, HU10, IE01-IE02, LT00...) e, per gli anni recenti, quelli nuovi; in qualche anno ci sono entrambi. Quindi:
      1. ogni codice prende il confine della versione NUTS piu' recente che lo contiene (2024, 2021, 2016, 2013,
         2010);
      2. per ogni paese e anno si scelgono le regioni con il dato, dalla versione piu' recente: una regione entra
         solo se si sovrappone per meno del 5% a quelle gia' scelte. Cosi' nessuna superficie e' contata due volte,
         e dove i codici nuovi mancano (Francia 2012-2016) valgono quelli vecchi;
      3. il report dice, per ogni paese e anno, quanta superficie del paese hanno coperto le regioni scelte.
    """
    eu = pd.read_parquet(OUT / "eurostat_notti_nuts2.parquet")
    eu = eu[~eu.nuts2.str.endswith("ZZ") & ~eu.nuts2.str.startswith(("EU", "EA"))]   # extra-regio e aggregati UE
    codici = sorted(eu.nuts2.unique())
    versioni = {}
    for v in NUTS_VERSIONI:
        f = RAW / f"nuts2_{v}_01m.geojson"
        if not f.exists():
            raise SystemExit(f"Manca {f.relative_to(ROOT)}: lanciare con --scarica (scarica solo i file mancanti)")
        g = gpd.read_file(f)
        g = g.set_index(colonna(g, "NUTS_ID"))
        g["nome"] = g[colonna(g, "NAME_LATN") or colonna(g, "NUTS_NAME")]
        versioni[v] = g
    righe_tab = []
    for c in codici:
        v = next((v for v in NUTS_VERSIONI if c in versioni[v].index), None)
        if v is None:
            righe_tab.append({"nuts2": c, "nome": None, "versione_nuts": None, "geometry": None,
                              "esito": "non_trovato"})
            continue
        r = versioni[v].loc[c]
        righe_tab.append({"nuts2": c, "nome": r["nome"], "versione_nuts": v, "geometry": r.geometry, "esito": None})
    gdf = gpd.GeoDataFrame(righe_tab, geometry="geometry", crs="EPSG:4326")
    pt = gdf.geometry.map(lambda g: g.representative_point() if g is not None else None)
    gdf["nel_perimetro"] = [None if p is None else (dentro(p.x, p.y, EUROPA) and c[:2] not in ESCLUSI_EUROPA)
                            for p, c in zip(pt, gdf.nuts2)]
    gdf.loc[gdf.nel_perimetro.eq(False), "esito"] = "fuori_perimetro"

    # scelta delle regioni per paese e anno (in metri, geometrie semplificate a 500 m: basta per le sovrapposizioni)
    metri = gdf[gdf.nel_perimetro.eq(True)].to_crs(CRS_AREE).set_index("nuts2")
    semplice = metri.geometry.make_valid().simplify(500)
    rango = {v: i for i, v in enumerate(NUTS_VERSIONI)}
    da, a = PERIODO
    dati = eu[eu.anno.between(da, a) & eu.notti.notna() & eu.nuts2.isin(semplice.index)]
    # superficie di riferimento del paese: le regioni della versione piu' recente che lo contiene
    superficie = {}
    for paese in dati.paese.unique():
        for v in NUTS_VERSIONI:
            suoi = metri[(metri.versione_nuts == v) & (metri.index.str[:2] == paese)]
            if len(suoi):
                superficie[paese] = suoi.geometry.area.sum()
                break
    anni, controllo = [], []
    for (paese, anno), g in dati.groupby(["paese", "anno"]):
        candidati = sorted(g.nuts2.unique(), key=lambda c: (rango[metri.loc[c, "versione_nuts"]], c))
        scelte, unione = [], None
        for c in candidati:
            geom = semplice.loc[c]
            sovr = 0 if unione is None else geom.intersection(unione).area / geom.area
            usata = sovr < SOVRAPPOSIZIONE_MAX
            anni.append({"nuts2": c, "anno": int(anno), "usata": usata})
            if usata:
                scelte.append(c)
                unione = geom if unione is None else unione.union(geom)
        copertura = unione.area / superficie[paese] if paese in superficie else float("nan")
        vers = sorted({metri.loc[c, "versione_nuts"] for c in scelte})
        controllo.append({"paese": paese, "anno": int(anno), "regioni": len(scelte),
                          "doppioni": len(candidati) - len(scelte), "versioni": "+".join(vers),
                          "copertura": round(copertura, 3)})
    anni, controllo = pd.DataFrame(anni), pd.DataFrame(controllo)
    usate = set(anni.nuts2[anni.usata])
    gdf.loc[gdf.nel_perimetro.eq(True) & ~gdf.nuts2.isin(usate), "esito"] = "solo_doppioni"

    righe, info = calcola(gdf[gdf.nuts2.isin(usate)], "regioni_turismo", "nuts2")
    salva_confini("regioni_turismo", dict(zip(gdf.nuts2[gdf.nuts2.isin(usate)], gdf.geometry[gdf.nuts2.isin(usate)])))
    tab = pd.DataFrame(gdf.drop(columns="geometry"))
    for k in ("area_km2", "lon", "lat", "n_celle"):
        tab[k] = tab.nuts2.map(lambda c: info.get(c, {}).get(k))
    tab["esito"] = tab.nuts2.map(lambda c: info.get(c, {}).get("esito")).fillna(tab.esito)
    return tab, righe, anni, controllo


# ---------------------------------------------------------------- main

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scarica", action="store_true", help="scarica i confini NPS e NUTS in raw/turismo/")
    a = p.parse_args()
    if a.scarica:
        scarica()

    print("Unita' NPS")
    unita, righe_u, candidati, cand_codici = unita_nps()
    print("Regioni NUTS 2")
    regioni, righe_r, anni_regioni, controllo = regioni_nuts()

    celle = pd.DataFrame(righe_u + righe_r)
    OUT.mkdir(parents=True, exist_ok=True)
    unita.to_parquet(OUT / "unita_nps.parquet", index=False)
    regioni.to_parquet(OUT / "regioni_nuts2.parquet", index=False)
    anni_regioni.to_parquet(OUT / "regioni_nuts2_anni.parquet", index=False)
    gpd.GeoDataFrame(CONFINI, geometry="geometry", crs="EPSG:4326").to_parquet(OUT / "confini_turismo.parquet")
    celle.to_parquet(OUT / "celle_turismo.parquet", index=False)

    visite = pd.read_parquet(OUT / "nps_visite.parquet")
    ultimo = min(int(visite.anno.max()), PERIODO[1])
    v = visite[visite.anno == ultimo].groupby("zona").visite.sum()
    v = v[~v.index.isin(unita.zona[unita.esito == "fuori_perimetro"])]          # solo 48 stati (e non trovate)
    coperte = v[v.index.isin(unita.zona[unita.esito == "confine"])].sum()

    rep = ["# Celle H3 del turismo (script 15)", "",
           f"Generato il {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Celle H3 risoluzione {RIS_H3}, pesi per "
           f"superficie (EPSG:6933), celle sotto lo {PESO_MINIMO:.1%} scartate.", "",
           "## Unita' NPS", "",
           "| esito | unita' |", "|---|---:|"]
    rep += [f"| {k} | {n} |" for k, n in unita.esito.value_counts().items()]
    fuori = unita[unita.esito == "fuori_perimetro"]
    rep += ["", f"Fuori perimetro (Alaska, Hawaii, territori; nessuna cella): {len(fuori)} unita' - "
                + ", ".join(fuori.zona), "",
            f"Visite {ultimo} nelle unita' nel perimetro con confine: {coperte:,.0f} su {v.sum():,.0f} "
            f"(escluse le unita' fuori perimetro; {coperte / v.sum():.1%}).", "",
            "| categoria | unita' | con confine | visite " + str(ultimo) + " |", "|---|---:|---:|---:|"]
    for cat, g in unita[unita.esito != "fuori_perimetro"].groupby(unita.categoria.fillna("senza sigla")):
        rep.append(f"| {cat} | {len(g)} | {(g.esito == 'confine').sum()} | {v.reindex(g.zona).sum():,.0f} |")
    ok = unita[unita.esito == "confine"]
    rep += ["", f"Celle per unita': mediana {ok.n_celle.median():.0f}, massimo {ok.n_celle.max():.0f}; "
                f"in una cella sola: {(ok.n_celle == 1).sum()} unita'.", "",
            "Le 10 piu' estese:", "", "| zona | km2 | celle |", "|---|---:|---:|"]
    rep += [f"| {r.zona} | {r.area_km2:,.0f} | {r.n_celle:.0f} |"
            for r in ok.sort_values("area_km2", ascending=False).head(10).itertuples()]
    if candidati:
        rep += ["", "Non collegate (si correggono in raw/turismo/nps_codici_manuali.csv, colonne zona,codice_nps):",
                "", "| zona | candidati piu' simili (codice) |", "|---|---|"]
        rep += [f"| {z} | " + ", ".join(f"{k} ({cand_codici[k]})" for k in c) + " |" for z, c in candidati.items()]
    rep += ["", "Collegamento delle unita':", "", "| modo | unita' |", "|---|---:|"]
    rep += [f"| {k} | {n} |" for k, n in unita.collegamento.fillna("nessuno").value_counts().items()]
    dubbi = unita[unita.collegamento.isin(["nome proprio", "suddivisione"])]
    if len(dubbi):
        rep += ["", "Collegate senza il nome completo (da controllare a occhio):", "",
                "| zona | confine NPS |", "|---|---|"]
        rep += [f"| {r.zona} | {r.nome_nps} ({r.codice_nps}) |" for r in dubbi.itertuples()]
    rep += ["", "## Regioni NUTS 2", "",
            "Ogni codice prende il confine della versione NUTS piu' recente che lo contiene; per ogni paese e anno si "
            "usano le regioni con il dato, dalla versione piu' recente, scartando quelle che si sovrappongono per piu' "
            f"del {SOVRAPPOSIZIONE_MAX:.0%} a quelle gia' scelte (doppioni). Aggregati UE ed extra-regio esclusi.", "",
            "| esito | regioni |", "|---|---:|"]
    rep += [f"| {k} | {n} |" for k, n in regioni.esito.fillna("?").value_counts().items()]
    rep += ["", "Versione dei confini delle regioni usate: " + ", ".join(
        f"{v}: {n}" for v, n in regioni[regioni.esito == "confine"].versione_nuts.value_counts().sort_index().items())]
    rok = regioni[regioni.esito == "confine"]
    rfuori = regioni[regioni.esito == "fuori_perimetro"]
    if len(rfuori):
        rep += ["", "Fuori perimetro (riquadro europeo, Russia, Ucraina, Bielorussia, Georgia, Turchia): "
                + ", ".join(f"{r.nuts2} {r.nome}" for r in rfuori.itertuples())]
    rep += ["", f"Celle per regione: mediana {rok.n_celle.median():.0f}, massimo {rok.n_celle.max():.0f}.", ""]
    piu_versioni = controllo[controllo.versioni.str.contains(r"\+") | (controllo.doppioni > 0)]
    scoperti = controllo[controllo.copertura < COPERTURA_MIN]
    rep += [f"Paesi e anni con regioni di piu' versioni o con doppioni scartati: {len(piu_versioni)} su "
            f"{len(controllo)}.", "",
            f"Paesi e anni con meno del {COPERTURA_MIN:.0%} della superficie coperta (dati mancanti):", ""]
    if len(scoperti):
        rep += ["| paese | anno | regioni | versioni | copertura |", "|---|---:|---:|---|---:|"]
        rep += [f"| {r.paese} | {r.anno} | {r.regioni} | {r.versioni} | {r.copertura:.0%} |"
                for r in scoperti.itertuples()]
    else:
        rep += ["nessuno"]
    rep += ["", "Per paese (anni, versioni usate, doppioni scartati):", "",
            "| paese | anni | versioni | doppioni | copertura minima |", "|---|---|---|---:|---:|"]
    for paese, g in controllo.groupby("paese"):
        rep.append(f"| {paese} | {g.anno.min()}-{g.anno.max()} ({len(g)}) | "
                   + ", ".join(sorted(set("+".join(g.versioni).split("+")))) + f" | {g.doppioni.sum()} | "
                   f"{g.copertura.min():.0%} |")
    rep += [""]
    (OUT / "report_celle_turismo.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep))
    print(f"\nScritti in {OUT.relative_to(ROOT)}/: unita_nps.parquet, regioni_nuts2.parquet, "
          f"celle_turismo.parquet ({len(celle):,} righe), report_celle_turismo.md")


if __name__ == "__main__":
    main()