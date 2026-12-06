//
// C1 - Inserimento di una nuova osservazione su un pixel esistente (OP6)
//
// L'operazione ha due scritture, su due collezioni:
//   1. si inserisce l'osservazione in `osservazioni` (campo `pixel` = _id del pixel);
//   2. si aggiorna il pixel: `$inc` sul contatore `lucciole` (se il campo non c'è, $inc lo crea
//      con il valore 1) e `$set` di `tipo: "osservazione"`, perché un pixel di controllo che
//      riceve la sua prima osservazione smette di essere di controllo.
//
// Lo script esegue l'operazione su due pixel scelti con una query:
//   - un pixel normale il cui contatore `lucciole` coincide con le osservazioni presenti nel
//     database (nel sample il contatore deriva dal database completo, quindi non vale per tutti);
//   - un pixel di controllo (senza osservazioni e senza il campo `lucciole`).
// Le nuove osservazioni sono copie di un'osservazione GBIF reale del pixel normale, con un _id
// casuale: sul pixel normale restano identiche, sul pixel di controllo si sostituiscono pixel,
// posizione e celle H3, e si tolgono i campi che dipendono dal luogo (stato, contea, paese) o dal
// record originale (doppione), che in un'applicazione sarebbero calcolati dinamicamente.
//
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file crud/C1_nuova_osservazione.js
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// Cella H3 di livello `ris` che contiene la cella `h3` (livello più fine): si porta il livello
// nell'indice e si mettono a 7 le cifre dei livelli più fini.
function h3Genitore(h3, ris) {
  let n = BigInt("0x" + h3);
  n = (n & ~(0xfn << 52n)) | (BigInt(ris) << 52n);
  for (let i = ris + 1; i <= 15; i++) n |= 7n << BigInt((15 - i) * 3);
  return n.toString(16);
}

// _id casuale che non esiste ancora (con il prefisso GBIF: come le osservazioni reali).
function idCasuale() {
  let id;
  do {
    id = "GBIF:" + (9000000000 + Math.floor(Math.random() * 999999999));
  } while (lucciole.osservazioni.countDocuments({ _id: id }) > 0);
  return id;
}

function statoPixel(id) {
  return lucciole.pixel.findOne({ _id: id }, { tipo: 1, lucciole: 1 });
}

// ---- Scelta del pixel normale e dell'osservazione modello -----------------------------

// Pixel di tipo "osservazione" con il contatore uguale alle osservazioni presenti.
const candidati = lucciole.pixel
  .aggregate([
    { $match: { tipo: "osservazione" } },
    {
      $lookup: {
        from: "osservazioni",
        let: { pixel_id: "$_id" },
        pipeline: [
          { $match: { $expr: { $eq: ["$pixel", "$$pixel_id"] } } },
          { $project: { _id: 1 } },
        ],
        as: "id_osservazioni",
      },
    },
    {
      $project: { lucciole: 1, n_osservazioni: { $size: "$id_osservazioni" } },
    },
    { $match: { $expr: { $eq: ["$n_osservazioni", "$lucciole"] } } },
    { $sort: { _id: 1 } },
  ])
  .toArray();

// Il primo candidato con un'osservazione GBIF senza `doppione` (che sarebbe un record di gruppo).
let pixelNormale = null;
let modello = null;
for (const c of candidati) {
  modello = lucciole.osservazioni.findOne({
    pixel: c._id,
    fonte: "GBIF",
    doppione: { $exists: false },
  });
  if (modello) {
    pixelNormale = lucciole.pixel.findOne({ _id: c._id });
    break;
  }
}

// Il primo candidato con un'osservazione GBIF senza `doppione`: se il modello appartenesse a un
// gruppo di doppioni, la copia erediterebbe `gruppo` e `rappresentante`.
const pixelControllo = lucciole.pixel
  .find({ tipo: "controllo" })
  .sort({ _id: 1 })
  .limit(1)
  .toArray()[0];

if (!pixelNormale || !pixelControllo) {
  throw new Error(
    "Non trovo un pixel normale coerente e un pixel di controllo: ricaricare il sample."
  );
}

// ---- Costruzione delle osservazioni ---------------------------------------------------

// Copia del modello su `pixel`. Sullo stesso pixel resta identica (tranne l'_id); su un altro
// pixel prende la sua posizione e le sue celle H3.
function clona(modello, pixel) {
  const o = { ...modello, _id: idCasuale(), pixel: pixel._id };
  delete o.doppione; // la copia non fa parte del gruppo di doppioni del modello
  if (pixel._id !== modello.pixel) {
    delete o.stato;
    delete o.contea;
    delete o.paese;
    o.area = pixel.area || modello.area;
    o.posizione = pixel.posizione;
    o.cella_h3 = pixel.cella_h3;
    o.cella_h3_r3 = h3Genitore(pixel.cella_h3, 3);
  }
  if (modello.incertezza_m !== undefined && modello.incertezza_m !== null) {
    o.incertezza_m = Double(Number(modello.incertezza_m));
  }
  return o;
}

// L'operazione completa: inserimento + aggiornamento del pixel.
function inserisciOsservazione(osservazione) {
  const PIXEL = osservazione.pixel;
  print("Osservazione:", osservazione._id, "-> pixel", PIXEL);
  print(
    "Prima:  osservazioni =",
    lucciole.osservazioni.countDocuments({ pixel: PIXEL })
  );
  printjson(statoPixel(PIXEL));

  // 1. Inserimento (il pixel esiste: arriva dalla query).
  lucciole.osservazioni.insertOne(osservazione);

  // 2. Aggiornamento del pixel: contatore e tipo.
  lucciole.pixel.updateOne(
    { _id: PIXEL },
    { $inc: { lucciole: 1 }, $set: { tipo: "osservazione" } }
  );

  print(
    "Dopo:   osservazioni =",
    lucciole.osservazioni.countDocuments({ pixel: PIXEL })
  );
  printjson(statoPixel(PIXEL));
}

print("Modello:", modello._id, "(pixel", modello.pixel + ")");

print("\n=== Pixel normale ===");
inserisciOsservazione(clona(modello, pixelNormale));

print("\n=== Pixel di controllo ===");
inserisciOsservazione(clona(modello, pixelControllo));

// -------------------------------------------------------------------------------------
// Caso di rifiuto: la stessa osservazione, ma con `incertezza_m` scritto come intero (135 e non
// Double(135)). Il validator di `osservazioni` vuole un double e deve rifiutarla
// ("Document failed validation"). L'aggiornamento del pixel non viene eseguito.
// -------------------------------------------------------------------------------------
const osservazioneErrata = {
  ...clona(modello, pixelNormale),
  incertezza_m: 135,
};
print("\nInserimento con incertezza_m intero:");
try {
  lucciole.osservazioni.insertOne(osservazioneErrata);
  // Non dovrebbe mai arrivare qui: se succede il validator non è attivo; pulisco e lo segnalo.
  lucciole.osservazioni.deleteOne({ _id: osservazioneErrata._id });
  print(
    "ATTENZIONE: inserimento accettato, il validator non ha controllato il tipo"
  );
} catch (e) {
  print("Rifiutato dal validator:", e.codeName, "(codice " + e.code + ")");
  print("Motivo: incertezza_m deve essere un double.");
}
print(
  "Osservazioni con _id di prova dopo il tentativo =",
  lucciole.osservazioni.countDocuments({ _id: osservazioneErrata._id })
);
