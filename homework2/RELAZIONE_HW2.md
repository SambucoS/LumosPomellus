# Relazione HW2 – Lumos

Componenti:

Salvatore Sambuco, IE22700305;

Gioia Iannuzzi, IE22700036

## 1. Workload esteso

| ID  | Operazione                                                                                                                                                                              | Tipo (R/W) | Frequenza stimata | Campi di filtro/ordinamento                                                                                               | Motivazione della stima (1 riga)                                                                                                                                        |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| OP1 | **Scheda di un'area** (da HW1): per una cella e un anno, le lucciole osservate e le pressioni che vi agiscono (luce, suolo, sostanze sopra soglia, turismo)                             | R          | A                 | cella (uguaglianza), anno (uguaglianza)                                                                                   | È la schermata principale dell'atlante: ogni consultazione della mappa apre la scheda di una o più celle.                                                               |
| OP3 | **Profilo di una sostanza** (da HW1): dove e quante volte un pesticida è stato rilevato e ha superato la soglia, Europa e USA a confronto                                               | R          | M                 | sostanza (uguaglianza), superamento della soglia (sì/no), anno (intervallo); raggruppamento per area                      | Analisi mirate dei ricercatori, qualche volta a settimana.                                                                                                              |
| OP4 | **Pressioni a confronto** (da HW1): per una cella e le sue 6 adiacenti, luce, suolo e turismo dove ci sono lucciole e dove no                                                           | R          | M                 | cella e suoi vicini (insieme di codici), presenza di lucciole (uguaglianza), anno; ordinamento per luce media             | Relazioni e piani di gestione degli enti parco, periodici. In MongoDB i 6 vicini li calcola l'applicazione e li passa con `$in`; in Neo4j sono relazioni già nel grafo. |
| OP8a | **Pressione entro 3 celle** (nuova, grafo): da una cella con lucciole, le stazioni con un superamento giudicabile entro 3 celle di distanza | R | M | cella di partenza (uguaglianza), distanza in celle (0–3), anno (uguaglianza), superamento della soglia (sì), LOQ ≤ soglia | Estende OP4: i pesticidi agiscono anche da più lontano, e gli enti parco vogliono sapere da dove arrivano e a che distanza. |
| OP8b | **Pressione più vicina** (nuova, grafo): da una cella con lucciole, la cella più vicina con un superamento giudicabile (cammino più breve, in celle) | R | M | cella di partenza (uguaglianza), distanza in celle (minima, fino a 15), anno (uguaglianza), superamento della soglia (sì), LOQ ≤ soglia | Completa OP8a: dà la distanza della fonte più vicina anche oltre le 3 celle. |

## 2. Modellazione a grafo (max 120 parole per elemento)

Diagramma: ![Modello a grafo](diagramma.png) (da `CALL db.schema.visualization()`)

Elemento del dominio 1 (Cella H3 e vicinanza):

Scelta (nodo / relazione / proprietà / label): nodo `:Cella {h3}`, con `(:Cella)-[:VICINA]->(:Cella)` tra celle adiacenti, salvata nei due sensi. Pixel, osservazioni, stazioni, zone e regioni si agganciano alla cella con `IN_CELLA` e `COPRE`.

Alternativa scartata: il codice H3 come proprietà di ogni nodo (come in MongoDB), con i 6 vicini calcolati dall'applicazione e passati con `$in`: non permette attraversamenti a più salti (OP8).

Operazioni che motivano la scelta: OP4, OP8.

Rischio al crescere dei dati (supernodi): una cella ha migliaia di `IN_CELLA` entranti (osservazioni), mentre `VICINA` ha al massimo 6 archi. Espandere tutte le `IN_CELLA` di una cella piena è costoso: le query partono dal lato selettivo (stazioni, anno) e filtrano il tipo di relazione.

---

Elemento del dominio 2 (Osservazione – Pixel):

Scelta (nodo / relazione / proprietà / label): nodi `:Osservazione` e `:Pixel`, con `(:Osservazione)-[:SU_PIXEL]->(:Pixel)` e `IN_CELLA` diretta da entrambi alla cella (un'osservazione senza pixel resta comunque legata alla cella). Luce e suolo sono proprietà del pixel, con una proprietà per anno (`luce_nw_2019`, `perdita_cum_pct_2019`, …): Neo4j non ammette sottodocumenti come proprietà.

Alternativa scartata: un nodo per pixel e anno (fino a 12 volte i pixel, circa 7 milioni di nodi). OP1 e OP4 leggono un solo anno, che con una proprietà per anno si raggiunge per nome, senza un salto in più.

Operazioni che motivano la scelta: OP1, OP4, OP8.

Rischio al crescere dei dati (supernodi): un pixel può avere moltissime `SU_PIXEL` entranti, ma nessuna operazione le attraversa: OP4 distingue i pixel con lucciole dalla proprietà `tipo`.

---

Elemento del dominio 3 (Stazione – Misura – Sostanza):

Scelta (nodo / relazione / proprietà / label): `(:Stazione)-[:HA_MISURA]->(:Misura {anno})-[:CONTIENE {n, rilevate, media_ug_l, supera_eqs_media, …}]->(:Sostanza)` e `(:Stazione)-[:COPRE {peso, origine}]->(:Cella)`, con le celle prese dalla posizione o, senza coordinate, dal corpo idrico. I risultati per sostanza stanno su `CONTIENE`; le soglie sono proprietà della sostanza.

Alternativa scartata: una relazione diretta Stazione → Sostanza con l'anno come proprietà. La stazione-anno, unità di OP1 e OP8, diventerebbe un valore ripetuto su più relazioni, OP3 filtrerebbe l'anno su una relazione e le misure annuali senza sostanze non sarebbero rappresentabili.

Operazioni che motivano la scelta: OP1, OP3, OP8.

Rischio al crescere dei dati (supernodi): le sostanze più comuni hanno decine di migliaia di `CONTIENE` entranti e OP3 le percorre tutte, anche per gli anni esclusi, perché l'anno sta sulla `Misura`.

---

Elemento del dominio 4 (Zona turistica / Regione – Visite / Notti):

Scelta (nodo / relazione / proprietà / label): nodi `:ZonaTuristica` (USA) e `:RegioneTurismo` (Europa) con `COPRE {peso}` verso le celle; i dati annuali sono nodi `:Visite {anno}` e `:Notti {anno}`, collegati da `HA_VISITE` e `HA_NOTTI`. Il poligono del confine non c'è: bastano le relazioni `COPRE`.

Alternativa scartata: una proprietà per anno sulla zona, come per i pixel. Qui gli anni arrivano fino a 30 e ogni anno ha più valori: un nodo per anno tiene insieme i valori dell'anno e la quota `peso × visite` si calcola con un solo salto.

Operazioni che motivano la scelta: OP1, OP4.

Rischio al crescere dei dati (supernodi): nessuno: una zona ha al massimo 30 anni e una cella è coperta da poche zone.

---

Elemento del dominio 5 (Sforzo di osservazione):

Scelta (nodo / relazione / proprietà / label): nodi `:Sforzo {anno, osservazioni, quadrati_1km}` con `(:Cella)-[:HA_SFORZO]->(:Sforzo)`; i totali sono proprietà della cella.

Alternativa scartata: liste di proprietà sulla cella. Nessuna operazione del workload lo usa: è un'analisi statistica fatta una volta, quindi il modello segue gli altri dati annuali.

Operazioni che motivano la scelta: Nessuna operazione del workload usa lo sforzo, che serve a un'analisi statistica fatta una sola volta.

Rischio al crescere dei dati (supernodi): nessuno: ogni cella ha al massimo 12 nodi Sforzo, uno per anno (2012–2023)

---

Corrispondenza tra i modelli:

| Elemento MongoDB                               | Elemento Neo4j                                                         | Cosa cambia                                                                                                                                                                                            |
| ---------------------------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Documento `osservazioni`                       | Nodo `:Osservazione`                                                   | `cella_h3` e `pixel` (campi) diventano le relazioni `IN_CELLA` e `SU_PIXEL`; `posizione` diventa una proprietà `point`; `uso` e `rilievo` sono appiattiti in `uso_*` e `rilievo_*`                     |
| Documento `pixel` con array `anni`             | Nodo `:Pixel`                                                          | I sottodocumenti per anno diventano una proprietà per anno (`luce_nw_2019`, `perdita_cum_pct_2019`, …); `copertura.gruppi` diventa `uso_*`                                                             |
| Documento `stazioni` con array `celle`         | Nodo `:Stazione` e relazioni `COPRE {peso, origine}`                   | L'array incorporato diventa una relazione per cella: i pesi stanno sull'arco                                                                                                                           |
| Documento `misure_annuali`                     | Nodo `:Misura` e relazione `HA_MISURA`                                 | `stazione_id` non è più un campo: il collegamento alla stazione è la relazione `HA_MISURA`; la copia di `posizione` e `celle` non serve più (si arriva dalla stazione); area e paese restano proprietà |
| Array `sostanze` della misura                  | Relazioni `CONTIENE` verso `:Sostanza`                                 | Ogni elemento diventa un arco con le sue proprietà (`n`, `rilevate`, `media_ug_l`, …); il riferimento per `id` è un vero collegamento. Gli elementi senza `id` (fuori dall'elenco EEA) non si caricano |
| Documenti `sostanze` e `soglie_comuni`         | Nodo `:Sostanza`                                                       | Due collezioni in un nodo: le soglie sono proprietà                                                                                                                                                    |
| Documento `zone_turistiche` con array `visite` | Nodo `:ZonaTuristica`, nodi `:Visite`, relazioni `COPRE` e `HA_VISITE` | L'array per anno diventa un nodo per anno; i `celle` diventano archi con `peso`                                                                                                                        |
| Documento `regioni_turismo` con array `notti`  | Nodo `:RegioneTurismo`, nodi `:Notti`, relazioni `COPRE` e `HA_NOTTI`  | Come le zone turistiche                                                                                                                                                                                |
| Documento `sforzo_insetti`                     | Proprietà della `:Cella` e nodi `:Sforzo`                              | Il documento con `_id` = cella si divide in cella e un nodo per anno                                                                                                                                   |
| (non esiste: lo calcola l'applicazione)        | Relazione `VICINA` tra celle                                           | I 6 vicini non si passano più con `$in`: sono nel grafo                                                                                                                                                |

## 3. Import (max 100 parole)

| Nodo/relazione    | Numero di nodi/relazioni             |
| ----------------- | ------------------------------------ |
| `:Cella`          | 72.755                               |
| `:Pixel`          | 575.964                              |
| `:Osservazione`   | 181.188                              |
| `:Stazione`       | 110.345                              |
| `:Misura`         | 165.834                              |
| `:Sostanza`       | 302                                  |
| `:ZonaTuristica`  | 367                                  |
| `:RegioneTurismo` | 343                                  |
| `:Visite`         | 4.136                                |
| `:Notti`          | 3.059                                |
| `:Sforzo`         | 460.561                              |
| `VICINA`          | 376.866                              |
| `IN_CELLA`        | 757.152                              |
| `SU_PIXEL`        | 130.627                              |
| `COPRE`           | 209.305                              |
| `HA_MISURA`       | 165.834                              |
| `CONTIENE`        | 8.312.410                            |
| `HA_VISITE`       | 4.136                                |
| `HA_NOTTI`        | 3.059                                |
| `HA_SFORZO`       | 460.561                              |
| **Totale**        | 1.574.854 nodi, 10.419.950 relazioni |

Trasformazioni e dati persi o duplicati: lo script (`homework2/neo4j/import/40_neo4j_carica.py`: driver Python che legge da MongoDB, `MERGE` sulle chiavi uniche, quindi rilanciabile; 9 minuti) trasforma i documenti in nodi, i riferimenti (`stazione_id`, `pixel`, `cella_h3`) in relazioni, gli array (`celle`, `sostanze`, `visite`, `notti`) in relazioni o nodi; `VICINA` è nuova, calcolata con H3. Persi: 12.422 osservazioni senza cella (incertezza oltre 10 km o senza coordinate); 1.747.394 risultati di sostanze fuori dall'elenco EEA, senza `id` né soglia; poligoni `confine`, sottodocumenti `gbif` e `contea`, `riepilogo` (si ricalcola con `count`). Duplicati: `area` e `paese` sulla misura.

## 4. Vincoli e indici

Vincoli definiti: 11 vincoli di unicità, uno per label sulla chiave (`Cella.h3`; `id` per `Pixel`, `Osservazione`, `Stazione`, `Misura`, `Sostanza`, `ZonaTuristica`, `RegioneTurismo`, `Visite`, `Notti`, `Sforzo`) in `homework2/neo4j/schema/`. Ognuno crea anche un indice sulla chiave, usato da `MERGE` e dalle partenze delle query.

Cosa garantiva $jsonSchema e ora non è più garantito, e come lo si compensa: tipi, `enum`, range, pattern, `maxItems` e pesi delle celle che sommano a 1. Si compensa nello script di import e con query di controllo da lanciare dopo ogni carico (es. stazioni con somma dei `peso` ≠ 1).

| Indice                                             | OP che lo usano | Neo4j Operatore prima → dopo                   | db hits prima → dopo | ms prima → dopo | File PROFILE                                                            |
| -------------------------------------------------- | ----------- | ---------------------------------------------- | -------------------- | --------------- | ----------------------------------------------------------------------- |
| `:Cella(h3)` (dal vincolo; tenuto)                 | OP1, OP4, OP8 (misurato su OP1) | `NodeByLabelScan` → `NodeUniqueIndexSeek`      | 51.046 → 913         | 30 → 44         | `homework2/neo4j/profile/OP1_cella_h3_prima.txt`, `…_dopo.txt`          |
| `:Misura(anno)` (candidato; scartato)              | OP3         | invariati → si aggiunge `NodeIndexSeekByRange` | 7.606 → 6.572        | 11 → 22         | `homework2/neo4j/profile/OP3_misura_anno_prima.txt`, `…_dopo.txt`       |
| `:Osservazione(anno)` (candidato; scartato)        | OP1         | invariati (indice non usato)                   | 913 → 913            | 3 → 3           | `homework2/neo4j/profile/OP1_osservazione_anno_prima.txt`, `…_dopo.txt` |
| `CONTIENE(supera_eqs_media)` (candidato; scartato) | OP1, OP8 (misurato su OP8a) | invariati (indice non usato)                   | 1.426 → 1.426        | 2 → 3           | `homework2/neo4j/profile/OP8a_contiene_supera_prima.txt`, `…_dopo.txt`  |

Misure con `PROFILE` su `lucciole_sample` (sezione 6), terza esecuzione di tre (cache calda), riproducibili con `homework2/neo4j/profile.sh`.

`:Cella(h3)`: tutte le operazioni sul territorio partono da una cella. Senza indice Neo4j scorre tutte le celle (`NodeByLabelScan`); con l'indice del vincolo la trova subito (`NodeUniqueIndexSeek`): db hits da 51.046 a 913 (−98%). Il tempo non migliora (30 e 44 ms, entro il rumore): con queste dimensioni la scansione costa poco, ma gli accessi crescono con le celle. In un grafo l'indice serve a trovare il punto di partenza, non a filtrare.

`:Misura(anno)`: candidato per il filtro sugli anni di OP3. Con l'indice il pianificatore aggiunge una lettura per intervallo (`NodeIndexSeekByRange`): db hits −14%, ma il tempo raddoppia, da 11 a 22 ms. Scartato: le misure si raggiungono già dalla sostanza, e controllare l'anno su quelle costa meno che leggerle tutte dall'indice.

`:Osservazione(anno)`: candidato per le osservazioni della cella nell'anno (OP1). Il piano non cambia e l'indice non viene usato: si arriva alle osservazioni dalla cella e l'anno si controlla solo su quelle. Scartato: occuperebbe spazio e rallenterebbe le scritture senza beneficio.

`CONTIENE(supera_eqs_media)`: candidato per i superamenti di OP8. Non viene usato: le misure si raggiungono dalle celle vicine e il superamento si controlla sulle loro relazioni `CONTIENE`. Un indice su 8,3 milioni di relazioni per un valore vero/falso, poco selettivo, non aiuta a scegliere il punto di partenza. Scartato.

Indici finali: gli 11 creati dai vincoli più i 2 `LOOKUP` di sistema (13 in `SHOW INDEXES`).

## 5. Query in Cypher

| OP  | File MongoDB                                  | File Cypher                                                                                           | Più semplice da scrivere e perché (1 riga)                                                                                                                                                                                            |
| --- | --------------------------------------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| OP1 | `homework1/queries/P2_scheda_area.js`         | `homework2/neo4j/queries/OP1.cypher`                                                                  | Cypher: ogni pressione è un percorso dalla cella (un `CALL` per ramo), fino a 3 livelli (`Cella ← Stazione → Misura → Sostanza`); in MongoDB cinque `$lookup` (più uno annidato per le sostanze).                                                                                              |
| OP3 | `homework1/queries/P1_profilo_sostanza.js`    | `homework2/neo4j/queries/OP3.cypher`                                                                  | Pari: in entrambi è un raggruppamento sugli esiti di una sostanza; in Cypher la soglia arriva dal nodo `Sostanza` senza `$lookup`.                                                                                                    |
| OP4 | `homework1/queries/P3_pressioni_confronto.js` | `homework2/neo4j/queries/OP4.cypher`                                                                  | Cypher: i vicini sono nel grafo (`VICINA*0..1`); in MongoDB li calcola l'applicazione e li passa con `$in`.                                                                                                                           |
| OP8 | `homework2/mongodb/OP8.py`                    | `homework2/neo4j/queries/OP8a_entro_3_celle.cypher`, `homework2/neo4j/queries/OP8b_piu_vicina.cypher` | Cypher: `VICINA*0..3` (OP8a) e `VICINA*0..15` con `min(size(v))` (OP8b); MongoDB calcola gli anelli H3 nell'applicazione e li passa con `$in`. |

## 6. Analisi comparativa (max 600 parole)

### Somiglianze

In `OP1` i `$lookup` di MongoDB corrispondono ai blocchi `CALL` di Cypher: cinque `$lookup` (più uno annidato per le sostanze) e cinque `CALL (c, anno)`, uno per ogni fonte da cui raccogliere un dato per cella. Ci si arriva per ragioni diverse: in MongoDB il `$lookup` porta i dati collegati, in Cypher il `CALL` evita che i percorsi moltiplichino le righe e dà una riga sola per cella.

### Differenze

In MongoDB i collegamenti tra raccolte si ricostruiscono a ogni query (`$lookup`, celle vicine calcolate dall'applicazione con H3); in Neo4j sono relazioni già presenti nel grafo.

### Esempi

- `OP4` (cella `8544ca03fffffff`, 2023): stesse 14 righe. Il turismo in MongoDB richiede due `$lookup` con `$filter` (circa 120 righe), in Cypher un `OPTIONAL MATCH` in una sottoquery per ramo.
- `OP1` (cella `851fb013fffffff`, 2023): la scheda coincide in ogni campo.
- `OP8` (Firenze, 2019): `OP8a` dà distanza 3, una cella, una stazione, Azoxystrobin e Imidacloprid; `OP8b` la stessa cella a distanza 3. In MongoDB l'applicazione calcola gli anelli H3, li passa con `$in` e assegna la distanza con `$indexOfArray` (`OP8b` allarga un anello alla volta, 4 pipeline); in Cypher bastano `[:VICINA*0..15]` e `min(size(v))`.

### Vantaggi e limiti

**MongoDB.** Vantaggi: il validatore (`$jsonSchema`, `$expr`) garantisce tipi, `enum`, range e pesi che sommano a 1; le serie annuali sono array filtrabili con `$filter`; meno spazio. Limiti: ogni collegamento è un `$lookup`; i vicini si calcolano fuori dal database.

**Neo4j.** Vantaggi: relazioni percorse direttamente (`VICINA`, `COPRE`, `HA_VISITE`), vicinati di lunghezza variabile in una riga. Limiti: solo vincoli di unicità, il resto si controlla nell'import; le serie di `Pixel` sono proprietà con l'anno nel nome (`luce_nw_2023`); le `VICINA` collegano solo celle presenti, quindi celle mancanti possono cambiare la distanza.

**Scenari.** MongoDB per documenti con serie annuali e dati in ingresso da validare; Neo4j per vicinati e distanze tra celle (`OP4`, `OP8`).

### Prestazioni delle query

| Query  | MongoDB (ms) | Neo4j (ms) | MongoDB: documenti / chiavi esaminati | Neo4j: db hits |
| ------ | -----------: | ---------: | ------------------------------------: | -------------: |
| `OP1`  |            2 |          3 |                                 5 / 5 |            913 |
| `OP3`  |           41 |          6 |                             735 / 735 |          7.606 |
| `OP4`  |            5 |          4 |                             236 / 237 |          3.336 |
| `OP8a` | 1 (senza H3) |          1 |                                 5 / 9 |          1.426 |
| `OP8b` | 0 (senza H3) |          4 |                   5 / 16 (4 pipeline) |         13.095 |

Su `lucciole_sample`: 1000 documenti per collezione con i documenti collegati (`homework1/sample/`), 25.067 celle in Neo4j. Tempi del server con `homework2/misure_tempi.py`: mediana di cinque esecuzioni dopo una di riscaldamento, risoluzione 1 ms. Le prime misure da Compass e Browser contavano i client (fino a 250 ms). Documenti e db hits non si confrontano.

Tutto è sotto i 10 ms tranne `OP3` in MongoDB, dove Neo4j è circa 7 volte più veloce. In `OP8b` MongoDB si ferma al primo anello con risultato, Neo4j calcola la distanza di tutte le celle entro 15 salti (422 raggiunte su 721); gli anelli H3 li calcola `OP8.py`, fuori dal tempo misurato. In `OP1` 718 dei 913 db hits leggono `CONTIENE`: `supera_eqs_media` si controlla dopo la lettura.

Risorse, sul database completo: 10,4 milioni di relazioni (8,3 di `CONTIENE`, al posto degli array), import in 9 minuti; il grafo occupa 2,4 GB più 1,3 GB di log, MongoDB 401 MB.

### Un'idea diffusa smentita o ridimensionata dai nostri dati

«Un grafo è più veloce quando si attraversano relazioni.» Neo4j è nettamente più veloce solo in `OP3` (6 contro 41 ms), un raggruppamento senza percorsi; nelle operazioni sui percorsi i tempi sono pari, o a favore di MongoDB (`OP8b`). E il percorso più breve con `SHORTEST 1` non è terminato in 30 s: con l'arrivo libero cerca un cammino minimo per ogni coppia di partenza e arrivo, cioè verso tutte le celle candidate (`homework2/neo4j/profile/indagine_op8b.txt`). Il vantaggio visto è di forma: il dominio è fatto di legami, e in Cypher si scrivono in modo più diretto e corto.

## 7. Riflessione critica e uso dell'AI (max 250 parole)

Parti in cui è stata usata l'AI: per capire e correggere operatori Cypher non visti a lezione (`CALL` con sottoquery, `CASE WHEN … THEN`, `coalesce`); per la stesura degli script `profile.sh` (misure di PROFILE della sezione 4), `misure_tempi.py` (tempi della sezione 6) e `neo4j/indaga_op8b.py`; per la stesura e la revisione della relazione.

Un suggerimento rifiutato e perché: per OP8b l'AI ha indicato `SHORTEST 1` come la forma naturale del cammino minimo, con la condizione sulla cella di arrivo dentro il pattern. L'abbiamo provata, ma su `lucciole_sample` non è terminata. Con `indaga_op8b.py` abbiamo confrontato quattro formulazioni con un limite di 30 s: anche raccogliendo prima le celle di arrivo `SHORTEST 1` non termina, mentre `shortestPath` verso arrivi già noti risponde in 51 ms. Il motivo è che `SHORTEST 1` cerca un cammino minimo per ogni cella di arrivo possibile, non solo per la più vicina. L'abbiamo sostituita con il calcolo della distanza di tutte le celle entro 15 salti e il filtro sul minimo: stesso risultato di MongoDB, 4 ms.

Cosa cambieremmo nel modello MongoDB dell'homework 1: abbiamo valutato di salvare i vicini di ogni cella, così OP4 e OP8 non dipenderebbero da H3 nell'applicazione, ma ogni operazione avrebbe comunque richiesto un `$lookup` per leggerli, e il costo si sposterebbe soltanto.
