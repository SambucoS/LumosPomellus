-- Cubo GBIF dello sforzo di osservazione: occorrenze di insetti (classe Insecta)
-- per cella MGRS da 1 km e anno, in USA, Canada ed Europa, 1990-2025.
-- Nota (22/10/2026): il Canada e' stato poi escluso dal progetto (docs/decisioni_aperte.md, D3).
-- La query resta com'era stata inviata, per riprodurre esattamente il download;
-- le celle canadesi vengono scartate nell'aggregazione sulle celle H3.
-- Generato dall'interfaccia "Occurrence cube" di gbif.org (Edit as SQL).
--
-- Correzione rispetto alla versione generata dal sito: il filtro geografico
-- usava AND tra paese (US, CA) e continente (EUROPE), condizione impossibile;
-- ora e' un OR racchiuso tra parentesi.
-- 'H6' = classe Insecta nel Catalogue of Life (stessa tassonomia del download delle lucciole).
SELECT
  occurrence.kingdom kingdom,
  occurrence.kingdomkey kingdomkey,
  occurrence.phylum phylum,
  occurrence.phylumkey phylumkey,
  occurrence.class class,
  occurrence.classkey classkey,
  "year",
  GBIF_MGRSCODE(1000, decimallatitude, decimallongitude, COALESCE(coordinateuncertaintyinmeters, 1000)) mgrscellcode,
    SUM(COUNT(*)) OVER (
      PARTITION BY occurrence.kingdomkey, GBIF_MGRSCODE(1000, decimallatitude, decimallongitude, COALESCE(coordinateuncertaintyinmeters, 1000)), "year") kingdomcount,
    SUM(COUNT(*)) OVER (
      PARTITION BY occurrence.phylumkey, GBIF_MGRSCODE(1000, decimallatitude, decimallongitude, COALESCE(coordinateuncertaintyinmeters, 1000)), "year") phylumcount,
  COUNT(*) occurrences,
  MIN(GBIF_TEMPORALUNCERTAINTY(eventdate, eventtime)) mintemporaluncertainty,
  MIN(COALESCE(coordinateuncertaintyinmeters, 1000)) mincoordinateuncertaintyinmeters
FROM
  occurrence
WHERE
  occurrence.occurrencestatus IN ('PRESENT')
  AND ARRAYS_OVERLAP(occurrence.taxonkeys, ARRAY('H6'))
  AND (occurrence.countrycode IN ('US', 'CA') OR occurrence.continent IN ('EUROPE'))
  AND (occurrence."year" >= 1990 AND occurrence."year" <= 2025)
  AND occurrence.hasgeospatialissues = FALSE
  AND NOT GBIF_STRINGARRAYCONTAINS(occurrence.taxonomicissue, 'TAXON_MATCH_FUZZY', TRUE)
  AND (occurrence.distancefromcentroidinmeters >= 2000.0 OR occurrence.distancefromcentroidinmeters IS NULL)
  AND NOT occurrence.basisofrecord IN ('FOSSIL_SPECIMEN', 'LIVING_SPECIMEN')
  AND (occurrence.classkey IS NOT NULL AND occurrence."year" IS NOT NULL AND occurrence.hascoordinate = TRUE)
GROUP BY
  occurrence.kingdom,
  occurrence.kingdomkey,
  occurrence.phylum,
  occurrence.phylumkey,
  occurrence.class,
  occurrence.classkey,
  occurrence."year",
  GBIF_MGRSCODE(1000, decimallatitude, decimallongitude, COALESCE(coordinateuncertaintyinmeters, 1000))
