//
// Q3 - Punti di controllo bui e verdi, senza lucciole (OP4)
//
// In una cella H3 e nei suoi sei vicini, trova i pixel di controllo (senza lucciole osservate) che
// in un anno hanno poca luce notturna e molto verde: i posti dove le lucciole ci si aspetterebbero,
// da confrontare con i pixel che invece le hanno (P3). Restituisce i più verdi per primi.
//
// Note:
//  - "Buio": `luce_nw_cm2_sr` dell'anno scelto <= SOGLIA_LUCE (nW/cm2/sr). "Verde": bosco o prati
//    >= SOGLIA_VERDE per cento della copertura (`copertura.gruppi`). Sono soglie nostre, non standard.
//  - Anno e luce stanno nello stesso elemento di `anni`: per questo si usa `$elemMatch`. Con la
//    notazione col punto la luce potrebbe essere di un anno diverso da quello scelto.
//  - La proiezione `anni: { $elemMatch: { anno } }` restituisce solo l'anno scelto, non tutti e 12.
//  - La luce dei pixel di controllo c'è solo per 2012, 2017 e 2023 (per gli altri anni non c'è il
//    dato, e il pixel non passa il filtro).
//  - Le sette celle sono le stesse di P3. In un'applicazione le calcolerebbe l'interfaccia (cella
//    scelta dall'utente e `h3.grid_ring`); qui sono fisse. La cella centrale (8544ca03fffffff) cade
//    nel Great Smoky Mountains NP.
//  - `limit` e `sort` servono solo a rendere l'output leggibile.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file queries/Q3_punti_bui_senza_lucciole.js
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// Anno di riferimento: 2012, 2017 o 2023 (gli anni con la luce dei controlli).
const ANNO = 2023;

// Soglie di "buio" (nW/cm2/sr) e di "verde" (% di bosco o di prati).
const SOGLIA_LUCE = 0.5;
const SOGLIA_VERDE = 50;

const MAX_RISULTATI = 10;

// Cella H3 (livello 5) e i suoi sei vicini (h3.grid_ring).
const CELLE = [
  "8544ca03fffffff",
  "8544ca07fffffff",
  "8544ca0bfffffff",
  "8544ca0ffffffff",
  "8544ca13fffffff",
  "8544ca17fffffff",
  "8544ca1bfffffff",
];

const filtro = {
  tipo: "controllo",
  cella_h3: { $in: CELLE },
  anni: { $elemMatch: { anno: ANNO, luce_nw_cm2_sr: { $lte: SOGLIA_LUCE } } },
  $or: [
    { "copertura.gruppi.bosco": { $gte: SOGLIA_VERDE } },
    { "copertura.gruppi.prati": { $gte: SOGLIA_VERDE } },
  ],
};

const totaleControlli = lucciole.pixel.countDocuments({
  tipo: "controllo",
  cella_h3: { $in: CELLE },
});
const trovati = lucciole.pixel.countDocuments(filtro);
print(
  "Anno:",
  ANNO,
  "- luce <=",
  SOGLIA_LUCE,
  "- bosco o prati >=",
  SOGLIA_VERDE,
  "%"
);
print(
  "Pixel di controllo nelle sette celle:",
  totaleControlli,
  "- bui e verdi:",
  trovati
);

const risultati = lucciole.pixel
  .find(filtro, {
    cella_h3: 1,
    "copertura.gruppi": 1,
    anni: { $elemMatch: { anno: ANNO } },
  })
  .sort({ "copertura.gruppi.bosco": -1, _id: 1 })
  .limit(MAX_RISULTATI)
  .toArray();

print("Primi " + risultati.length + " (i più verdi):");
risultati.forEach((p) => printjson(p));
