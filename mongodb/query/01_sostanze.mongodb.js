// =====================================================================================
// Query sulla collezione `sostanze` (database `lucciole`)
// Un documento = un pesticida dell'elenco EEA (302). Caricata da scripts/30_mongo_sostanze.py
//
// Esecuzione:
//   - VS Code, estensione "MongoDB for VS Code": aprire il file (e' un "playground") e premere Play;
//     per una sola query, selezionarla e usare "Run Selected Lines From Playground";
//   - terminale:  mongosh mongodb/query/01_sostanze.mongodb.js
//   - Compass: copiare un blocco nella shell (dopo `use lucciole`).
// "Risultato" = quanto ottenuto sul PC il 03-04/11/2026.
// =====================================================================================

db = db.getSiblingDB("lucciole");   // il database del progetto, qualunque sia quello di partenza

// -------------------------------------------------------------------------------------
// S1. Quante sostanze ci sono, e quante sono insetticidi?
// Concetti: countDocuments, filtro di uguaglianza.
// Risultato: 302; insetticidi 110.
// -------------------------------------------------------------------------------------
print("S1. Sostanze in totale e insetticidi");
printjson(db.sostanze.countDocuments());
printjson(db.sostanze.countDocuments({ classe: "insetticida" }));

// -------------------------------------------------------------------------------------
// S2. Quali insetticidi hanno la soglia di media annua (AA-EQS) piu' bassa, cioe' sono i piu' tossici
//     per l'ambiente acquatico?
// Concetti: filtro con $exists, notazione a punto su un sotto-documento, proiezione, sort, limit.
// Risultato: eptacloro 2e-7 ug/L, deltametrina 3,1e-6 ug/L, clordecone, mevinfos, cipermetrina.
// -------------------------------------------------------------------------------------
print("S2. Insetticidi con la soglia piu' bassa");
printjson(db.sostanze.find(
  { classe: "insetticida", "eqs.media_annua_ug_l": { $exists: true } },
  { _id: 0, nome: 1, "eqs.media_annua_ug_l": 1 }
).sort({ "eqs.media_annua_ug_l": 1 }).limit(5).toArray());

// -------------------------------------------------------------------------------------
// S3. Quali sostanze sono anche acaricidi?
// Concetti: ricerca di un valore dentro un array (usi). Il filtro { usi: "Acaricide" } e' vero se
//           ALMENO UN elemento dell'array vale "Acaricide".
// Risultato: tra le altre azinfos-metile (Insecticide, Acaricide, Molluscicide) e bromopropilato.
// -------------------------------------------------------------------------------------
print("S3. Sostanze con uso acaricida");
printjson(db.sostanze.find({ usi: "Acaricide" }, { nome: 1, usi: 1 }).toArray());

// -------------------------------------------------------------------------------------
// S4. Quante sostanze sono vietate nell'Unione Europea ma misurate nelle acque degli USA?
// Concetti: due condizioni in AND, una su un sotto-documento e una sull'esistenza di un array.
// Risultato: 115 (per esempio l'atrazina, vietata in UE dal 2007).
// Nota: la proiezione su "ue.fino_a" restituisce ue: {} quando la data non e' nota: il campo non
//       esiste (un valore sconosciuto non si scrive) e MongoDB mostra il sotto-documento vuoto.
// -------------------------------------------------------------------------------------
print("S4. Vietate in UE e misurate negli USA");
printjson(db.sostanze.countDocuments({ "ue.approvata": false, nomi_usa: { $exists: true } }));
printjson(db.sostanze.find(
  { "ue.approvata": false, nomi_usa: { $exists: true } },
  { _id: 0, nome: 1, "ue.fino_a": 1 }
).limit(10).toArray());

// -------------------------------------------------------------------------------------
// S5. Quante sostanze per classe?
// Concetti: pipeline di aggregazione, $group con accumulatore $sum, $sort.
// Risultato: insetticida 110, erbicida 107, fungicida 60, metabolita 22, acaricida 1, nematicida 1, altro 1.
// -------------------------------------------------------------------------------------
print("S5. Sostanze per classe");
printjson(db.sostanze.aggregate([
  { $group: { _id: "$classe", n: { $sum: 1 } } },
  { $sort: { n: -1 } }
]).toArray());

// -------------------------------------------------------------------------------------
// S6. La validazione funziona? Un documento che viola lo schema deve essere rifiutato.
// Concetti: validazione $jsonSchema (validationLevel strict, validationAction error).
// Risultato: MongoServerError "Document failed validation"; in errInfo: `nome` non e' una stringa.
// -------------------------------------------------------------------------------------
print("S6. Inserimento non valido (deve essere rifiutato)");
try {
  db.sostanze.insertOne({ _id: "prova", nome: 123 });
  print("ATTENZIONE: il documento e' stato accettato");
} catch (e) {
  print("Rifiutato: " + e.message);
  printjson(e.errInfo);
}
