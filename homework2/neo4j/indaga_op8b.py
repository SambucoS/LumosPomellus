"""Perche' OP8b con SHORTEST 1 non termina? Quattro formulazioni a confronto, con un limite di tempo.

Per ogni cella di partenza (Firenze ed Elkmont) e per ogni formulazione:
  1. EXPLAIN: gli operatori del piano che espandono i cammini (senza eseguire la query);
  2. esecuzione con un limite di tempo lato server (--timeout, default 30 s): tempo, righe, risultato.

Formulazioni:
  V1 SHORTEST 1 con la condizione di arrivo (EXISTS {...}) dentro il pattern: la forma proposta all'inizio;
  V2 SHORTEST 1 verso celle di arrivo calcolate prima (b IN arrivi): stessa ricerca, condizione banale;
  V3 shortestPath classico verso ogni cella di arrivo gia' legata, poi il minimo;
  V4 lunghezza variabile *0..15 e min(size(v)): la OP8b consegnata.

Uso (dalla cartella principale, Neo4j acceso, NEO4J_PASSWORD impostata):
  python homework2/neo4j/indaga_op8b.py
  python homework2/neo4j/indaga_op8b.py --timeout 60 --uscita homework2/neo4j/profile/indagine_op8b.txt
"""
import argparse
import os
import sys

from neo4j import GraphDatabase, Query
from neo4j.exceptions import Neo4jError

PARTENZE = {"Firenze": "851ea20bfffffff", "Elkmont": "8544ca03fffffff"}
ANNO = 2019

ARRIVO = """(c)<-[:COPRE]-(:Stazione)-[:HA_MISURA]->(:Misura {anno: $anno})
             -[r:CONTIENE {supera_eqs_media: true}]->(x:Sostanza)
             WHERE coalesce(r.loq_mediano_ug_l, 0) <= x.eqs_media_annua_ug_l"""

ARRIVI = """MATCH (t:Cella)<-[:COPRE]-(:Stazione)-[:HA_MISURA]->(:Misura {anno: $anno})
      -[r:CONTIENE {supera_eqs_media: true}]->(x:Sostanza)
WHERE coalesce(r.loq_mediano_ug_l, 0) <= x.eqs_media_annua_ug_l
WITH collect(DISTINCT t) AS arrivi"""

VARIANTI = {
    "V1 SHORTEST + EXISTS nel pattern": f"""
MATCH p = SHORTEST 1 (:Cella {{h3: $h3}})-[:VICINA]->{{0,15}}
          (c:Cella WHERE EXISTS {{ {ARRIVO} }})
RETURN c.h3 AS arrivo, length(p) AS distanza""",
    "V2 SHORTEST + arrivi gia' calcolati": f"""
{ARRIVI}
MATCH (a:Cella {{h3: $h3}})
MATCH p = SHORTEST 1 (a)-[:VICINA]->{{0,15}}(c:Cella WHERE c IN arrivi)
RETURN c.h3 AS arrivo, length(p) AS distanza""",
    "V3 shortestPath verso ogni arrivo": f"""
{ARRIVI}
MATCH (a:Cella {{h3: $h3}})
UNWIND arrivi AS c
MATCH p = shortestPath((a)-[:VICINA*0..15]->(c))
WITH c, length(p) AS distanza ORDER BY distanza LIMIT 1
RETURN c.h3 AS arrivo, distanza""",
    "V4 *0..15 + min(size(v)) (consegnata)": """
MATCH (a:Cella {h3: $h3})-[v:VICINA*0..15]->(c:Cella)
WITH c, min(size(v)) AS distanza
WHERE EXISTS { """ + ARRIVO + """ }
WITH c, distanza ORDER BY distanza LIMIT 1
RETURN c.h3 AS arrivo, distanza""",
}

ESPANSIONI = ("Shortest", "VarLength", "Expand", "Repeat", "Trail", "Bfs", "NodeByLabelScan", "IndexSeek")


def operatori(nodo, trovati):
    nome = nodo.get("operatorType", "") if isinstance(nodo, dict) else nodo.operator_type
    figli = nodo.get("children", []) if isinstance(nodo, dict) else nodo.children
    if any(k in nome for k in ESPANSIONI):
        trovati.append(nome.split("@")[0])
    for f in figli:
        operatori(f, trovati)
    return trovati


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--timeout", type=float, default=30.0, help="secondi per ogni esecuzione")
    p.add_argument("--neo4j-db", default=None)
    p.add_argument("--uscita", default=None)
    a = p.parse_args()
    password = os.environ.get("NEO4J_PASSWORD") or sys.exit("Impostare NEO4J_PASSWORD")
    driver = GraphDatabase.driver(os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
                                  auth=(os.environ.get("NEO4J_USER", "neo4j"), password))
    righe = []
    with driver.session(database=a.neo4j_db) as s:
        for luogo, h3 in PARTENZE.items():
            for nome, q in VARIANTI.items():
                par = {"h3": h3, "anno": ANNO}
                piano = s.run("EXPLAIN " + q, par).consume().plan
                ops = " > ".join(dict.fromkeys(operatori(piano, [])))
                try:
                    res = s.run(Query(q, timeout=a.timeout), par)
                    dati = [r.data() for r in res]
                    sm = res.consume()
                    esito = f"{sm.result_available_after + sm.result_consumed_after} ms, {dati or 'nessun arrivo'}"
                except Neo4jError as e:
                    esito = (f"NON TERMINATA entro {a.timeout:g} s" if "Timed" in (e.code or "") or "timeout" in str(e).lower()
                             else f"errore {e.code}: {str(e)[:200]}")
                riga = f"[{luogo}] {nome}\n    piano: {ops}\n    esito: {esito}"
                print(riga, flush=True)
                righe.append(riga)
    driver.close()
    if a.uscita:
        with open(a.uscita, "w", encoding="utf-8") as f:
            f.write("\n".join(righe) + "\n")


if __name__ == "__main__":
    main()
