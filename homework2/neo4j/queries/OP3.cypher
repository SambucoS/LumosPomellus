// OP3 — Profilo di una sostanza, Europa e USA, 2012-2023 (aggregazione con WITH e count).
// Equivalente MongoDB: homework1/queries/P1_profilo_sostanza.js
// Come in MongoDB: superamenti contati solo dove giudicabili (limite di quantificazione <= soglia),
// frequenza calcolata sopra la soglia comune di rilevamento (n_sc, rilevate_sc).
WITH 'CAS_138261-41-3' AS sid
MATCH (x:Sostanza {id: sid})<-[r:CONTIENE]-(m:Misura)
WHERE 2012 <= m.anno <= 2023 AND m.nel_perimetro
WITH x, m.area AS area, r, coalesce(r.loq_mediano_ug_l, 1e9) <= x.eqs_media_annua_ug_l AS giudicabile
WITH x, area,
     count(*) AS stazioni_anno,
     sum(CASE WHEN giudicabile THEN 1 ELSE 0 END) AS giudicabili,
     sum(CASE WHEN giudicabile AND r.supera_eqs_media THEN 1 ELSE 0 END) AS sopra_soglia,
     sum(coalesce(r.n_sc, 0)) AS n_sc,
     sum(coalesce(r.rilevate_sc, 0)) AS rilevate_sc
RETURN area, x.nome AS nome, x.eqs_media_annua_ug_l AS soglia_ug_l,
       stazioni_anno, giudicabili, sopra_soglia, n_sc, rilevate_sc,
       round(toFloat(rilevate_sc) / n_sc, 3) AS freq_soglia_comune,
       round(toFloat(sopra_soglia) / giudicabili, 3) AS quota_sopra_tra_giudicabili
ORDER BY area
