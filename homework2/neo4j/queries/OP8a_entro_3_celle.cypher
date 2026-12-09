// OP8 (a) — Da una cella con lucciole, le stazioni con una sostanza sopra soglia (dove giudicabile) entro 3 celle,
// distanza per distanza (pattern a lunghezza variabile).
// Equivalente MongoDB: homework2/mongodb/OP8.py (l'applicazione calcola gli anelli con h3.grid_ring e usa $in)
WITH '851ea20bfffffff' AS h3, 2019 AS anno          // Firenze
MATCH path = (:Cella {h3: h3})-[:VICINA*0..3]->(c:Cella)
WITH c, anno, min(length(path)) AS distanza
MATCH (c)<-[:COPRE]-(st:Stazione)-[:HA_MISURA]->(:Misura {anno: anno})-[r:CONTIENE {supera_eqs_media: true}]->(x:Sostanza)
WHERE coalesce(r.loq_mediano_ug_l, 1e9) <= x.eqs_media_annua_ug_l
RETURN distanza, count(DISTINCT c) AS celle, count(DISTINCT st) AS stazioni, collect(DISTINCT x.nome) AS sostanze
ORDER BY distanza
