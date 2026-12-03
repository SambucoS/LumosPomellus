// Creazione degli indici del database `lucciole` (stato finale, 8 indici oltre a _id).
// Si puo' rilanciare: createIndex non fa nulla se l'indice esiste gia' con le stesse opzioni.
// Uso:  mongosh "mongodb://localhost:27017" --file indexes/crea_indici.js
//       (oppure incolla il contenuto nella shell di MongoDB Compass)
// Ogni indice e' motivato nella relazione, sezione 5, con l'explain prima e dopo in explain/.

db = db.getSiblingDB("lucciole");

// misure_annuali: ricerca per stazione e anno (unico, e' l'identita' della misura), per sostanza, per cella
db.misure_annuali.createIndex({ stazione_id: 1, anno: 1 }, { unique: true });
db.misure_annuali.createIndex({ "sostanze.id": 1, anno: 1 });
db.misure_annuali.createIndex({ "celle.h3": 1, anno: 1 });

// osservazioni: vicinanza a un punto (OP2) e ricerca per cella e anno (OP1)
db.osservazioni.createIndex({ posizione: "2dsphere" });
db.osservazioni.createIndex({ cella_h3: 1, anno: 1 }, { sparse: true });

// pixel: tutti i pixel di una cella (OP4)
db.pixel.createIndex({ cella_h3: 1 });

// turismo: zone e regioni che coprono una cella (OP1, OP4)
db.zone_turistiche.createIndex({ "celle.h3": 1 });
db.regioni_turismo.createIndex({ "celle.h3": 1 });

// verifica: elenco degli indici di ogni collezione
db.getCollectionNames().forEach((c) => {
  print(
    c +
      ": " +
      db
        .getCollection(c)
        .getIndexes()
        .map((i) => i.name)
        .join(", ")
  );
});
