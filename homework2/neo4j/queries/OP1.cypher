// OP1 — Scheda di un'area: per una cella e un anno, lucciole e pressioni.
// Equivalente MongoDB: homework1/queries/P2_scheda_area.js
// Attraversamento su 3 livelli: Cella <-COPRE- Stazione -HA_MISURA-> Misura -CONTIENE-> Sostanza
WITH '8544ca03fffffff' AS h3, 2019 AS anno
MATCH (c:Cella {h3: h3})
CALL (c, anno) {
  OPTIONAL MATCH (o:Osservazione)-[:IN_CELLA]->(c)
  WHERE o.anno = anno
  WITH o.fonte AS fonte, count(o) AS record, sum(CASE WHEN o.presente THEN 1 ELSE 0 END) AS con_lucciole
  WHERE fonte IS NOT NULL
  RETURN collect({fonte: fonte, record: record, con_lucciole: con_lucciole}) AS lucciole
}
CALL (c, anno) {
  MATCH (p:Pixel)-[:IN_CELLA]->(c)
  // la luce dei pixel di controllo c'e' solo per 2012, 2017 e 2023: si usa l'ultimo anno disponibile
  WITH p, [y IN range(anno, 2012, -1) WHERE p['luce_nw_' + toString(y)] IS NOT NULL][0] AS anno_luce, anno
  WITH p.tipo AS tipo, count(p) AS pixel, max(anno_luce) AS anno_luce,
       avg(p['luce_nw_' + toString(anno_luce)]) AS luce_media,
       avg(p['perdita_cum_pct_' + toString(anno)]) AS perdita_cumulata_media_pct,
       avg(p.uso_bosco) AS bosco_medio_pct, avg(p.uso_urbano) AS urbano_medio_pct
  RETURN collect({tipo: tipo, pixel: pixel, anno_luce: anno_luce, luce_media: luce_media,
                  perdita_cumulata_media_pct: perdita_cumulata_media_pct,
                  bosco_medio_pct: bosco_medio_pct, urbano_medio_pct: urbano_medio_pct}) AS luce_e_suolo
}
CALL (c, anno) {
  OPTIONAL MATCH (st:Stazione)-[:COPRE]->(c), (st)-[:HA_MISURA]->(m:Misura {anno: anno})
  OPTIONAL MATCH (m)-[r:CONTIENE {supera_eqs_media: true}]->(x:Sostanza)
  WITH count(DISTINCT st) AS stazioni,
       collect(DISTINCT CASE WHEN x IS NOT NULL THEN
         {nome: x.nome, limite_ug_l: r.loq_mediano_ug_l, soglia_ug_l: x.eqs_media_annua_ug_l,
          giudicabile: coalesce(r.loq_mediano_ug_l, 1e9) <= x.eqs_media_annua_ug_l} END) AS sopra
  RETURN {stazioni: stazioni, sostanze_sopra_soglia: sopra} AS pesticidi
}
CALL (c, anno) {
  OPTIONAL MATCH (z:ZonaTuristica)-[k:COPRE]->(c)
  OPTIONAL MATCH (z)-[:HA_VISITE]->(v:Visite {anno: anno})
  RETURN collect(CASE WHEN z IS NOT NULL THEN
           {zona: z.id, nota_per_lucciole: z.nota_per_lucciole, visite_nella_cella: round(v.visite * k.peso)} END) AS zone
}
CALL (c, anno) {
  OPTIONAL MATCH (g:RegioneTurismo)-[k:COPRE]->(c)
  OPTIONAL MATCH (g)-[:HA_NOTTI]->(n:Notti {anno: anno})
  RETURN collect(CASE WHEN g IS NOT NULL THEN {regione: g.id, notti_nella_cella: round(n.notti * k.peso)} END) AS regioni
}
RETURN c.h3 AS cella, anno, lucciole, luce_e_suolo, pesticidi, {zone: zone, regioni: regioni} AS turismo
