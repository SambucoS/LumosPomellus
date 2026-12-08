//
// U1 - Aggiunta di una sostanza a una misura annuale esistente (OP5)
//
// In `misure_annuali` ogni documento ha l'array `sostanze` (una voce per sostanza misurata in quella
// stazione e in quell'anno) e un `riepilogo` che le riassume. L'operazione aggiunge una sostanza
// all'array e aggiorna il riepilogo nello stesso update.
//
// Note:
//  - `$push` aggiunge la voce a `sostanze`; `$inc` aggiorna i contatori del `riepilogo`. Stanno nello
//    stesso update: un update su un solo documento è atomico, e il validator controlla il documento
//    dopo tutte le modifiche. Se `riepilogo` non coincidesse con `sostanze` l'update verrebbe rifiutato.
//  - Il filtro contiene anche `"sostanze.id": { $ne: <id> }`: se la sostanza è già misurata in quel
//    documento non si trova nulla (matchedCount 0) e non si duplica.
//  - La misura è la prima per `_id`; la sostanza è la prima del catalogo non ancora misurata in
//    quella misura. Nessun valore è scritto a mano: ogni esecuzione aggiunge una sostanza nuova, quindi
//    si può rilanciare senza ricaricare il sample.
//  - La sostanza è vera (collezione `sostanze`); i valori misurati sono un esempio, sotto il limite di
//    qualità della sostanza (`eqs`), quindi senza superamenti. I decimali sono double.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file crud/U1_aggiungi_sostanza.js
//       (sul database completo: .../lucciole). Se non si indica il database, si usa `lucciole`.
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// ---- Scelta della misura e della sostanza ----------------------------------------------

// Una misura annuale esistente: la prima per _id.
const misura = lucciole.misure_annuali
  .find({})
  .sort({ _id: 1 })
  .limit(1)
  .toArray()[0];
if (!misura) {
  throw new Error("Nessuna misura annuale in questo database.");
}
const ID = misura._id;
const giaMisurate = misura.sostanze.map((s) => s.id);

// Una sostanza vera, non ancora misurata in quella misura.
const sostanza = lucciole.sostanze
  .find({ _id: { $nin: giaMisurate } })
  .sort({ _id: 1 })
  .limit(1)
  .toArray()[0];
if (!sostanza) {
  throw new Error(
    "Tutte le sostanze del catalogo sono già misurate in " + ID + "."
  );
}

// Voce dell'array `sostanze`: `rilevate` volte su `n` analisi, con media sotto il limite di
// qualità annuo della sostanza (eqs.media_annua_ug_l). I valori decimali sono double.
function elemento(sostanza, n, rilevate) {
  const eqsMedia = (sostanza.eqs && sostanza.eqs.media_annua_ug_l) || 0.001;
  return {
    id: sostanza._id,
    n: n,
    rilevate: rilevate,
    freq: Double(rilevate / n),
    media_ug_l: Double(eqsMedia / 2),
    loq_mediano_ug_l: Double(eqsMedia),
    superamenti_mac: 0,
  };
}

// ---- Operazione -----------------------------------------------------------------------

const N_ANALISI = 4;
const RILEVATE = 1;

print("Misura:", ID, "- sostanze già misurate:", giaMisurate.length);
print("Sostanza da aggiungere:", sostanza._id, "(" + sostanza.nome + ")");
print("Prima: sostanze =", misura.sostanze.length);
printjson(misura.riepilogo);

const risultato = lucciole.misure_annuali.updateOne(
  { _id: ID, "sostanze.id": { $ne: sostanza._id } },
  {
    $push: { sostanze: elemento(sostanza, N_ANALISI, RILEVATE) },
    // Il riepilogo conta le sostanze rilevate; gli altri due contatori restano invariati.
    $inc: {
      "riepilogo.n_rilevate": RILEVATE > 0 ? 1 : 0,
      "riepilogo.superamenti_mac": 0,
      "riepilogo.sopra_eqs_media": 0,
    },
  }
);
print(
  "\nmatchedCount",
  risultato.matchedCount,
  "- modifiedCount",
  risultato.modifiedCount
);

const dopo = lucciole.misure_annuali.findOne({ _id: ID });
print("Dopo:  sostanze =", dopo.sostanze.length);
printjson(dopo.riepilogo);
