//
// C2 - Aggiunta di misure a un anno di una stazione, con upsert (OP2)
//
// In `misure_annuali` c'è un documento per stazione e anno (`_id` = "<stazione_id>:<anno>") che
// contiene l'array `sostanze` e il `riepilogo`. L'operazione aggiunge una sostanza all'anno
// successivo a quello più recente della stazione:
//   - se il documento di quell'anno non esiste, l'upsert lo crea;
//   - se esiste già, l'upsert lo aggiorna e non lo duplica.
//
// Lo script la esegue due volte sullo stesso anno, con due sostanze diverse: la prima volta
// inserisce (upsertedCount 1), la seconda aggiorna (matchedCount 1).
//
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file crud/C2_misura_annuale.js
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// ---- Scelta della stazione, dell'anno e delle sostanze ---------------------------------

// Una stazione con i suoi anni.
const gruppo = lucciole.misure_annuali
  .aggregate([
    { $group: { _id: "$stazione_id", anni: { $push: "$anno" } } },
    { $sort: { _id: 1 } },
    { $limit: 1 },
  ])
  .toArray()[0];
if (!gruppo) {
  throw new Error("Nessuna misura annuale in questo database.");
}

const STAZIONE = gruppo._id;
const annoUltimo = Math.max(...gruppo.anni);
const ANNO = annoUltimo + 1;
const ID = STAZIONE + ":" + ANNO;

// Documento dell'anno più recente: da lì si copiano i campi fissi e si vedono le sostanze già misurate.
const base = lucciole.misure_annuali.findOne({
  stazione_id: STAZIONE,
  anno: annoUltimo,
});
const giaMisurate = base.sostanze.map((s) => s.id);

// Due sostanze vere, non ancora misurate in quella stazione.
const sostanze = lucciole.sostanze
  .find({ _id: { $nin: giaMisurate } })
  .sort({ _id: 1 })
  .limit(2)
  .toArray();
if (sostanze.length < 2) {
  throw new Error(
    "Servono due sostanze non ancora misurate in questa stazione."
  );
}

// Elemento dell'array `sostanze`: `rilevate` volte su `n` analisi, con media sotto il limite
// di qualità annuo della sostanza (eqs.media_annua_ug_l). I valori decimali sono double.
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

// Aggiunge una sostanza all'anno ANNO della stazione; lo crea se non esiste.
function aggiungiSostanza(sostanza, n, rilevate) {
  const risultato = lucciole.misure_annuali.updateOne(
    { _id: ID },
    {
      // Solo se il documento viene creato: campi fissi copiati dall'anno precedente.
      $setOnInsert: {
        stazione_id: STAZIONE,
        anno: ANNO,
        fonte: base.fonte,
        area: base.area,
        paese: base.paese,
        categoria_acqua: base.categoria_acqua,
        nel_perimetro: base.nel_perimetro,
      },
      $push: { sostanze: elemento(sostanza, n, rilevate) },
      // Il riepilogo conta le sostanze rilevate; gli altri due contatori restano a 0.
      $inc: {
        "riepilogo.n_rilevate": rilevate > 0 ? 1 : 0,
        "riepilogo.superamenti_mac": 0,
        "riepilogo.sopra_eqs_media": 0,
      },
    },
    { upsert: true }
  );
  print(
    "  " + sostanza._id + " (" + sostanza.nome + "): matchedCount",
    risultato.matchedCount + ", upsertedCount",
    risultato.upsertedCount
  );
}

// ---- Operazione -----------------------------------------------------------------------

print("Stazione:", STAZIONE, "- anni presenti:", gruppo.anni.join(", "));
print("Documento da scrivere:", ID);
print(
  "Prima:  esiste =",
  lucciole.misure_annuali.countDocuments({ _id: ID }) > 0
);

print(
  "\n1) La prima sostanza (rilevata 1 volta su 4): il documento non esiste, viene inserito"
);
aggiungiSostanza(sostanze[0], 4, 1);

print(
  "2) La seconda sostanza (mai rilevata, 4 analisi): il documento esiste, viene aggiornato"
);
aggiungiSostanza(sostanze[1], 4, 0);

const dopo = lucciole.misure_annuali.findOne({ _id: ID });
print("\nDopo:   sostanze nel documento =", dopo.sostanze.length);
printjson(dopo.riepilogo);
print(
  "Documenti di",
  STAZIONE,
  "=",
  lucciole.misure_annuali.countDocuments({ stazione_id: STAZIONE })
);
