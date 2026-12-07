//
// C2 - Misura annuale di una stazione, con sostituzione se l'anno esiste già (OP5)
//
// In `misure_annuali` c'è un documento per stazione e anno (`_id` = "<stazione_id>:<anno>") con i dati
// della stazione copiati, l'array `sostanze` e il `riepilogo`. L'operazione scrive l'anno intero in un
// colpo solo, con `replaceOne` e `upsert`:
//   - se il documento di quell'anno non esiste, viene inserito;
//   - se esiste già, viene sostituito per intero (le misure nuove prendono il posto delle vecchie).
//
// Lo script la esegue due volte sullo stesso anno: la prima inserisce (upsertedCount 1), la seconda
// sostituisce (matchedCount 1, modifiedCount 1) con una sostanza in più.
//
// Note:
//  - I dati della stazione (fonte, area, paese, categoria d'acqua, perimetro, posizione, celle) sono
//    letti dalla collezione `stazioni`, non scritti a mano: è la regola di coerenza della sezione 4.
//    `posizione` e `celle` si copiano solo se la stazione le ha.
//  - Il `riepilogo` è calcolato dall'array `sostanze` con la stessa funzione che costruisce il
//    documento: non può essere incoerente, e il validator lo ricontrolla comunque.
//  - `replaceOne` sostituisce tutto il documento tranne `_id`: per questo il documento nuovo contiene
//    già tutte le sostanze. Con `upsert: true` lo stesso documento viene inserito se non c'è.
//  - Le sostanze sono vere (collezione `sostanze`); i valori misurati sono un esempio, sotto il limite
//    di qualità della sostanza (`eqs`), quindi senza superamenti. I decimali sono double.
//  - Ogni esecuzione sceglie come anno il più recente della stazione + 1, quindi si può rilanciare
//    senza ricaricare il sample.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file crud/C2_misura_annuale_upsert.js
//       (sul database completo: .../lucciole). Se non si indica il database, si usa `lucciole`.
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// ---- Scelta della stazione, dell'anno e delle sostanze ---------------------------------

// Prima stazione (per codice) con il suo anno più recente: usa l'indice {stazione_id, anno}.
const ultima = lucciole.misure_annuali
  .find({}, { stazione_id: 1, anno: 1 })
  .sort({ stazione_id: 1, anno: -1 })
  .limit(1)
  .toArray()[0];
if (!ultima) {
  throw new Error("Nessuna misura annuale in questo database.");
}

const STAZIONE = ultima.stazione_id;
const ANNO = ultima.anno + 1;
const ID = STAZIONE + ":" + ANNO;

const stazione = lucciole.stazioni.findOne({ _id: STAZIONE });
if (!stazione) {
  throw new Error(
    "La stazione " + STAZIONE + " non è nella collezione stazioni."
  );
}

// Quattro sostanze vere del catalogo.
const sostanze = lucciole.sostanze.find({}).sort({ _id: 1 }).limit(4).toArray();
if (sostanze.length < 4) {
  throw new Error("Servono almeno quattro sostanze nel catalogo.");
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

// Documento completo dell'anno ANNO: dati della stazione + sostanze + riepilogo calcolato.
// `voci` è l'elenco di coppie [sostanza, rilevate]; le analisi per sostanza sono sempre 4.
function documento(voci) {
  const elementi = voci.map(([sostanza, rilevate]) =>
    elemento(sostanza, 4, rilevate)
  );
  const doc = {
    _id: ID,
    stazione_id: STAZIONE,
    anno: ANNO,
    fonte: stazione.fonte,
    area: stazione.area,
    paese: stazione.paese,
    categoria_acqua: stazione.categoria_acqua,
    nel_perimetro: stazione.nel_perimetro,
  };
  if (stazione.posizione) doc.posizione = stazione.posizione;
  if (stazione.celle) doc.celle = stazione.celle;
  doc.riepilogo = {
    n_rilevate: elementi.filter((e) => e.rilevate > 0).length,
    superamenti_mac: elementi.reduce(
      (somma, e) => somma + e.superamenti_mac,
      0
    ),
    sopra_eqs_media: elementi.filter((e) => e.supera_eqs_media === true).length,
  };
  doc.sostanze = elementi;
  return doc;
}

// Scrive l'anno: lo inserisce se manca, lo sostituisce se c'è.
function scriviAnno(voci) {
  const risultato = lucciole.misure_annuali.replaceOne(
    { _id: ID },
    documento(voci),
    { upsert: true }
  );
  print(
    "  matchedCount",
    risultato.matchedCount,
    "- modifiedCount",
    risultato.modifiedCount,
    "- upsertedCount",
    risultato.upsertedCount
  );
}

// ---- Operazione -----------------------------------------------------------------------

print("Stazione:", STAZIONE, "- ultimo anno presente:", ultima.anno);
print("Documento da scrivere:", ID);
print(
  "Prima:  esiste =",
  lucciole.misure_annuali.countDocuments({ _id: ID }) > 0
);

print(
  "\n1) Tre sostanze (la prima rilevata 1 volta su 4): il documento non esiste, viene inserito"
);
scriviAnno([
  [sostanze[0], 1],
  [sostanze[1], 0],
  [sostanze[2], 0],
]);

const dopoInserimento = lucciole.misure_annuali.findOne({ _id: ID });
print("   sostanze nel documento =", dopoInserimento.sostanze.length);

print(
  "2) Stesso anno con quattro sostanze (due rilevate): il documento esiste, viene sostituito"
);
scriviAnno([
  [sostanze[0], 1],
  [sostanze[1], 0],
  [sostanze[2], 2],
  [sostanze[3], 0],
]);

const dopo = lucciole.misure_annuali.findOne({ _id: ID });
print("\nDopo:   sostanze nel documento =", dopo.sostanze.length);
printjson(dopo.riepilogo);
print(
  "Documenti di",
  STAZIONE,
  "=",
  lucciole.misure_annuali.countDocuments({ stazione_id: STAZIONE })
);
