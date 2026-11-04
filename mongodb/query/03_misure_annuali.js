// =====================================================================================
// Query sulla collezione `misure_annuali` (database `lucciole`)
// Un documento = una stazione in un anno (2012-2023, 165.860 documenti), con l'array `sostanze`:
// per ogni sostanza campioni, rilevamenti, frequenza, media, massimo, limite di quantificazione mediano,
// superamenti delle soglie. Caricata da scripts/32_mongo_misure_annuali.py
//
// Esecuzione di tutto il file:   mongosh lucciole mongodb/query/03_misure_annuali.js
// Oppure: copiare un blocco alla volta nella shell di Compass (dopo `use lucciole`).
// "Risultato" = quanto ottenuto sul PC il 04/11/2026. I valori segnati con (*) sono stati ottenuti
// PRIMA della correzione della pulizia del Water Quality Portal (codici U, valori <= 0): cambiano
// i numeri degli USA, quelli dell'Europa no. Rieseguendo il file si ottengono i valori aggiornati.
// =====================================================================================

const IMIDACLOPRID = "CAS_138261-41-3";   // insetticida neonicotinoide; soglia AA-EQS 0,0083 ug/L

// -------------------------------------------------------------------------------------
// M1. Quante stazioni-anno per area e anno?
// Concetti: $group su una chiave composta (documento come _id), $sort su due campi.
// Risultato: Europa 2012: 8.275, 2013: 5.852, 2014: 6.056... Il numero di stazioni cambia molto da un
//            anno all'altro: nei confronti si usano frequenze e quote, mai conteggi assoluti.
// -------------------------------------------------------------------------------------
print("M1. Stazioni-anno per area e anno");
printjson(db.misure_annuali.aggregate([
  { $group: { _id: { area: "$area", anno: "$anno" }, stazioni: { $sum: 1 } } },
  { $sort: { "_id.area": 1, "_id.anno": 1 } }
]).toArray());

// -------------------------------------------------------------------------------------
// M2. In quante stazioni-anno l'imidacloprid e' stato rilevato? Con e senza $elemMatch.
// Concetti: $elemMatch impone che TUTTE le condizioni valgano per lo STESSO elemento dell'array.
//           Senza $elemMatch ogni condizione puo' essere soddisfatta da un elemento diverso:
//           la seconda query conta le stazioni-anno in cui l'imidacloprid e' stato cercato
//           e una sostanza QUALSIASI e' stata rilevata.
// Risultato (*): con $elemMatch 14.028; senza 47.459 (piu' di tre volte: risposta sbagliata).
// -------------------------------------------------------------------------------------
print("M2. Imidacloprid rilevato: con $elemMatch (giusto) e senza (sbagliato)");
printjson(db.misure_annuali.countDocuments({
  sostanze: { $elemMatch: { id: IMIDACLOPRID, rilevate: { $gt: 0 } } }
}));
printjson(db.misure_annuali.countDocuments({
  "sostanze.id": IMIDACLOPRID, "sostanze.rilevate": { $gt: 0 }
}));

// -------------------------------------------------------------------------------------
// M3. Imidacloprid per area e anno: stazioni, rilevamenti, superamenti della soglia di media annua.
// Concetti: $match preliminare (usa l'indice), $unwind dell'array, secondo $match sull'elemento,
//           $group con $cond per contare solo i casi che soddisfano una condizione.
// Risultato: Europa 2012: 261 stazioni, rilevato in 125, sopra soglia in 82;
//            Europa 2013: 2.486 stazioni, rilevato in 173, sopra soglia in 128.
// -------------------------------------------------------------------------------------
print("M3. Imidacloprid per area e anno");
printjson(db.misure_annuali.aggregate([
  { $match: { "sostanze.id": IMIDACLOPRID, nel_perimetro: true } },
  { $unwind: "$sostanze" },
  { $match: { "sostanze.id": IMIDACLOPRID } },
  { $group: { _id: { area: "$area", anno: "$anno" },
              stazioni: { $sum: 1 },
              rilevata: { $sum: { $cond: [ { $gt: ["$sostanze.rilevate", 0] }, 1, 0 ] } },
              sopra_soglia: { $sum: { $cond: ["$sostanze.supera_eqs_media", 1, 0] } } } },
  { $sort: { "_id.area": 1, "_id.anno": 1 } }
]).toArray());

// -------------------------------------------------------------------------------------
// M4. La query su una sostanza usa l'indice?
// Concetti: explain(); IXSCAN = lettura dall'indice, COLLSCAN = lettura di tutta la collezione.
//           L'indice { "sostanze.id": 1, anno: 1 } e' multikey perche' e' su un campo di un array.
// Risultato: FETCH <- IXSCAN su sostanze.id_1_anno_1, isMultiKey: true.
// -------------------------------------------------------------------------------------
print("M4. Piano di esecuzione della ricerca di una sostanza");
printjson(db.misure_annuali.find({ "sostanze.id": IMIDACLOPRID })
  .explain("executionStats").queryPlanner.winningPlan);

// -------------------------------------------------------------------------------------
// M5. In quante stazioni-anno il limite di quantificazione del laboratorio supera la soglia
//     dell'imidacloprid? (In quei casi non si puo' dire se la soglia e' rispettata.)
// Concetti: $unwind + $group con $cond su un confronto numerico.
// Risultato (*): USA 13.633 su 19.313 (71%); Europa 35.593 su 50.831 (70%).
// -------------------------------------------------------------------------------------
print("M5. Limiti di laboratorio sopra la soglia dell'imidacloprid");
printjson(db.misure_annuali.aggregate([
  { $match: { "sostanze.id": IMIDACLOPRID } },
  { $unwind: "$sostanze" },
  { $match: { "sostanze.id": IMIDACLOPRID } },
  { $group: { _id: "$area",
              stazioni_anno: { $sum: 1 },
              limite_sopra_soglia: { $sum: { $cond: [ { $gt: ["$sostanze.loq_mediano_ug_l", 0.0083] }, 1, 0 ] } } } }
]).toArray());

// -------------------------------------------------------------------------------------
// M6. Quali sono le 10 sostanze rilevate piu' spesso nel 2018-2023, in Europa e negli USA?
// Concetti: $unwind, $group con somme, $addFields con $divide, $sort, $limit, poi $lookup verso
//           `sostanze` per nome e classe (left outer join). $lookup DOPO $limit: 10 ricerche invece
//           di centinaia di migliaia.
// Risultato Europa: AMPA 39,8%, desetilatrazina 28,9%, metolachlor 24,1%, glifosato 23,8%,
//   diflufenican 20,2%, atrazina 18,8%...
// Risultato USA (dopo la correzione): 2,6-diclorobenzammide 47,4%, atrazina 43,0%, metolachlor 41,6%,
//   AMPA 39,9%, glifosato 36,0%, 2,4-D 29,3%, desetilatrazina 27,9%, imidacloprid 26,7%,
//   desisopropilatrazina 23,6%, diuron 21,0%.
//   (Prima della correzione in testa c'erano fluazifop-P-butile al 100% e carbofenotion al 94,8%: era un
//   errore di codifica dei non rilevati, scoperto proprio da questa classifica.)
// -------------------------------------------------------------------------------------
function classifica(area) {
  return db.misure_annuali.aggregate([
    { $match: { area: area, nel_perimetro: true, anno: { $gte: 2018 } } },
    { $unwind: "$sostanze" },
    { $match: { "sostanze.id": { $exists: true } } },
    { $group: { _id: "$sostanze.id",
                campioni: { $sum: "$sostanze.n" },
                rilevati: { $sum: "$sostanze.rilevate" } } },
    { $match: { campioni: { $gte: 1000 } } },
    { $addFields: { freq: { $divide: ["$rilevati", "$campioni"] } } },
    { $sort: { freq: -1 } },
    { $limit: 10 },
    { $lookup: { from: "sostanze", localField: "_id", foreignField: "_id", as: "s" } },
    { $project: { _id: 0, nome: { $first: "$s.nome" }, classe: { $first: "$s.classe" },
                  campioni: 1, freq: { $round: ["$freq", 3] } } }
  ]).toArray();
}
print("M6. Le 10 sostanze piu' rilevate 2018-2023: Europa");
printjson(classifica("Europa"));
print("M6. Le 10 sostanze piu' rilevate 2018-2023: USA");
printjson(classifica("USA"));
