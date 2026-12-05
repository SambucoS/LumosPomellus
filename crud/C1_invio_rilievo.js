//
// C1 - Inserimento di una nuova osservazione su un pixel esistente (OP6)
//
// L'operazione ha due scritture, su due collezioni:
//   1. si inserisce l'osservazione in `osservazioni` (campo `pixel` = _id del pixel);
//   2. si aggiorna il pixel: `$inc` sul contatore `lucciole` (se il campo non c'è, $inc lo crea
//      con il valore 1) e `$set` di `tipo: "osservazione"`, perché un pixel di controllo che
//      riceve la sua prima osservazione smette di essere di controllo.
//
// Note:
//  - MongoDB non ha chiavi esterne: non controlla che `pixel` esista. Lo si verifica prima di
//    inserire, per non lasciare osservazioni orfane.
//  - Le due scritture non sono atomiche (servirebbe una transazione, che richiede un replica set).
//    Se l'inserimento viene rifiutato dal validator lo script si ferma prima dell'aggiornamento.
//  - Nel sample i contatori dei pixel derivano dal database completo, quindi coincidono con le
//    osservazioni presenti solo per alcuni pixel. Il pixel scelto qui è di controllo e non ha
//    osservazioni: parte senza il campo `lucciole` e finisce con 1 osservazione e lucciole = 1.
//  - L'osservazione è un esempio: i valori sono quelli di un'osservazione GBIF reale, adattati
//    alla posizione del pixel scelto. In un'applicazione l'utente la inserirebbe da interfaccia.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file crud/C1_nuova_osservazione.js
//       (sul database completo: .../lucciole). Se non si indica il database, si usa `lucciole`.
// Per rilanciarla sullo stesso database ricaricare prima il sample (python sample/carica_sample.py).
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;
const PIXEL = "h06v05_0318_1806"; // pixel di controllo presente nel sample
const OSS_ID = "GBIF:9999999999"; // _id d'esempio, non appartiene a nessuna osservazione reale

function statoPixel(id) {
  return lucciole.pixel.findOne({ _id: id }, { tipo: 1, lucciole: 1 });
}

// L'osservazione da inserire. Il validator di `osservazioni` controlla campi obbligatori, tipi e
// formati. `incertezza_m` deve essere un double: da mongosh un intero è un int, quindi si scrive
// Double(135).
const osservazione = {
  _id: OSS_ID,
  fonte: "GBIF",
  tipo: "presenza",
  area: "USA",
  paese: "US",
  stato: "Utah",
  contea: { nome: "Millard", gadm: "USA.45.14_1" },
  posizione: { type: "Point", coordinates: [-112.4725, 38.6728] },
  cella_h3: "85299307fffffff",
  cella_h3_r3: "832993fffffffff",
  incertezza_m: Double(135),
  data: ISODate("2026-10-03T00:00:00.000Z"),
  anno: 2026,
  mese: 10,
  presente: true,
  nel_perimetro: true,
  uso: { risoluzione_5: true, evento: true, m2: true },
  gbif: {
    specie: "Photinus pyralis",
    genere: "Photinus",
    rango: "SPECIES",
    taxon: "4GSXS",
    nome_accettato: "Photinus pyralis (Linnaeus, 1758)",
    tipo_record: "HUMAN_OBSERVATION",
    dataset: "50c9509d-22c7-4a22-a47d-8c48425ef4a7",
    nome_dataset: "iNaturalist research-grade observations",
    editore: "iNaturalist.org",
    licenza: "CC_BY_NC_4_0",
    osservatore: "oss_fcd0ea4acfe2",
  },
  pixel: PIXEL,
};

// Prima dell'operazione.
print(
  "Prima:  osservazioni del pixel =",
  lucciole.osservazioni.countDocuments({ pixel: PIXEL })
);
printjson(statoPixel(PIXEL));

if (lucciole.osservazioni.countDocuments({ _id: OSS_ID }) > 0) {
  print(
    "L'osservazione " +
      OSS_ID +
      " esiste già: C1 è già stata eseguita su questo database."
  );
  print(
    "Ricaricare il sample (python sample/carica_sample.py) per rilanciarla."
  );
} else {
  // 0. Il pixel deve esistere.
  if (statoPixel(PIXEL) === null) {
    throw new Error(
      "Il pixel " + PIXEL + " non esiste: l'osservazione non viene inserita."
    );
  }

  // 1. Inserimento dell'osservazione (documento definito sopra).
  printjson(lucciole.osservazioni.insertOne(osservazione));

  // 2. Aggiornamento del pixel: contatore e tipo.
  printjson(
    lucciole.pixel.updateOne(
      { _id: PIXEL },
      { $inc: { lucciole: 1 }, $set: { tipo: "osservazione" } }
    )
  );

  // Dopo l'operazione: 1 osservazione, lucciole = 1, tipo = osservazione.
  print(
    "Dopo:   osservazioni del pixel =",
    lucciole.osservazioni.countDocuments({ pixel: PIXEL })
  );
  printjson(statoPixel(PIXEL));
}

// Caso di rifiuto: la stessa osservazione, ma con `incertezza_m` scritto come intero (135 e non
// Double(135)). Il validator di `osservazioni` vuole un double e deve rifiutarla .
// Uso un _id diverso per non confondere l'errore con una
// chiave duplicata. L'aggiornamento del pixel non viene eseguito.
const osservazioneErrata = {
  ...osservazione,
  _id: "GBIF:9999999998",
  incertezza_m: 135,
};
print("Inserimento con incertezza_m intero:");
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
