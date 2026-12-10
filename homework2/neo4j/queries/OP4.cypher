// OP4 — Pressioni a confronto in una cella e nelle 6 adiacenti, con e senza lucciole.
// Equivalente MongoDB: homework1/queries/P3_pressioni_confronto.js
WITH '8544ca03fffffff' AS h3, 2023 AS anno
MATCH (:Cella {h3: h3})-[:VICINA*0..1]->(c:Cella)
MATCH (p:Pixel)-[:IN_CELLA]->(c)
WITH c, anno, p.tipo AS tipo,
     count(p) AS n,
     sum(p.lucciole) AS lucciole,
     avg(p.chioma_2000_pct) AS chioma_media,
     avg(p.uso_bosco) AS bosco_medio,
     avg(p['luce_nw_' + toString(anno)]) AS luce_media,
     avg(p['perdita_cum_pct_' + toString(anno)]) AS perdita_media
CALL (c, anno) {
  OPTIONAL MATCH (c)<-[k:COPRE]-(z:ZonaTuristica)
  OPTIONAL MATCH (z)-[:HA_VISITE]->(v:Visite {anno: anno})
  RETURN collect(CASE WHEN z IS NOT NULL THEN {_id: z.id, quota: v.visite * k.peso} END) AS zone_USA,
         CASE WHEN count(z) > 0 THEN sum(v.visite * k.peso) END AS visite_cella
}
CALL (c, anno) {
  OPTIONAL MATCH (c)<-[k:COPRE]-(rg:RegioneTurismo)
  OPTIONAL MATCH (rg)-[:HA_NOTTI]->(nt:Notti {anno: anno})
  RETURN collect(CASE WHEN rg IS NOT NULL THEN {_id: rg.nome, quota: nt.notti * k.peso} END) AS regioni_UE,
         CASE WHEN count(rg) > 0 THEN sum(nt.notti * k.peso) END AS notti_cella
}
RETURN c.h3 AS cella, tipo, n, lucciole, chioma_media, bosco_medio, luce_media, perdita_media,
       zone_USA, regioni_UE, visite_cella, notti_cella
ORDER BY luce_media DESC;
