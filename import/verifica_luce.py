#!/usr/bin/env python3
"""
Due verifiche sull'affidabilita' della luce Black Marble (questione aperta 13). Solo lettura.

  1. crolli di un solo anno: anni in cui un pixel normalmente illuminato (mediana >= 5 nW/cm2/sr)
     scende sotto il 30% del suo valore tipico (pixel con osservazioni, 2012-2023);
  2. poche notti utili: misure basate su meno di 10 notti senza nuvole, sopra e sotto i 60 gradi nord
     (pixel con osservazioni e pixel di controllo).

Uso:  python scripts/verifica_luce.py
"""
import duckdb

con = duckdb.connect()

print("\n1. CROLLI DI UN SOLO ANNO (pixel con osservazioni, 2012-2023)")
print(con.execute("""
    WITH l AS (
        SELECT cella_id, anno, luce_nw_cm2_sr AS luce,
               median(luce_nw_cm2_sr) OVER (PARTITION BY cella_id) AS mediana
        FROM 'processed/luce_celle.csv'
        WHERE anno BETWEEN 2012 AND 2023 AND luce_stato = 'ok')
    SELECT count(*) AS pixel_anno,
           count(*) FILTER (WHERE mediana >= 5 AND luce < 0.3 * mediana) AS crolli,
           count(DISTINCT cella_id) FILTER (WHERE mediana >= 5 AND luce < 0.3 * mediana) AS pixel_con_crolli,
           count(DISTINCT cella_id) FILTER (WHERE mediana >= 5) AS pixel_illuminati
    FROM l
""").df().to_string(index=False))

print("\n   crolli per anno:")
print(con.execute("""
    WITH l AS (
        SELECT anno, luce_nw_cm2_sr AS luce,
               median(luce_nw_cm2_sr) OVER (PARTITION BY cella_id) AS mediana
        FROM 'processed/luce_celle.csv'
        WHERE anno BETWEEN 2012 AND 2023 AND luce_stato = 'ok')
    SELECT anno, count(*) FILTER (WHERE mediana >= 5 AND luce < 0.3 * mediana) AS crolli
    FROM l GROUP BY 1 ORDER BY 1
""").df().to_string(index=False))

print("\n2. MISURE CON MENO DI 10 NOTTI UTILI")
for nome, file in (("pixel con osservazioni", "processed/luce_celle.csv"),
                   ("pixel di controllo", "processed/controllo/luce_celle.csv")):
    print(f"\n   {nome}:")
    print(con.execute(f"""
        SELECT CASE WHEN lat_centro >= 60 THEN 'oltre 60 N' ELSE 'sotto 60 N' END AS fascia,
               count(*) AS pixel_anno,
               count(*) FILTER (WHERE luce_n_osservazioni < 10) AS meno_di_10_notti,
               round(100.0 * count(*) FILTER (WHERE luce_n_osservazioni < 10) / count(*), 1) AS percentuale
        FROM '{file}'
        WHERE anno BETWEEN 2012 AND 2023 AND luce_stato = 'ok'
        GROUP BY 1 ORDER BY 1
    """).df().to_string(index=False))