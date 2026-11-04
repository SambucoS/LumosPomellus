# Report di pulizia – Water Quality Portal (WQX 2.2)

Pesticidi (gruppo WQP 'Organics, Pesticide') in acque ambientali degli Stati Uniti, 1990–2025.

| Passo | Righe |
|---|---|
| Righe lette | 21.602.233 |
| Righe CSV illeggibili (scartate) | 0 |
| – ok | 19.666.799 |
| – campione di controllo qualita | 1.676.683 |
| – unita di misura non convertibile | 120.171 |
| – acqua non ambientale (pioggia, reflui, potabile...) | 94.648 |
| – valore assente | 30.957 |
| – non riportato o contaminazione | 12.975 |
| – di cui copie identiche della stessa analisi, rimosse | 281.862 |

Misure finali: **19.384.937** da 78.913 stazioni in 51 stati, 815 sostanze (di cui 188 abbinate all'elenco EEA, pari a 9.827.456 misure), anni 1990–2025.
Sotto il limite di quantificazione: 17.785.745; con sostanza rilevata: 2.027.047; da stazioni senza coordinate: 0.
Non rilevati riconosciuti dalla codifica: codice U nel qualificatore o nei commenti 2.118.445, valore zero o negativo 661.025.

Per fornitore: NWIS 10.352.377, STORET 8.998.124, STEWARDS 34.436.
Per categoria d'acqua (RW fiumi, LW laghi, GW falde, WE zone umide): RW 12.826.145, GW 5.239.582, LW 552.588, altro 545.547, TW 173.737, WE 36.665, CW 10.673.

Stazioni: 85.537, con coordinate 85.537. Datum delle coordinate: NAD83 69.357, UNKWN 8.506, WGS84 4.403, NAD27 3.120, OTHER 140, Unknown 4, ASTRO 4, GUAM 2, WAKE 1.

## Chiavi dei dati

| Tabella | Chiave | Verifica |
|---|---|---|
| Misure | Nessuna: il portale non dà un identificativo al risultato. La candidata naturale è (campione `ActivityIdentifier`, sostanza `CharacteristicName`) | 19.085.810 combinazioni distinte su 19.384.937 righe: 201.629 si ripetono (500.756 righe, per esempio la stessa sostanza con metodi o frazioni diversi); aggiungendo la frazione: 19.127.242 |
| Stazioni | Semplice: `MonitoringLocationIdentifier` (prefisso dell'organizzazione + codice) | 78.913 codici distinti su 78.913 righe |

Le misure vivono solo delle loro chiavi esterne: campione, stazione, organizzazione e sostanza. La sostanza è indicata per NOME, non per codice: 815 nomi, di cui 189 abbinati all'elenco EEA tramite `sostanze_wqp.csv` (stesso nome normalizzato o sinonimo). Nei caricamenti MongoDB le misure non entrano una per una: sono aggregate per stazione e anno, e la chiave di aggregazione diventa l'identità del documento.

Le righe in combinazioni ripetute sono il 2,6% del totale. Possono essere analisi diverse dello stesso campione (frazione disciolta e totale, metodi diversi) o righe duplicate dalla fonte. Le copie identiche vengono rimosse da questo script; le altre restano e nel caricamento in MongoDB (script 32) si conta per campione, non per riga (decisione D5 in `docs/decisioni_aperte.md`).
