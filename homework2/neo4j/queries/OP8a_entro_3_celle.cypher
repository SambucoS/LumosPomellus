// OP8 (a) — Da una cella con lucciole, le stazioni con una sostanza sopra soglia (dove giudicabile) entro 3 celle,
// distanza per distanza (pattern a lunghezza variabile).
// Equivalente MongoDB: homework2/mongodb/OP8.py (l'applicazione calcola gli anelli con h3.grid_ring e usa $in)
WITH '851ea20bfffffff' AS h3, 2019 AS anno

MATCH (c:Cella {h3: h3})-[v:VICINA*0..3]->(c1:Cella)
WITH c1, anno, min(size(v)) AS distanza

MATCH (c1)<-[:COPRE]-(st:Stazione)-[:HA_MISURA]->(m:Misura {anno: anno})
MATCH (m)-[cont:CONTIENE {supera_eqs_media: true}]->(sost:Sostanza)
WHERE coalesce(cont.loq_mediano_ug_l, 0) <= sost.eqs_media_annua_ug_l

RETURN distanza,
       count(DISTINCT c1) AS celle,
       count(DISTINCT st) AS stazioni,
       collect(DISTINCT sost.nome) AS sostanze
ORDER BY distanza;
