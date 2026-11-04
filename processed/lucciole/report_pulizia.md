# Pulizia delle lucciole: report

Eseguito il 2026-11-04 16:24 da `scripts/11_lucciole_pulizia.py` (17 s).

## Origine

- record nel download: 254.425
- record usa europa: 151.634
- record resto del mondo: 102.791
- rilievi 2008 2016: 25.478
- rilievi 2018 2023: 16.498

## Conteggi per fonte e area

| Fonte e area | Firefly Watch USA | GBIF Europa | GBIF USA |
|---|---|---|---|
| righe | 41.976 | 94.755 | 56.879 |
| nel perimetro | 41.425 | 93.921 | 56.772 |
| con coordinate nel perimetro (GBIF: presenze; FFW: rilievi con esito) | 41.355 | 92.394 | 53.094 |
| di cui 2012 2023 | 29.722 | 45.958 | 21.571 |
| usabili risoluzione 5 2012 2023 | 29.722 | 45.260 | 19.386 |
| eventi 2012 2023 (rappresentanti) | 29.722 | 32.737 | 17.457 |
| righe per M2 2012 2023 (filtri del cubo, incertezza fino a 10 km) | 0 | 45.196 | 19.283 |
| rilievi con presenza nota | 41.905 |  |  |
| rilievi senza lucciole | 7.836 |  |  |

## Problemi segnalati (un record puo' averne piu' d'uno)

| Fonte, area: problema | Record |
|---|---|
| Firefly Watch USA: data_impossibile | 13 |
| Firefly Watch USA: fuori_perimetro | 551 |
| Firefly Watch USA: longitudine_normalizzata | 16 |
| Firefly Watch USA: presenza_non_nota | 71 |
| Firefly Watch USA: riga_disallineata | 71 |
| GBIF Europa: assenza_dichiarata | 775 |
| GBIF Europa: coordinate_generalizzate | 22.872 |
| GBIF Europa: data_senza_giorno | 7.289 |
| GBIF Europa: doppione | 21.947 |
| GBIF Europa: errore_grave_posizione | 16 |
| GBIF Europa: fuori_filtri_cubo | 2.916 |
| GBIF Europa: fuori_perimetro | 834 |
| GBIF Europa: incertezza_alta | 1.759 |
| GBIF Europa: incertezza_ignota | 12.022 |
| GBIF Europa: non_identificata_a_specie | 2.161 |
| GBIF Europa: rappresentante_doppioni | 11.123 |
| GBIF Europa: senza_anno | 1.484 |
| GBIF Europa: senza_coordinate | 753 |
| GBIF USA: coordinate_generalizzate | 4.311 |
| GBIF USA: data_senza_giorno | 4.024 |
| GBIF USA: doppione | 6.472 |
| GBIF USA: errore_grave_posizione | 20 |
| GBIF USA: fuori_filtri_cubo | 7.966 |
| GBIF USA: fuori_perimetro | 107 |
| GBIF USA: incertezza_alta | 6.226 |
| GBIF USA: incertezza_ignota | 19.524 |
| GBIF USA: non_identificata_a_specie | 9.134 |
| GBIF USA: rappresentante_doppioni | 2.855 |
| GBIF USA: senza_anno | 5.442 |
| GBIF USA: senza_coordinate | 3.684 |

## Doppioni GBIF (nel perimetro, presenze con data al giorno e coordinate)

- gruppi: 13.978
- righe nei gruppi: 42.397
- righe in eccesso: 28.419
- righe in eccesso Europa: 21.947
- righe in eccesso USA: 6.472
