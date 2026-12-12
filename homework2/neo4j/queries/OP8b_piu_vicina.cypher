// OP8 (b) — La stazione piu' vicina, in celle, con una sostanza sopra soglia (dove giudicabile), e il percorso.
WITH '851ea20bfffffff' AS h3, 2019 AS anno

MATCH (c:Cella {h3: h3})-[v:VICINA*0..15]->(c1:Cella)

 WITH c1, anno, min(size(v)) AS distanza
MATCH (c1)<-[:COPRE]-(st:Stazione)-[:HA_MISURA]->(m:Misura {anno: anno})
MATCH (m)-[cont:CONTIENE {supera_eqs_media: true}]->(sost:Sostanza)
WHERE coalesce(cont.loq_mediano_ug_l, 0) <= sost.eqs_media_annua_ug_l

WITH c1, distanza,
     collect(DISTINCT st.id) AS stazioni,
     collect(DISTINCT sost.nome) AS sostanze

WITH min(distanza) AS dmin,
     collect({cella: c1.h3, distanza: distanza, stazioni: stazioni, sostanze: sostanze}) AS righe

UNWIND righe AS r
WITH r, dmin
WHERE r.distanza = dmin
RETURN r.cella AS cella_piu_vicina,
       r.distanza AS distanza_in_celle,
       r.stazioni AS stazioni,
       r.sostanze AS sostanze;