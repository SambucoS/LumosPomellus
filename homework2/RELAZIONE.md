# Relazione HW2 – Lumos

Componenti: Salvatore Sambuco, [matricola]; Gioia Iannuzzi, [matricola]

## 1. Workload esteso

| ID  | Operazione                                                                                                                                                                 | Tipo (R/W) | Frequenza stimata | Campi di filtro/ordinamento                                                                                   | Motivazione della stima (1 riga)                                                                                                                                        |
| --- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- | ----------------- | ------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| OP1 | **Scheda di un'area** (da HW1): per una cella e un anno, le lucciole osservate e le pressioni che vi agiscono (luce, suolo, sostanze sopra soglia, turismo)                | R          | A                 | cella (uguaglianza), anno (uguaglianza)                                                                       | È la schermata principale dell'atlante: ogni consultazione della mappa apre la scheda di una o più celle.                                                               |
| OP3 | **Profilo di una sostanza** (da HW1): dove e quante volte un pesticida è stato rilevato e ha superato la soglia, Europa e USA a confronto                                  | R          | M                 | sostanza (uguaglianza), superamento della soglia (sì/no), anno (intervallo); raggruppamento per area          | Analisi mirate dei ricercatori, qualche volta a settimana.                                                                                                              |
| OP4 | **Pressioni a confronto** (da HW1): per una cella e le sue 6 adiacenti, luce, suolo e turismo dove ci sono lucciole e dove no                                              | R          | M                 | cella e suoi vicini (insieme di codici), presenza di lucciole (uguaglianza), anno; ordinamento per luce media | Relazioni e piani di gestione degli enti parco, periodici. In MongoDB i 6 vicini li calcola l'applicazione e li passa con `$in`; in Neo4j sono relazioni già nel grafo. |
| OP8 | **Pressione più vicina** (nuova, grafo): da una cella con lucciole, le stazioni con un superamento entro 3 celle di distanza e la più vicina (cammino più breve, in celle) | R          | M                 | cella di partenza (uguaglianza), distanza in celle (1–3), anno (uguaglianza), superamento della soglia (sì)   | Estende OP4: i pesticidi agiscono anche da più lontano, e gli enti parco vogliono sapere da dove arrivano e a che distanza.                                             |

## 2. Modellazione a grafo (max 120 parole per elemento)

Diagramma: [file]

Elemento del dominio 1 (Cella H3 e vicinanza):

Scelta (nodo / relazione / proprietà / label): nodo `:Cella {h3}`, con `(:Cella)-[:VICINA]->(:Cella)` tra celle adiacenti, salvata nei due sensi. Pixel, osservazioni, stazioni, zone e regioni si agganciano alla cella con `IN_CELLA` e `COPRE`.

Alternativa scartata: il codice H3 come proprietà di ogni nodo (come in MongoDB), con i 6 vicini calcolati dall'applicazione e passati con `$in`: non permette attraversamenti a più salti (OP8).

Operazioni che motivano la scelta: OP4, OP8.

Rischio al crescere dei dati (supernodi): una cella ha migliaia di `IN_CELLA` entranti (osservazioni), mentre `VICINA` ha al massimo 6 archi. Espandere tutte le `IN_CELLA` di una cella piena è costoso: le query partono dal lato selettivo (stazioni, anno) e filtrano il tipo di relazione.

---

Elemento del dominio 2 (Osservazione – Pixel):

Scelta (nodo / relazione / proprietà / label): nodi `:Osservazione` e `:Pixel`, con `(:Osservazione)-[:SU_PIXEL]->(:Pixel)` e `IN_CELLA` diretta da entrambi alla cella (un'osservazione senza pixel resta comunque legata alla cella). Luce e suolo sono proprietà del pixel, con le serie annuali in liste parallele.

Alternativa scartata: un nodo per pixel e anno (fino a 12 volte i pixel) per interrogare la luce anno per anno: OP4 legge sempre la serie intera del pixel.

Operazioni che motivano la scelta: OP1, OP4, OP8.

Rischio al crescere dei dati (supernodi): un pixel può avere moltissime `SU_PIXEL` entranti, ma nessuna operazione le attraversa: OP4 usa il contatore `lucciole` del pixel.

---

Elemento del dominio 3 (Stazione – Misura – Sostanza):

Scelta (nodo / relazione / proprietà / label): `(:Stazione)-[:HA_MISURA]->(:Misura {anno})-[:CONTIENE {n, rilevate, media_ug_l, supera_eqs_media, …}]->(:Sostanza)` e `(:Stazione)-[:COPRE {peso, origine}]->(:Cella)`. I risultati per sostanza stanno sulla relazione `CONTIENE`; le soglie sono proprietà della sostanza.

Alternativa scartata: una relazione diretta Stazione → Sostanza con l'anno come proprietà, senza nodo `Misura`: si perderebbe l'unità stazione-anno su cui lavorano OP5 e il filtro per anno di OP3.

Operazioni che motivano la scelta: OP1, OP3, OP8.

Rischio al crescere dei dati (supernodi): le sostanze più comuni hanno decine di migliaia di `CONTIENE` entranti e OP3 le percorre tutte, anche per gli anni esclusi dal filtro, perché l'anno sta sulla `Misura`.

---

Elemento del dominio 4 (Zona turistica / Regione – Visite / Notti):

Scelta (nodo / relazione / proprietà / label): nodi `:ZonaTuristica` (USA) e `:RegioneTurismo` (Europa) con `COPRE {peso}` verso le celle; i dati annuali sono nodi `:Visite {anno}` e `:Notti {anno}`, collegati da `HA_VISITE` e `HA_NOTTI`. Il poligono del confine non c'è: bastano le relazioni `COPRE`.

Alternativa scartata: gli anni come liste di proprietà sulla zona, come per i pixel: la quota `peso × visite` dell'anno richiesto si legge meglio da un nodo che da una posizione in una lista.

Operazioni che motivano la scelta: OP1, OP4.

Rischio al crescere dei dati (supernodi): nessuno: una zona ha al massimo 30 anni e una cella è coperta da poche zone.

---

Elemento del dominio 5 (Sforzo di osservazione):

Scelta (nodo / relazione / proprietà / label): nodi `:Sforzo {anno, osservazioni, quadrati_1km}` con `(:Cella)-[:HA_SFORZO]->(:Sforzo)`; i totali sono proprietà della cella.

Alternativa scartata: liste di proprietà sulla cella. Nessuna operazione del workload lo usa: è un'analisi statistica fatta una volta, quindi il modello segue gli altri dati annuali.

Operazioni che motivano la scelta: nessuna.

Rischio al crescere dei dati (supernodi): nessuno: al massimo 12 nodi per cella.

---

Corrispondenza tra i modelli:

| Elemento MongoDB                               | Elemento Neo4j                                                         | Cosa cambia                                                                                                                                                                        |
| ---------------------------------------------- | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Documento `osservazioni`                       | Nodo `:Osservazione`                                                   | `cella_h3` e `pixel` (campi) diventano le relazioni `IN_CELLA` e `SU_PIXEL`; `posizione` diventa una proprietà `point`; `uso` e `rilievo` sono appiattiti in `uso_*` e `rilievo_*` |
| Documento `pixel` con array `anni`             | Nodo `:Pixel`                                                          | I sottodocumenti per anno diventano liste parallele (`anni`, `luce_nw`, …); `copertura.gruppi` diventa `uso_*`                                                                     |
| Documento `stazioni` con array `celle`         | Nodo `:Stazione` e relazioni `COPRE {peso, origine}`                   | L'array incorporato diventa una relazione per cella: i pesi stanno sull'arco                                                                                                       |
| Documento `misure_annuali`                     | Nodo `:Misura` e relazione `HA_MISURA`                                 | `stazione_id` diventa una relazione; la copia di `posizione` e `celle` non serve più (si arriva dalla stazione); area e paese restano proprietà                                    |
| Array `sostanze` della misura                  | Relazioni `CONTIENE` verso `:Sostanza`                                 | Ogni elemento diventa un arco con le sue proprietà (`n`, `rilevate`, `media_ug_l`, …); il riferimento per `id` è un vero collegamento                                              |
| Documenti `sostanze` e `soglie_comuni`         | Nodo `:Sostanza`                                                       | Due collezioni in un nodo: le soglie sono proprietà                                                                                                                                |
| Documento `zone_turistiche` con array `visite` | Nodo `:ZonaTuristica`, nodi `:Visite`, relazioni `COPRE` e `HA_VISITE` | L'array per anno diventa un nodo per anno; i `celle` diventano archi con `peso`                                                                                                    |
| Documento `regioni_turismo` con array `notti`  | Nodo `:RegioneTurismo`, nodi `:Notti`, relazioni `COPRE` e `HA_NOTTI`  | Come le zone turistiche                                                                                                                                                            |
| Documento `sforzo_insetti`                     | Proprietà della `:Cella` e nodi `:Sforzo`                              | Il documento con `_id` = cella si divide in cella e un nodo per anno                                                                                                               |
| (non esiste: lo calcola l'applicazione)        | Relazione `VICINA` tra celle                                           | I 6 vicini non si passano più con `$in`: sono nel grafo                                                                                                                            |

## 3. Import (max 100 parole)

| Nodo/relazione    | Numero di nodi/relazioni |
| ----------------- | ------------------------ |
| `:Cella`          | [da compilare]           |
| `:Pixel`          | [da compilare]           |
| `:Osservazione`   | [da compilare]           |
| `:Stazione`       | [da compilare]           |
| `:Misura`         | [da compilare]           |
| `:Sostanza`       | [da compilare]           |
| `:ZonaTuristica`  | [da compilare]           |
| `:RegioneTurismo` | [da compilare]           |
| `:Visite`         | [da compilare]           |
| `:Notti`          | [da compilare]           |
| `:Sforzo`         | [da compilare]           |
| `VICINA`          | [da compilare]           |
| `IN_CELLA`        | [da compilare]           |
| `SU_PIXEL`        | [da compilare]           |
| `COPRE`           | [da compilare]           |
| `HA_MISURA`       | [da compilare]           |
| `CONTIENE`        | [da compilare]           |
| `HA_VISITE`       | [da compilare]           |
| `HA_NOTTI`        | [da compilare]           |
| `HA_SFORZO`       | [da compilare]           |

Trasformazioni e dati persi o duplicati: l'import (`neo4j/import/40_neo4j_carica.py`, driver Python che legge da MongoDB, con `MERGE` sulle chiavi uniche, quindi rilanciabile) trasforma i documenti in nodi, i riferimenti (`stazione_id`, `pixel`, `cella_h3`) in relazioni, gli array di sottodocumenti (`celle`, `sostanze`, `visite`, `notti`) in relazioni o nodi. Persi: i poligoni `confine`, i sottodocumenti `gbif` e `contea` delle osservazioni, il `riepilogo` delle misure (si ricalcola con `count`), `lucciole` delle zone. Duplicati: `area` e `paese` restano sulla misura. `VICINA` è nuova (calcolata con H3).

## 4. Vincoli e indici

Vincoli definiti: 11 vincoli di unicità, uno per label sulla chiave (`Cella.h3`; `id` per `Pixel`, `Osservazione`, `Stazione`, `Misura`, `Sostanza`, `ZonaTuristica`, `RegioneTurismo`, `Visite`, `Notti`, `Sforzo`) in `neo4j/schema/`. Ognuno crea anche un indice sulla chiave, usato da `MERGE` e dalle partenze delle query.

Cosa garantiva $jsonSchema e ora non è più garantito, e come lo si compensa: tipi, `enum`, range, pattern, `maxItems` e pesi delle celle che sommano a 1. Si compensa nello script di import e con query di controllo da lanciare dopo ogni carico (es. stazioni con somma dei `peso` ≠ 1).

| Indice                                   | OP che lo usano | Neo4j Operatore prima → dopo | db hits prima → dopo | ms prima → dopo | File PROFILE     |
| ---------------------------------------- | --------------- | ---------------------------- | -------------------- | --------------- | ---------------- |
| `:Misura(anno)` (candidato)              | OP1, OP3, OP8   | [da misurare]                | [da misurare]        | [da misurare]   | `neo4j/profile/` |
| `:Osservazione(anno)` (candidato)        | OP1, OP8        | [da misurare]                | [da misurare]        | [da misurare]   | `neo4j/profile/` |
| `CONTIENE(supera_eqs_media)` (candidato) | OP8             | [da misurare]                | [da misurare]        | [da misurare]   | `neo4j/profile/` |

## 5. Query in Cypher

| OP  | File MongoDB                                  | File Cypher                                                            | Più semplice da scrivere e perché (1 riga) |
| --- | --------------------------------------------- | ---------------------------------------------------------------------- | ------------------------------------------ |
| OP1 | `homework1/queries/P2_scheda_area.js`         | `neo4j/queries/OP1.cypher`                                             | [da compilare]                             |
| OP3 | `homework1/queries/P1_profilo_sostanza.js`    | `neo4j/queries/OP3.cypher`                                             | [da compilare]                             |
| OP4 | `homework1/queries/P3_pressioni_confronto.js` | `neo4j/queries/OP4.cypher`                                             | [da compilare]                             |
| OP8 | `mongodb/OP8.js`                              | `neo4j/queries/OP8.cypher` (due query: `VICINA*1..3` e `shortestPath`) | [da compilare]                             |

## 6. Analisi comparativa (max 600 parole)

### Somiglianze

### Differenze

### Esempi

### Vantaggi e limiti

### Prestazioni delle query

### Un'idea diffusa smentita o ridimensionata dai nostri dati

## 7. Riflessione critica e uso dell'AI (max 250 parole)

Parti in cui è stata usata l'AI:

Un suggerimento rifiutato e perché:

Cosa cambieremmo nel modello MongoDB dell'homework 1:
