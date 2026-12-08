//
// D2 - Rimozione di una cella da una stazione, con rinormalizzazione dei pesi (OP7)
//
// Una stazione senza coordinate copre più celle H3, ognuna con un `peso` (quota della stazione che
// cade nella cella) e i pesi sommano a 1. Se una cella è sbagliata, va tolta e i pesi delle altre
// vanno riportati a somma 1. L'operazione ha due scritture, su due collezioni:
//   1. `stazioni`: un solo update con una pipeline (`$filter` toglie la cella, `$map` divide ogni
//      peso rimasto per la somma dei pesi rimasti);
//   2. `misure_annuali`: `updateMany` su `stazione_id` che copia le nuove `celle` della stazione in
//      tutti i suoi anni (i dati della stazione copiati nelle misure vanno tenuti allineati).
//
// La stazione e la cella non sono scritte a mano: si prende la prima stazione (per _id) con almeno
// due celle e almeno una misura annuale, e se ne toglie la cella con il peso più basso. Ogni
// esecuzione toglie una cella, quindi si può rilanciare senza ricaricare il sample.
//
// Note:
//  - Il validator vuole che i pesi sommino a 1: per questo togliere la cella (`$pull`) e ricalcolare
//    i pesi non possono essere due update separati. Nella pipeline di update il nuovo valore si
//    calcola dal vecchio e il validator controlla il documento una volta sola, a cose fatte.
//  - Si tolgono solo celle di stazioni con almeno due celle: una stazione deve coprire almeno una cella.
//  - Le misure non si ricalcolano: si copiano dalla stazione, che è la fonte. Così restano identiche
//    anche se prima non lo erano.
//  - Le due scritture non sono atomiche (servirebbe una transazione, che richiede un replica set).
//    Se la seconda fallisse, basta rilanciare l'updateMany con le celle della stazione.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file crud/D2_rimuovi_cella.js
//       (sul database completo: .../lucciole). Se non si indica il database, si usa `lucciole`.
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

function sommaPesi(celle) {
  return celle.reduce((somma, c) => somma + c.peso, 0);
}

// ---- Scelta della stazione e della cella ----------------------------------------------

// Prima stazione (per _id) con almeno due celle e con misure annuali.
let stazione = null;
const candidate = lucciole.stazioni
  .find({ "celle.1": { $exists: true } })
  .sort({ _id: 1 });
while (candidate.hasNext()) {
  const s = candidate.next();
  if (lucciole.misure_annuali.countDocuments({ stazione_id: s._id }) > 0) {
    stazione = s;
    break;
  }
}
if (!stazione) {
  throw new Error(
    "Non trovo una stazione con almeno due celle e con misure annuali."
  );
}

const ID = stazione._id;
// La cella con il peso più basso (a parità, la prima).
const H3 = [...stazione.celle].sort((a, b) => a.peso - b.peso)[0].h3;
const nMisure = lucciole.misure_annuali.countDocuments({ stazione_id: ID });

// ---- Operazione -----------------------------------------------------------------------

print("Stazione:", ID, "- misure annuali:", nMisure);
print(
  "Prima:  celle =",
  stazione.celle.length,
  "- somma dei pesi =",
  sommaPesi(stazione.celle)
);
print("Cella da togliere:", H3);

// 1) stazione: si toglie la cella e si dividono i pesi rimasti per la loro somma
const risultato = lucciole.stazioni.updateOne({ _id: ID, "celle.h3": H3 }, [
  {
    $set: {
      celle: {
        $let: {
          vars: {
            resto: {
              $filter: {
                input: "$celle",
                as: "c",
                cond: { $ne: ["$$c.h3", H3] },
              },
            },
          },
          in: {
            $map: {
              input: "$$resto",
              as: "c",
              in: {
                $mergeObjects: [
                  "$$c",
                  { peso: { $divide: ["$$c.peso", { $sum: "$$resto.peso" }] } },
                ],
              },
            },
          },
        },
      },
    },
  },
]);
print(
  "\n1) stazione: matchedCount",
  risultato.matchedCount,
  "- modifiedCount",
  risultato.modifiedCount
);
if (risultato.modifiedCount !== 1) {
  throw new Error(
    "La stazione non è stata modificata: le misure non vengono toccate."
  );
}

// 2) misure annuali: si copiano le nuove celle della stazione in tutti i suoi anni
const dopo = lucciole.stazioni.findOne({ _id: ID }, { celle: 1 });
const misure = lucciole.misure_annuali.updateMany(
  { stazione_id: ID },
  { $set: { celle: dopo.celle } }
);
print(
  "2) misure annuali: matchedCount",
  misure.matchedCount,
  "- modifiedCount",
  misure.modifiedCount
);

print(
  "\nDopo:   celle =",
  dopo.celle.length,
  "- somma dei pesi =",
  sommaPesi(dopo.celle)
);
print(
  "Misure con le stesse celle della stazione:",
  lucciole.misure_annuali.countDocuments({
    stazione_id: ID,
    celle: dopo.celle,
  }),
  "su",
  nMisure
);
