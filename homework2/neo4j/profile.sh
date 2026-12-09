#!/usr/bin/env bash
# Misure di PROFILE prima e dopo ogni indice (sezione 4 della relazione).
# Uso, dalla cartella principale del repository, con Neo4j acceso e NEO4J_PASSWORD impostata:
#   bash homework2/neo4j/profile.sh
# Ogni misura ripete la query 3 volte (cache calda) e salva il piano in homework2/neo4j/profile/.
set -e
E="python homework2/neo4j/esegui.py"
Q=homework2/neo4j/queries
P=homework2/neo4j/profile
mkdir -p "$P"

echo "## 0. Stato iniziale: nessun indice candidato"
$E -c "DROP INDEX misura_anno IF EXISTS" -c "DROP INDEX osservazione_anno IF EXISTS" -c "DROP INDEX contiene_supera IF EXISTS"

echo "## 1. Cella(h3), l'indice del vincolo di unicita' — OP1 (partenza dalla cella)"
$E -c "DROP CONSTRAINT cella_h3 IF EXISTS"
$E $Q/OP1.cypher --profile $P/OP1_cella_h3_prima.txt
$E -c "CREATE CONSTRAINT cella_h3 IF NOT EXISTS FOR (c:Cella) REQUIRE c.h3 IS UNIQUE" -c "CALL db.awaitIndexes(600)"
$E $Q/OP1.cypher --profile $P/OP1_cella_h3_dopo.txt

echo "## 2. Misura(anno) — OP3 (filtro sugli anni 2012-2023)"
$E $Q/OP3.cypher --profile $P/OP3_misura_anno_prima.txt
$E -c "CREATE INDEX misura_anno IF NOT EXISTS FOR (m:Misura) ON (m.anno)" -c "CALL db.awaitIndexes(600)"
$E $Q/OP3.cypher --profile $P/OP3_misura_anno_dopo.txt

echo "## 3. Osservazione(anno) — OP1 (osservazioni della cella nell'anno)"
$E $Q/OP1.cypher --profile $P/OP1_osservazione_anno_prima.txt
$E -c "CREATE INDEX osservazione_anno IF NOT EXISTS FOR (o:Osservazione) ON (o.anno)" -c "CALL db.awaitIndexes(600)"
$E $Q/OP1.cypher --profile $P/OP1_osservazione_anno_dopo.txt

echo "## 4. CONTIENE(supera_eqs_media) — OP8a (superamenti entro 3 celle)"
$E $Q/OP8a_entro_3_celle.cypher --profile $P/OP8a_contiene_supera_prima.txt
$E -c "CREATE INDEX contiene_supera IF NOT EXISTS FOR ()-[r:CONTIENE]-() ON (r.supera_eqs_media)" -c "CALL db.awaitIndexes(600)"
$E $Q/OP8a_entro_3_celle.cypher --profile $P/OP8a_contiene_supera_dopo.txt

echo "## 5. Indici scartati: si tolgono (vedi relazione, sezione 4)"
$E -c "DROP INDEX misura_anno IF EXISTS" -c "DROP INDEX osservazione_anno IF EXISTS" -c "DROP INDEX contiene_supera IF EXISTS"
$E -c "SHOW INDEXES YIELD name, type, entityType, labelsOrTypes, properties"

echo "## Fatto. Riepilogo:"
for f in "$P"/*.txt; do echo "-- $(basename "$f")"; sed -n '2,5p' "$f"; done
