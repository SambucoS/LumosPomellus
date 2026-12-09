"""Esegue in Neo4j uno o piu' file .cypher e ne stampa i risultati; con --profile salva anche il piano di PROFILE.

Uso (dalla cartella principale del repository, con Neo4j acceso):
  export NEO4J_PASSWORD=la_password     # e, se serve, NEO4J_URI=bolt://localhost:7687
  python homework2/neo4j/esegui.py homework2/neo4j/queries/OP1.cypher
  python homework2/neo4j/esegui.py homework2/neo4j/queries/*.cypher
  python homework2/neo4j/esegui.py homework2/neo4j/queries/OP3.cypher --profile homework2/neo4j/profile/OP3_dopo.txt
  python homework2/neo4j/esegui.py homework2/neo4j/schema/vincoli.cypher          # piu' istruzioni separate da ;
  python homework2/neo4j/esegui.py -c "DROP INDEX misura_anno IF EXISTS"         # un'istruzione al volo

Un file puo' contenere piu' istruzioni, ciascuna chiusa da ; a fine riga (i commenti // sono ammessi);
con --profile il file deve contenerne una sola.
Con --profile la query viene eseguita --ripeti volte (default 3, per avere la cache calda): il file riporta il piano
dell'ultima esecuzione, con operatore, db hits e righe per ogni passo, e i tempi di tutte le esecuzioni.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from neo4j import GraphDatabase

URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
UTENTE = os.environ.get("NEO4J_USER", "neo4j")


def istruzioni(testo):
    """Divide il testo in istruzioni: ognuna finisce con ; a fine riga."""
    blocchi, corrente = [], []
    for riga in testo.splitlines():
        corrente.append(riga)
        if riga.rstrip().endswith(";"):
            blocchi.append("\n".join(corrente).rstrip()[:-1])
            corrente = []
    if "\n".join(corrente).strip():
        blocchi.append("\n".join(corrente))
    # tiene solo i blocchi con qualcosa oltre ai commenti
    return [b.strip() for b in blocchi
            if any(r.strip() and not r.strip().startswith("//") for r in b.splitlines())]


def db_hits_totali(nodo):
    return nodo.get("dbHits", 0) + sum(db_hits_totali(f) for f in nodo.get("children", []))


def piano(nodo, livello=0, righe=None):
    """Albero del piano, dalla radice (ultimo operatore) alle foglie (accesso ai dati)."""
    righe = [] if righe is None else righe
    dettagli = (nodo.get("args") or {}).get("Details", "")
    righe.append(f"{'  ' * livello}+{nodo.get('operatorType', '?')}  "
                 f"[righe {nodo.get('rows', 0)}, db hits {nodo.get('dbHits', 0)}]  {dettagli}")
    for figlio in nodo.get("children", []):
        piano(figlio, livello + 1, righe)
    return righe


def operatori_di_accesso(nodo, trovati=None):
    """Operatori che leggono i dati dal grafo (scansioni, ricerche per indice, ecc.)."""
    trovati = [] if trovati is None else trovati
    nome = nodo.get("operatorType", "")
    if any(k in nome for k in ("Scan", "Seek", "ByLabel", "ByType", "ByElementId", "ById")):
        trovati.append(nome.split("@")[0])
    for figlio in nodo.get("children", []):
        operatori_di_accesso(figlio, trovati)
    return trovati


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="*")
    ap.add_argument("-c", "--comando", action="append", default=[], help="istruzione Cypher da eseguire (ripetibile)")
    ap.add_argument("--profile", metavar="USCITA", help="esegue con PROFILE e salva il piano in questo file")
    ap.add_argument("--ripeti", type=int, default=3, help="esecuzioni con --profile (si riporta l'ultima)")
    args = ap.parse_args()
    if args.profile and (len(args.file) != 1 or args.comando):
        sys.exit("--profile vuole un solo file .cypher")
    lavori = [(f"-c {c}", [c.rstrip().rstrip(";")]) for c in args.comando]
    lavori += [(f, istruzioni(Path(f).read_text(encoding="utf-8"))) for f in args.file]
    if not lavori:
        sys.exit("indicare almeno un file .cypher o un --comando")

    password = os.environ.get("NEO4J_PASSWORD")
    driver = GraphDatabase.driver(URI, auth=(UTENTE, password) if password else None)
    with driver.session() as s:
        for f, elenco in lavori:
            print(f"==== {f}")
            if not args.profile:
                for query in elenco:
                    res = s.run(query)
                    righe = [r.data() for r in res]
                    somm = res.consume()
                    for r in righe:
                        print(json.dumps(r, ensure_ascii=False, default=str))
                    ms = somm.result_available_after + somm.result_consumed_after
                    print(f"-- {len(righe)} righe, {ms} ms")
                continue
            if len(elenco) != 1:
                sys.exit("--profile vuole un file con una sola istruzione")
            query = elenco[0]
            tempi = []
            for _ in range(max(1, args.ripeti)):
                res = s.run("PROFILE " + query)
                righe = [r.data() for r in res]
                somm = res.consume()
                tempi.append(somm.result_available_after + somm.result_consumed_after)
            prof = somm.profile
            testo = [
                f"File: {f}",
                f"Righe restituite: {len(righe)}",
                f"db hits totali: {db_hits_totali(prof)}",
                f"Operatori di accesso: {', '.join(operatori_di_accesso(prof)) or '-'}",
                f"Tempi (ms) delle {len(tempi)} esecuzioni: {tempi}  -> riportato: {tempi[-1]}",
                "",
                "Piano (PROFILE, ultima esecuzione):",
                *piano(prof),
            ]
            Path(args.profile).parent.mkdir(parents=True, exist_ok=True)
            Path(args.profile).write_text("\n".join(testo) + "\n", encoding="utf-8")
            print("\n".join(testo[:5]))
            print(f"-- piano salvato in {args.profile}")
    driver.close()


if __name__ == "__main__":
    main()
