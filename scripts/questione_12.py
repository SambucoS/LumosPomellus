import duckdb
duckdb.sql("""
    SELECT c.zona,
           count(*) AS pixel,
           count(*) FILTER (WHERE s.g_acqua > 50)          AS in_acqua,
           count(*) FILTER (WHERE s.g_suolo_nudo_neve > 50) AS suolo_nudo_o_neve,
           count(*) FILTER (WHERE s.stato <> 'ok')         AS senza_dato
    FROM 'processed/controllo/celle_controllo.csv' c
    JOIN 'processed/controllo/copertura_suolo.csv' s USING (cella_id)
    GROUP BY 1
""").show()