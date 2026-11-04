// =====================================================================================
// Query sulla collezione `stazioni` (database `lucciole`)
// Un documento = una stazione di misura delle acque con almeno una misura di pesticidi (110.345):
// Europa da EEA Waterbase, USA dal Water Quality Portal. Caricata da scripts/31_mongo_stazioni.py
//
// Esecuzione:
//   - VS Code, estensione "MongoDB for VS Code": aprire il file (e' un "playground") e premere Play;
//     per una sola query, selezionarla e usare "Run Selected Lines From Playground";
//   - terminale:  mongosh mongodb/query/02_stazioni.mongodb.js
//   - Compass: copiare un blocco nella shell (dopo `use lucciole`).
// "Risultato" = quanto ottenuto sul PC il 04/11/2026.
// =====================================================================================

db = db.getSiblingDB("lucciole");   // il database del progetto, qualunque sia quello di partenza

// -------------------------------------------------------------------------------------
// T1. Quante stazioni per fonte, e quante hanno coordinate?
// Concetti: countDocuments, $exists su un campo che manca quando il dato non c'e'.
// Risultato: Waterbase 31.432; con posizione 103.751 (104.137 nella prima versione, prima di unire
//            le stazioni Waterbase censite con due schemi di codici).
// -------------------------------------------------------------------------------------
print("T1. Stazioni per fonte e con coordinate");
printjson(db.stazioni.countDocuments({ fonte: "Waterbase" }));
printjson(db.stazioni.countDocuments({ fonte: "WQP" }));
printjson(db.stazioni.countDocuments({ posizione: { $exists: true } }));

// -------------------------------------------------------------------------------------
// T2. Quali fiumi italiani hanno piu' sostanze misurate?
// Concetti: filtro su piu' campi, proiezione di campi annidati, sort su un campo annidato.
// Risultato: Fiume Ippari, foce (171 sostanze) e Fiume Irminio (168), Sicilia sud-orientale.
// -------------------------------------------------------------------------------------
print("T2. Fiumi italiani con piu' sostanze misurate");
printjson(db.stazioni.find(
  { paese: "IT", categoria_acqua: "RW" },
  { _id: 0, nome: 1, "corpo_idrico.nome": 1, "misure.n_sostanze": 1 }
).sort({ "misure.n_sostanze": -1 }).limit(10).toArray());

// -------------------------------------------------------------------------------------
// T3. Quali stazioni ci sono entro 20 km da Bologna, dalla piu' vicina?
// Concetti: query geografica $near su un punto GeoJSON ([lon, lat]); richiede l'indice 2dsphere.
// Risultato: stazioni di falda (GW) di Bologna. Nella prima versione la stazione IT08BOH3-00
//            compariva due volte: da qui e' nata la correzione delle stazioni con due schemi di codici.
// -------------------------------------------------------------------------------------
print("T3. Stazioni entro 20 km da Bologna");
printjson(db.stazioni.find(
  { posizione: { $near: {
      $geometry: { type: "Point", coordinates: [11.3426, 44.4949] },
      $maxDistance: 20000 } } },
  { _id: 0, nome: 1, categoria_acqua: 1 }
).toArray());

// -------------------------------------------------------------------------------------
// T4. Quante stazioni Waterbase sono state unite perche' censite con due schemi di codici?
// Concetti: operatore $size sulla lunghezza di un array.
// Risultato: 484.
// -------------------------------------------------------------------------------------
print("T4. Stazioni presenti in due schemi di codici");
printjson(db.stazioni.countDocuments({ schemi_codice: { $size: 2 } }));

// -------------------------------------------------------------------------------------
// T5. In quali paesi mancano piu' coordinate?
// Concetti: $match su un valore dentro un array (problemi), $group, $sort.
// Risultato (prima versione): FR 1.747, IT 1.557, HU 860, SK 634, IE 336...
// -------------------------------------------------------------------------------------
print("T5. Stazioni senza coordinate per paese");
printjson(db.stazioni.aggregate([
  { $match: { problemi: "senza_coordinate" } },
  { $group: { _id: "$paese", stazioni: { $sum: 1 } } },
  { $sort: { stazioni: -1 } }
]).toArray());

// -------------------------------------------------------------------------------------
// T6. Quante stazioni USA restano nel perimetro (48 stati contigui, coordinate valide)?
// Concetti: i campi di segnalazione (nel_perimetro, problemi) rendono le decisioni dei filtri, non
//           cancellazioni: basta una condizione, e la scelta resta reversibile.
// Risultato: 78.258 (= 78.913 - 629 in Alaska e Hawaii - 26 con coordinate impossibili).
// -------------------------------------------------------------------------------------
print("T6. Stazioni USA nel perimetro");
printjson(db.stazioni.countDocuments({ area: "USA", nel_perimetro: true }));
