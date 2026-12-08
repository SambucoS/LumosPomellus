//
// Q2 - Stazioni in cui una sostanza supera la soglia ambientale (OP3)
//
// Data una sostanza, trova le misure annuali in cui la sua concentrazione media supera la soglia
// ambientale (EQS, `sostanze.eqs.media_annua_ug_l`), in un intervallo di anni, dalla più vecchia.
// Per ogni misura restituisce solo l'elemento di quella sostanza, non tutto l'array.
//
// La sostanza non è scritta a mano: si prende la prima sostanza (per _id della misura) che in
// almeno una misura supera la soglia.
//
// Note:
//  - `$elemMatch` obbliga le due condizioni (`id` e `supera_eqs_media: true`) a valere sullo
//    stesso elemento dell'array. Con la notazione col punto basterebbe che una sostanza qualsiasi
//    superi la soglia e che un'altra abbia l'id cercato.
//  - La proiezione `"sostanze.$": 1` restituisce solo l'elemento che ha soddisfatto il filtro.
//    Funziona nella `find`; in un'aggregate non esiste e andrebbe sostituita da `$filter`.
//  - L'intervallo di anni è il periodo dello studio (2012-2023); si cambia in testa allo script.
//  - `limit` e `sort` sono solo per rendere l'output leggibile.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file queries/Q2_sostanza_sopra_soglia.js
//       (sul database completo: .../lucciole). Se non si indica il database, si usa `lucciole`.
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

const ANNO_DA = 2012;
const ANNO_A = 2023;
const MAX_RISULTATI = 20;

// ---- Scelta della sostanza ------------------------------------------------------------

const esempio = lucciole.misure_annuali
  .find({ "sostanze.supera_eqs_media": true }, { "sostanze.$": 1 })
  .sort({ _id: 1 })
  .limit(1)
  .toArray()[0];
if (!esempio) {
  throw new Error(
    "Nessuna misura con una sostanza sopra la soglia in questo database."
  );
}
const SOSTANZA = esempio.sostanze[0].id;
print("Sostanza scelta:", SOSTANZA, "- anni:", ANNO_DA, "-", ANNO_A);

// ---- Query ----------------------------------------------------------------------------

const misure = lucciole.misure_annuali
  .find(
    {
      anno: { $gte: ANNO_DA, $lte: ANNO_A },
      sostanze: { $elemMatch: { id: SOSTANZA, supera_eqs_media: true } },
    },
    { stazione_id: 1, anno: 1, "sostanze.$": 1 }
  )
  .sort({ anno: 1, _id: 1 })
  .limit(MAX_RISULTATI)
  .toArray();

print("Misure trovate (massimo " + MAX_RISULTATI + "):", misure.length);
misure.forEach((m) => printjson(m));
