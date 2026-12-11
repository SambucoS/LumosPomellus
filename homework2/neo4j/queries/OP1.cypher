// OP1 — Scheda di una cella: osservazioni, pixel, stazioni con sostanze sopra soglia, turismo.
// Equivalente MongoDB: homework1/queries/P2_scheda_area.js
// In MongoDB sono cinque $lookup su altrettante raccolte; qui ogni blocco CALL parte dalla cella
// e aggiunge una colonna alla sua unica riga.
// Stesso risultato di P2 su lucciole_sample (cella 851fb013fffffff, anno 2023).
// Il valore di luce, perdita e usi dei pixel è quello dell'anno richiesto (P2 prende per ogni pixel
// l'ultimo anno con dato <= anno): coincidono quando i pixel hanno il dato nell'anno.
// Dove nessuna zona o regione copre la cella, visite_cella e notti_cella sono null (non 0), come in P2.
WITH '851fb013fffffff' AS h3, 2023 AS anno
MATCH (c:Cella {h3: h3})

CALL (c, anno) {
  MATCH (c)<-[:IN_CELLA]-(:Pixel)<-[:SU_PIXEL]-(o:Osservazione)
  WHERE o.anno = anno
  WITH o.fonte AS fonte, o.presente AS presente, count(o) AS n
  ORDER BY fonte, presente DESC
  RETURN collect({n: n, fonte: fonte, presente: presente}) AS osservazioni
}

CALL (c, anno) {
  MATCH (c)<-[:IN_CELLA]-(p:Pixel)
  WITH anno, p.tipo AS tipo,
       count(p) AS n_pixel,
       avg(p['luce_nw_' + toString(anno)]) AS luce_media,
       avg(p['perdita_cum_pct_' + toString(anno)]) AS perdita_media,
       avg(p.uso_bosco) AS bosco_medio,
       avg(p.uso_prati) AS prati_medi
  ORDER BY tipo
  RETURN collect({pixel: n_pixel, luce_media: luce_media, anno_luce: anno,
                  perdita_media: perdita_media, bosco_medio: bosco_medio,
                  prati_medi: prati_medi, tipo: tipo}) AS pixel
}

CALL (c, anno) {
  MATCH (c)<-[:COPRE]-(s:Stazione)-[:HA_MISURA]->(m:Misura {anno: anno, nel_perimetro: true})
  OPTIONAL MATCH (m)-[cont:CONTIENE {supera_eqs_media: true}]->(sost:Sostanza)
  WITH s.id AS id, collect(CASE WHEN sost IS NOT NULL THEN {
         id: sost.id, nome: sost.nome,
         soglia_ug_l: sost.eqs_media_annua_ug_l,
         media_ug_l: cont.media_ug_l,
         giudicabile: coalesce(cont.loq_mediano_ug_l, 0) <= sost.eqs_media_annua_ug_l
       } END) AS sopra
  RETURN count(id) AS stazioni_misurate,
         collect({stazione_id: id, sopra: sopra}) AS misure_sopra_soglia
}

CALL (c, anno) {
  OPTIONAL MATCH (z:ZonaTuristica)-[cz:COPRE]->(c)
  OPTIONAL MATCH (z)-[:HA_VISITE]->(v:Visite {anno: anno})
  RETURN CASE WHEN count(DISTINCT z) = 0 THEN null
              ELSE sum(cz.peso * coalesce(v.visite, 0)) END AS visite_cella
}

CALL (c, anno) {
  OPTIONAL MATCH (rg:RegioneTurismo)-[cr:COPRE]->(c)
  OPTIONAL MATCH (rg)-[:HA_NOTTI]->(n:Notti {anno: anno})
  RETURN CASE WHEN count(DISTINCT rg) = 0 THEN null
              ELSE sum(cr.peso * coalesce(n.notti, 0)) END AS notti_cella
}

RETURN c.h3 AS cella, anno, pixel, osservazioni,
       stazioni_misurate, misure_sopra_soglia, visite_cella, notti_cella;
