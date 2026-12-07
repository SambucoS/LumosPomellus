//
// D1 - Ritiro di un rilievo sbagliato, con correzione del contatore `lucciole` (OP6)
//
// È l'operazione inversa di C1. Ha due scritture, su due collezioni:
//   1. si cancella l'osservazione da `osservazioni`;
//   2. si corregge il pixel a cui apparteneva:
//        - se ne restano altre, `$inc` toglie 1 al contatore `lucciole`;
//        - se era l'ultima, il pixel non ha più osservazioni: torna pixel di controllo
//          (`tipo: "controllo"`) e il campo `lucciole` viene tolto con `$unset`. Un valore 0 non va
//          bene: nel modello 0 vuol dire "assenza vera" (rilievo Firefly Watch senza lucciole),
//          mentre un pixel di controllo non ha il campo (non osservato).
//
// Il pixel e l'osservazione non sono scritti a mano: si prende il primo pixel (per _id) di tipo
// "osservazione" il cui contatore coincide con le osservazioni presenti nel database, e la sua prima
// osservazione. Ogni esecuzione ritira un rilievo, quindi si può rilanciare senza ricaricare il
// sample (il pixel scelto cambia quando il suo contatore smette di coincidere o il pixel torna di
// controllo).
//
// Note:
//  - Le due scritture non sono atomiche (servirebbe una transazione, che richiede un replica set).
//    Se la seconda fallisse, il contatore si può ricalcolare contando le osservazioni del pixel.
//  - Il filtro della seconda scrittura contiene il valore letto di `lucciole`: se nel frattempo il
//    contatore è cambiato non si modifica nulla (matchedCount 0).
//  - Se l'osservazione non viene cancellata (deletedCount 0) lo script si ferma prima di toccare il
//    pixel: il contatore non va corretto per un rilievo che non c'era.
//  - Nel sample il contatore dei pixel deriva dal database completo e può non coincidere con le
//    osservazioni presenti: per questo si scelgono solo pixel dove coincide.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file crud/D1_ritiro_rilievo.js
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// ---- Scelta del pixel e dell'osservazione da ritirare ---------------------------------

// Primo pixel (per _id) di tipo "osservazione" con il contatore uguale alle osservazioni presenti.
let pixel = null;
const candidati = lucciole.pixel
  .find({ tipo: "osservazione", lucciole: { $gte: 1 } })
  .sort({ _id: 1 });
while (candidati.hasNext()) {
  const p = candidati.next();
  if (lucciole.osservazioni.countDocuments({ pixel: p._id }) === p.lucciole) {
    pixel = p;
    break;
  }
}
if (!pixel) {
  throw new Error(
    "Non trovo un pixel con il contatore coerente: ricaricare il sample."
  );
}

// Il rilievo da ritirare: la prima osservazione del pixel.
const rilievo = lucciole.osservazioni
  .find({ pixel: pixel._id })
  .sort({ _id: 1 })
  .limit(1)
  .toArray()[0];

// ---- Operazione -----------------------------------------------------------------------

const eUltima = pixel.lucciole === 1;

print(
  "Pixel:",
  pixel._id,
  "- tipo:",
  pixel.tipo,
  "- lucciole:",
  pixel.lucciole
);
print(
  "Rilievo da ritirare:",
  rilievo._id,
  "(ultima osservazione del pixel: " + eUltima + ")"
);

// 1) si cancella l'osservazione
const cancellazione = lucciole.osservazioni.deleteOne({ _id: rilievo._id });
print("\n1) deleteOne: deletedCount", cancellazione.deletedCount);
if (cancellazione.deletedCount !== 1) {
  throw new Error(
    "Osservazione non cancellata: il contatore del pixel non viene toccato."
  );
}

// 2) si corregge il pixel
const modifica = eUltima
  ? { $set: { tipo: "controllo" }, $unset: { lucciole: "" } }
  : { $inc: { lucciole: -1 } };
const aggiornamento = lucciole.pixel.updateOne(
  { _id: pixel._id, lucciole: pixel.lucciole },
  modifica
);
print(
  "2) updateOne sul pixel: matchedCount",
  aggiornamento.matchedCount,
  "- modifiedCount",
  aggiornamento.modifiedCount
);

const dopo = lucciole.pixel.findOne(
  { _id: pixel._id },
  { tipo: 1, lucciole: 1 }
);
print(
  "\nDopo:  tipo:",
  dopo.tipo,
  "- lucciole:",
  dopo.lucciole === undefined ? "(campo assente)" : dopo.lucciole,
  "- osservazioni del pixel:",
  lucciole.osservazioni.countDocuments({ pixel: pixel._id })
);
