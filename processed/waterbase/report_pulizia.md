# Report di pulizia – EEA Waterbase - Water Quality ICM, 2026

Perimetro: pesticidi dell'allegato 4 EEA (302 sostanze, di cui 109 insetticidi), matrice acqua, anni 1990–2025.

## Misure singole (DisaggregatedData)

| Passo | Righe |
|---|---|
| Righe nel file | 96.597.294 |
| Righe di pesticidi | 40.861.558 |
| – ok | 37.908.352 |
| – matrice diversa da acqua | 2.936.254 |
| – valore mancante (stato osservazione) | 15.698 |
| – fuori periodo | 1.225 |
| – unita di misura non convertibile | 29 |

Misure finali: **37.908.352** da 31.432 stazioni in 34 paesi, 298 sostanze, anni 1990–2025.
Sotto il limite di quantificazione: 35.658.367; segnalate come anomale dall'EEA: 125.819; da stazioni senza coordinate: 9.318.475.

## Medie annuali (AggregatedData)

| Passo | Righe |
|---|---|
| Righe nel file | 6.450.192 |
| – matrice diversa da acqua | 1.054.185 |
| – ok | 928.874 |
| – valore assente | 10.744 |
| – fuori periodo | 359 |

Medie annuali finali: **928.874** (rappresentano 6.868.976 campioni) da 11.562 stazioni in 32 paesi.
Combinazioni stazione–sostanza–anno presenti in entrambe le tabelle: 393.521 (l'EEA dichiara che le tabelle non si sovrappongono; in caso contrario prevalgono le misure singole).

## Stazioni

Stazioni nel file: 88.914; con coordinate: 69.821; usate dai dati sui pesticidi: 35.449.

## Chiavi dei dati

| Tabella | Chiave | Verifica |
|---|---|---|
| Misure singole | Nessuna chiave naturale; chiave artificiale dell'EEA `uid_eea` | 37.908.352 valori distinti su 37.908.352 righe. La combinazione naturale (stazione, schema, sostanza, data) si ripete in 150.119 casi (352.094 righe), per esempio più campioni nello stesso giorno, a profondità o con procedure diverse |
| Medie annuali | Composta: (stazione, schema, sostanza, anno) | 925.955 combinazioni distinte su 928.874 righe (le medie annuali non sono caricate in MongoDB) |
| Stazioni | Composta: (codice, schema di codifica) | 35.449 coppie su 35.449 righe, ma 34.772 codici: 677 codici compaiono in entrambi gli schemi (euMonitoringSiteCode, eionetMonitoringSiteCode), 484 con misure in entrambi |

Chiavi esterne: le misure rimandano alla stazione con (codice, schema) e alla sostanza con il codice EEA (`CAS_…`), che coincide esattamente con l'elenco delle sostanze. Le stazioni con misure in entrambi gli schemi sono la stessa stazione (stessa posizione, anni di misura che non si sovrappongono): in MongoDB diventano un solo documento con chiave = codice (vedi `docs/diario_mongodb.md`).
