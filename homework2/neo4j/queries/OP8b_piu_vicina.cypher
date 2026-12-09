// OP8 (b) — La stazione piu' vicina, in celle, con una sostanza sopra soglia (dove giudicabile), e il percorso.
// SHORTEST 1 e' la forma GQL/Cypher 25 di shortestPath: cerca il percorso piu' corto fino a una cella
// che soddisfa la condizione, senza fissare prima la cella di arrivo.
// Attenzione: con la cella di arrivo non fissata il pianificatore puo' scegliere di partire dalle celle candidate;
// con un filtro diverso (solo insetticidi, partenza da Firenze) la stessa forma non terminava (vedi relazione, sez. 7).
WITH '8544ca03fffffff' AS h3, 2019 AS anno          // Great Smoky Mountains (Elkmont)
MATCH p = SHORTEST 1 (:Cella {h3: h3})-[:VICINA]->{0,15}
          (c:Cella WHERE EXISTS {
             (c)<-[:COPRE]-(:Stazione)-[:HA_MISURA]->(:Misura {anno: anno})-[r:CONTIENE {supera_eqs_media: true}]->(x:Sostanza)
             WHERE coalesce(r.loq_mediano_ug_l, 1e9) <= x.eqs_media_annua_ug_l })
MATCH (st:Stazione)-[:COPRE]->(c), (st)-[:HA_MISURA]->(:Misura {anno: anno})-[r:CONTIENE {supera_eqs_media: true}]->(x:Sostanza)
WHERE coalesce(r.loq_mediano_ug_l, 1e9) <= x.eqs_media_annua_ug_l
RETURN c.h3 AS cella_piu_vicina, length(p) AS distanza_in_celle, [n IN nodes(p) | n.h3] AS percorso,
       st.id AS stazione, collect(DISTINCT x.nome) AS sostanze
