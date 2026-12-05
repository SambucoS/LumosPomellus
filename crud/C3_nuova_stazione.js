//
// C3 - Inserimento di una nuova stazione che copre piu' celle (OP5)
//
// Si noti che il calcolo delle celle su cui agisce una stazione non sarebbe richiesto all'utente
// in un'applicazione: avviene tramite un calcolo automatico, eseguito dallo script
//   import/14_celle_stazioni.py
// a partire dal corpo idrico della stazione .
// Qui `celle` e `peso` sono i valori gia' calcolati da quello script. In un'applicazione con
// interfaccia sarebbe il backend a lanciarlo prima dell'inserimento.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file crud/C3_nuova_stazione.js
//       (sul database completo: .../lucciole)
//

// Database di lavoro: quello indicato nella connessione (vedi "Uso"); se non è indicato, `lucciole`.
const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;
const ID = "WB:IT03PO1080310U0001";

// Se la stazione è già presente (nel database completo c'è, nel sample potrebbe non esserci)
// la tolgo per poterla inserire come nuova e poter rilanciare lo script; se non c'è, non si
// cancella nulla. Le sue misure in misure_annuali
// non si toccano in questo caso. In un'eliminazione definitiva della stazione
// andrebbero cancellate anche le sue misure in misure_annuali con un deleteMany su stazione_id;
// qui non lo si fa perché la stazione viene reinserita subito
const count = lucciole.stazioni.countDocuments({ _id: ID });
print("Prima:  stazioni con questo _id =", count);
if (count == 1) {
  lucciole.stazioni.deleteOne({ _id: ID });
}

// Inserimento. Il validator di `stazioni` controlla campi obbligatori, formato di _id e delle
// celle H3, e che la somma dei pesi sia 1.
const stazione = {
  _id: ID,
  fonte: "Waterbase",
  area: "Europa",
  paese: "IT",
  codice: "IT03PO1080310U0001",
  schemi_codice: ["eu"],
  categoria_acqua: "GW",
  nome: "MEZZAGO",
  nel_perimetro: true,
  riservata: true,
  corpo_idrico: {
    codice: "IT03GWBISSAPTA",
    nome: "CORPO IDRICO SOTTERRANEO SUPERFICIALE DI ALTA PIANURA BACINO TICINO - ADDA",
    tipo: "groundWaterBody",
    distretto: "DISTRETTO FIUME PO",
  },
  problemi: ["senza_coordinate"],
  misure: { n: 946, primo_anno: 2015, ultimo_anno: 2024, n_sostanze: 104 },
  celle: [
    {
      h3: "851f9903fffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.018966,
      origine: "corpo_idrico",
    },
    {
      h3: "851f99dbfffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.151567,
      origine: "corpo_idrico",
    },
    {
      h3: "851f99d7fffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.017546,
      origine: "corpo_idrico",
    },
    {
      h3: "851f98affffffff",
      h3_r3: "831f98fffffffff",
      peso: 0.005697,
      origine: "corpo_idrico",
    },
    {
      h3: "851f9957fffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.006088,
      origine: "corpo_idrico",
    },
    {
      h3: "851f99cbfffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.091291,
      origine: "corpo_idrico",
    },
    {
      h3: "851f991bfffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.128272,
      origine: "corpo_idrico",
    },
    {
      h3: "851f990bfffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.001066,
      origine: "corpo_idrico",
    },
    {
      h3: "851f98a7fffffff",
      h3_r3: "831f98fffffffff",
      peso: 0.013182,
      origine: "corpo_idrico",
    },
    {
      h3: "851f9913fffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.066621,
      origine: "corpo_idrico",
    },
    {
      h3: "851f9837fffffff",
      h3_r3: "831f98fffffffff",
      peso: 0.024639,
      origine: "corpo_idrico",
    },
    {
      h3: "851f99c3fffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.15021,
      origine: "corpo_idrico",
    },
    {
      h3: "851f99c7fffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.109504,
      origine: "corpo_idrico",
    },
    {
      h3: "851f99d3fffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.08902,
      origine: "corpo_idrico",
    },
    {
      h3: "851f99cffffffff",
      h3_r3: "831f99fffffffff",
      peso: 0.12633,
      origine: "corpo_idrico",
    },
  ],
  celle_esito: "corpo_idrico",
};
printjson(lucciole.stazioni.insertOne(stazione));

// Dopo l'inserimento: la stazione c'e', ha 15 celle e i pesi sommano a 1.
print(
  "Dopo:   stazioni con questo _id =",
  lucciole.stazioni.countDocuments({ _id: ID })
);
printjson(
  lucciole.stazioni
    .aggregate([
      { $match: { _id: ID } },
      {
        $project: {
          _id: 1,
          n_celle: { $size: "$celle" },
          somma_pesi: { $sum: "$celle.peso" },
        },
      },
    ])
    .toArray()
);

// -------------------------------------------------------------------------------------
// Caso di rifiuto: la stessa stazione, ma con un peso alterato (0.2 al posto di 0.024639),
// quindi con i pesi che non sommano piu' a 1. Il validator di `stazioni` deve rifiutarla
// ("Document failed validation"): i pesi non sono quelli prodotti dallo script di calcolo.
// Uso un _id diverso per non confondere l'errore con una chiave duplicata.
// -------------------------------------------------------------------------------------
const stazioneErrata = {
  ...stazione,
  _id: "WB:IT03PO1080310U0001-PROVA",
  celle: stazione.celle.map((c, i) => (i === 10 ? { ...c, peso: 0.2 } : c)),
};
const sommaErrata = stazioneErrata.celle.reduce((s, c) => s + c.peso, 0);
print("Inserimento con pesi errati (somma =", sommaErrata.toFixed(6) + "):");
try {
  lucciole.stazioni.insertOne(stazioneErrata);
  // Non dovrebbe mai arrivare qui: se succede il validator non e' attivo; pulisco e lo segnalo.
  lucciole.stazioni.deleteOne({ _id: stazioneErrata._id });
  print(
    "ATTENZIONE: inserimento accettato, il validator non ha controllato la somma dei pesi"
  );
} catch (e) {
  print("Rifiutato dal validator:", e.codeName, "(codice " + e.code + ")");
  print("Motivo: la somma dei pesi deve valere 1 (tolleranza 0,001).");
}
print(
  "Stazioni con _id di prova dopo il tentativo =",
  lucciole.stazioni.countDocuments({ _id: stazioneErrata._id })
);
