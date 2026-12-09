// OP4 — Pressioni a confronto in una cella e nelle 6 adiacenti, con e senza lucciole.
// Equivalente MongoDB: homework1/queries/P3_pressioni_confronto.js
// In MongoDB i vicini li calcola l'applicazione (h3.grid_disk) e li passa con $in; qui sono le relazioni VICINA.
WITH '8544ca17fffffff' AS h3, 2023 AS anno
MATCH (:Cella {h3: h3})-[:VICINA*0..1]->(c:Cella)
MATCH (p:Pixel)-[:IN_CELLA]->(c)
WITH c, anno, p.tipo = 'osservazione' AS con_lucciole,
     count(p) AS pixel,
     avg(p['luce_nw_' + toString(anno)]) AS luce_media,
     avg(p['perdita_cum_pct_' + toString(anno)]) AS perdita_cumulata_media_pct,
     avg(p.uso_bosco) AS bosco_medio_pct
CALL (c, anno) {
  OPTIONAL MATCH (z:ZonaTuristica)-[k:COPRE]->(c)
  OPTIONAL MATCH (z)-[:HA_VISITE]->(v:Visite {anno: anno})
  RETURN round(coalesce(sum(v.visite * k.peso), 0)) AS visite_nella_cella
}
RETURN c.h3 AS cella, con_lucciole, pixel, luce_media, perdita_cumulata_media_pct, bosco_medio_pct, visite_nella_cella
ORDER BY visite_nella_cella DESC, cella, con_lucciole DESC
