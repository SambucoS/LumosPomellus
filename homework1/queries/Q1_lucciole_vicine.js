//
// Q1 - Lucciole vicino a me (OP2)
//
// Le 20 osservazioni con lucciole più recenti entro 25 km da un punto.
//
// Note:
//  - Il punto è la posizione di un'osservazione del database (in un'applicazione sarebbero le
//    coordinate GPS dell'utente). Quell'osservazione compare nel risultato, a distanza 0.
//  - `$geoWithin` con `$centerSphere` cerca le osservazioni dentro un cerchio; il raggio è in
//    radianti: 25 km / 6378,1 km (raggio della Terra).
//  - `presente: true` esclude i rilievi di Firefly Watch in cui non sono state viste lucciole.
//  - `$geoWithin` non ordina: l'ordine per data (dalla più recente) è del `sort`. Le osservazioni
//    senza `data` (giorno ignoto) finiscono in fondo.
//  - L'indice 2dsphere su `posizione` (indexes/crea_indici.js, sezione 5 della relazione)
//    accelera la ricerca ma non è obbligatorio per `$geoWithin`.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file queries/Q1_lucciole_vicine.js
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// Punto di partenza: la prima osservazione con lucciole e posizione (per _id).
const centro = lucciole.osservazioni
  .find({ presente: true, posizione: { $exists: true } }, { posizione: 1 })
  .sort({ _id: 1 })
  .limit(1)
  .toArray()[0];
if (!centro) {
  throw new Error(
    "Nessuna osservazione con lucciole e posizione in questo database."
  );
}
print(
  "Punto di partenza:",
  centro._id,
  "- coordinate [lon, lat]:",
  centro.posizione.coordinates.join(", ")
);

const vicine = lucciole.osservazioni
  .find(
    {
      presente: true,
      posizione: {
        $geoWithin: {
          $centerSphere: [centro.posizione.coordinates, 25 / 6378.1],
        },
      },
    },
    { "gbif.specie": 1, data: 1, "posizione.coordinates": 1 }
  )
  .sort({ data: -1 })
  .limit(20)
  .toArray();

print(
  "Osservazioni entro 25 km (massimo 20, dalla più recente):",
  vicine.length
);
vicine.forEach((o) => printjson(o));
