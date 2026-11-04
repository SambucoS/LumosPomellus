# Report di pulizia – Water Quality Portal (WQX 2.2)

Pesticidi (gruppo WQP 'Organics, Pesticide') in acque ambientali degli Stati Uniti, 1990–2025.

| Passo | Righe |
|---|---|
| Righe lette | 21.523.066 |
| Righe CSV illeggibili (scartate) | 0 |
| – ok | 19.523.234 |
| – campione di controllo qualita | 1.669.028 |
| – unita di misura non convertibile | 120.171 |
| – valore assente | 103.010 |
| – acqua non ambientale (pioggia, reflui, potabile...) | 94.648 |
| – non riportato o contaminazione | 12.975 |
| – di cui copie identiche della stessa analisi, rimosse | 206.267 |

Misure finali: **19.316.967** da 78.173 stazioni in 51 stati, 814 sostanze (di cui 188 abbinate all'elenco EEA, pari a 9.788.254 misure), anni 1990–2025.
Sotto il limite di quantificazione: 17.787.972; con sostanza rilevata: 2.028.105; da stazioni senza coordinate: 0.
Non rilevati riconosciuti dalla codifica: codice U nel qualificatore o nei commenti 2.121.585, valore zero o negativo 661.025.

Per fornitore: NWIS 10.352.377, STORET 8.930.154, STEWARDS 34.436.
Per categoria d'acqua (RW fiumi, LW laghi, GW falde, WE zone umide): RW 12.742.749, GW 5.181.709, LW 552.264, altro 544.935, TW 247.275, WE 37.362, CW 10.673.

Stazioni: 83.126, con coordinate 83.126. Datum delle coordinate: NAD83 67.036, UNKWN 8.492, WGS84 4.328, NAD27 3.119, OTHER 140, ASTRO 4, Unknown 4, GUAM 2, WAKE 1.

## Chiavi dei dati

| Tabella | Chiave | Verifica |
|---|---|---|
| Misure | Nessuna: il portale non dà un identificativo al risultato. La candidata naturale è (campione `ActivityIdentifier`, sostanza `CharacteristicName`) | 19.018.589 combinazioni distinte su 19.316.967 righe: 200.917 si ripetono (499.295 righe, per esempio la stessa sostanza con metodi o frazioni diversi); aggiungendo la frazione: 19.059.520 |
| Stazioni | Semplice: `MonitoringLocationIdentifier` (prefisso dell'organizzazione + codice) | 78.173 codici distinti su 78.173 righe |

Le misure vivono solo delle loro chiavi esterne: campione, stazione, organizzazione e sostanza. La sostanza è indicata per NOME, non per codice: 814 nomi, di cui 189 abbinati all'elenco EEA tramite `sostanze_wqp.csv` (stesso nome normalizzato o sinonimo). Nei caricamenti MongoDB le misure non entrano una per una: sono aggregate per stazione e anno, e la chiave di aggregazione diventa l'identità del documento.

Le righe in combinazioni ripetute sono il 2,6% del totale. Possono essere analisi diverse dello stesso campione (frazione disciolta e totale, metodi diversi) o righe duplicate dalla fonte. Le copie identiche vengono rimosse da questo script; le altre restano e nel caricamento in MongoDB (script 32) si conta per campione, non per riga (decisione D5 in `docs/decisioni_aperte.md`).
