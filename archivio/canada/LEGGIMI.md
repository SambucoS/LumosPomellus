# Canada: fonti acquisite e poi escluse

Il 22/10/2026 il Canada è stato escluso dal progetto per mancanza di dati
(vedi `docs/decisioni_aperte.md`, decisione D3). Questa cartella conserva ciò che era stato acquisito,
così la provenienza resta documentata e il lavoro si può riprendere.

## Contenuto
- `scripts/10_cwmpp_download.py`, `scripts/11_cwmpp_pesticidi.py`: download e pulizia del
  Canadian Water Monitoring Program for Pesticides (Health Canada / ECCC, Open Government Licence – Canada).
- `raw/cwmpp/manifest.json`: provenienza dei file (URL, data di acquisizione, sha256).
  I file di dati veri e propri restano solo sul PC di chi li ha scaricati (esclusi da Git).
- `processed/cwmpp/`: report di pulizia e abbinamento delle sostanze all'elenco EEA (per numero CAS).

## Per rieseguire gli script
Gli script si aspettano di stare in `scripts/` e di trovare i dati in `raw/cwmpp/` e `processed/cwmpp/`:
riportare le tre cartelle al loro posto prima di lanciarli.

## Note sui dati (dal registro delle decisioni, 21/10/2026)
- 1,59 M misure (fase pilota apr 2022 – apr 2024, programma 2024), 396 siti in 12 province/territori;
  49 siti in zone umide.
- 79 siti (20%) hanno solo un riquadro di almeno 5×5 km posto a caso attorno al punto reale
  (tutela della privacy dei proprietari terrieri): proposta di usare il centro del riquadro,
  dichiarando un'incertezza di ±2,5 km (inferiore alla dimensione di una cella).
- Tutti i dati sono "provvisori" (stato P): dichiararlo.
- Valori "T" (tracce, tra limite di rilevabilità e di quantificazione): stime, da trattare come
  rilevamenti ma con cautela sui valori.
- Codifiche diverse: il file pilota è in Latin-1, quello 2024 in UTF-8.
- Vantaggio: le sostanze hanno il numero CAS (234 sostanze, 90 nell'elenco EEA), quindi
  l'abbinamento con l'Europa è esatto e non per nome.