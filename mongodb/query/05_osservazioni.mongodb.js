// =====================================================================================
// Query sulla collezione `osservazioni` (database `lucciole`)
// Un documento = un record di lucciola: presenza GBIF o rilievo Firefly Watch (fonti con campi diversi nella
// stessa collezione). Caricata da scripts/33_mongo_osservazioni.py dopo la pulizia (scripts/11, decisioni D13-D16).
//
// Esecuzione: VS Code ("MongoDB for VS Code", pulsante Play), oppure
//   mongosh mongodb/query/05_osservazioni.mongodb.js
// "Risultato" = quanto ottenuto sul PC il 04/11/2026 (O4 e O5 dopo la correzione della lettura di Firefly Watch).
// =====================================================================================

db = db.getSiblingDB("lucciole");

// Stampa un elenco di documenti come tabella di testo.
function tabella(righe, colonne) {
  const larghezze = colonne.map(c => Math.max(c.length, ...righe.map(r => String(r[c] ?? "").length)));
  const riga = valori => valori.map((v, i) => String(v ?? "").padEnd(larghezze[i])).join("  ");
  print(riga(colonne));
  print(larghezze.map(l => "-".repeat(l)).join("  "));
  righe.forEach(r => print(riga(colonne.map(c => r[c]))));
  print("");
}
const tre = x => (x == null ? null : Math.round(1000 * x) / 1000);
const PERIODO_A = { $gte: 2012, $lte: 2023 };

// -------------------------------------------------------------------------------------
// O1. Quanti record per fonte e area, e quanti sono usabili nelle celle (controllo dopo il caricamento)
// Concetti: $group su chiave composta, somme condizionate ($cond) su campi booleani annidati ("uso.*").
// Risultato: identico al report della pulizia. GBIF Europa 45.958 presenze nel 2012-2023, 45.260 usabili nelle
//            celle, 32.737 eventi, 45.894 righe per M2; GBIF USA 21.571, 19.386, 17.457, 21.461; Firefly Watch
//            29.722 rilievi con esito (27.666 prima della correzione: i conteggi "None" letti come celle vuote).
// -------------------------------------------------------------------------------------
print("O1. Record 2012-2023 nel perimetro, per fonte e area");
tabella(db.osservazioni.aggregate([
  { $match: { nel_perimetro: true, anno: PERIODO_A, posizione: { $exists: true }, presente: { $exists: true } } },
  { $match: { $or: [ { tipo: "rilievo" }, { presente: true } ] } },
  { $group: { _id: { fonte: "$fonte", area: "$area" },
              record: { $sum: 1 },
              risoluzione_5: { $sum: { $cond: ["$uso.risoluzione_5", 1, 0] } },
              eventi: { $sum: { $cond: [ { $and: ["$uso.risoluzione_5", "$uso.evento"] }, 1, 0 ] } },
              righe_m2: { $sum: { $cond: ["$uso.m2", 1, 0] } } } },
  { $sort: { "_id.fonte": 1, "_id.area": 1 } }
]).toArray().map(r => ({ fonte: r._id.fonte, area: r._id.area, record: r.record, risoluzione_5: r.risoluzione_5,
                         eventi: r.eventi, righe_m2: r.righe_m2 })),
  ["fonte", "area", "record", "risoluzione_5", "eventi", "righe_m2"]);

// -------------------------------------------------------------------------------------
// O2. Quanto pesano i doppioni, per paese europeo (2012-2023)
// Perche': la Svizzera pubblica gli stessi dati in due dataset (decisione D14).
// Concetti: $exists su un sotto-documento facoltativo, $group, campo calcolato con $divide, $sort, $limit.
// Risultato: Svizzera 6.341 righe in eccesso su 8.752 (72,5%): la doppia pubblicazione di InfoSpecies.
//            Poi Regno Unito 20,4%, Francia 19,7%, Spagna 17,3%; altrove tra il 5% e il 23%.
// -------------------------------------------------------------------------------------
print("O2. Righe in eccesso per doppioni, Europa 2012-2023 (primi 10 paesi)");
tabella(db.osservazioni.aggregate([
  { $match: { area: "Europa", fonte: "GBIF", anno: PERIODO_A, "uso.risoluzione_5": true, presente: true } },
  { $group: { _id: "$paese", righe: { $sum: 1 },
              in_eccesso: { $sum: { $cond: [ { $eq: ["$uso.evento", false] }, 1, 0 ] } } } },
  { $set: { quota: { $divide: ["$in_eccesso", "$righe"] } } },
  { $sort: { in_eccesso: -1 } }, { $limit: 10 }
]).toArray().map(r => ({ paese: r._id, righe: r.righe, in_eccesso: r.in_eccesso, quota: tre(r.quota) })),
  ["paese", "righe", "in_eccesso", "quota"]);

// -------------------------------------------------------------------------------------
// O3. Le specie piu' osservate per area (eventi 2012-2023)
// Concetti: $facet (due classifiche dalla stessa pipeline), campo di un sotto-documento presente solo per GBIF.
// Risultato: Europa dominata da Lampyris noctiluca (23.865 eventi), poi Nyctophila reichii (2.402), Lamprohiza
//            splendidula (2.013), Phosphaenus hemipterus (1.329). USA: Photinus pyralis (5.097), Photinus
//            corruscus (4.655), Lucidota atra (3.618). Cautela: Lucidota atra e Photinus corruscus sono specie
//            diurne, che non usano la luce per comunicare (questione aperta 12).
// -------------------------------------------------------------------------------------
print("O3. Specie piu' osservate, eventi 2012-2023");
const classifica = area => [
  { $match: { area: area } },
  { $group: { _id: "$gbif.specie", eventi: { $sum: 1 } } },
  { $sort: { eventi: -1 } }, { $limit: 8 }
];
const o3 = db.osservazioni.aggregate([
  { $match: { fonte: "GBIF", anno: PERIODO_A, presente: true, "uso.risoluzione_5": true, "uso.evento": true,
              "gbif.specie": { $exists: true } } },
  { $facet: { Europa: classifica("Europa"), USA: classifica("USA") } }
]).toArray()[0];
["Europa", "USA"].forEach(a => {
  print(a); tabella(o3[a].map(r => ({ specie: r._id, eventi: r.eventi })), ["specie", "eventi"]);
});

// -------------------------------------------------------------------------------------
// O4. Firefly Watch: i rilievi con luce artificiale trovano meno lucciole? (2018-2023)
// Il protocollo 2018-2023 chiede se c'e' una luce artificiale visibile dal punto del rilievo.
// Concetti: query sui soli documenti "rilievo" (campi propri della fonte), media di un booleano con $cond.
// Cautela: e' un confronto descrittivo; giardino, habitat, data e meteo non sono controllati.
// Risultato: lucciole nel 79-83% dei rilievi in ogni categoria (nessuna luce 82,2%, luce dentro l'habitat 78,6%):
//            a questo livello nessun effetto evidente. La prima esecuzione mostrava il 92-95% e non aveva la
//            categoria "None": pandas leggeva la risposta "None" come cella vuota, anche nei conteggi, e 2.057
//            rilievi senza lucciole risultavano "presenza non nota" (diario, 04/11/2026).
// -------------------------------------------------------------------------------------
print("O4. Firefly Watch 2018-2023: quota di rilievi con lucciole, per luce artificiale");
tabella(db.osservazioni.aggregate([
  { $match: { tipo: "rilievo", "rilievo.protocollo": "FFW 2018-2023", nel_perimetro: true,
              presente: { $exists: true }, "rilievo.luce_artificiale": { $exists: true } } },
  { $group: { _id: "$rilievo.luce_artificiale", rilievi: { $sum: 1 },
              con_lucciole: { $sum: { $cond: ["$presente", 1, 0] } } } },
  { $match: { rilievi: { $gte: 100 } } },
  { $set: { quota: { $divide: ["$con_lucciole", "$rilievi"] } } },
  { $sort: { quota: -1 } }
]).toArray().map(r => ({ luce: r._id, rilievi: r.rilievi, con_lucciole: r.con_lucciole, quota: tre(r.quota) })),
  ["luce", "rilievi", "con_lucciole", "quota"]);

// -------------------------------------------------------------------------------------
// O5. Collegamento tra collezioni nello spazio: lucciole entro 10 km da una stazione delle acque
// Concetti: $geoNear (deve essere il primo stadio e usa l'indice 2dsphere su `posizione`), riferimento a un
//           documento di un'altra collezione letto prima (join lato applicazione), distanza calcolata, $group.
// Stazione: Zurigo (WB:CHNTG35), quella europea con piu' lucciole entro 10 km. La prima versione usava Bologna
//           (WB:IT08BOH3-00): nessuna lucciola entro 10 km, un risultato vuoto ma corretto.
// Risultato: 316 eventi: Lampyris noctiluca 182, Phosphaenus hemipterus 78, Luciola italica 33, Lamprohiza
//            splendidula 23, a circa 5 km in media dalla stazione.
// -------------------------------------------------------------------------------------
print("O5. Lucciole (eventi 2012-2023) entro 10 km dalla stazione di Zurigo, per specie");
const stazione = db.stazioni.findOne({ _id: "WB:CHNTG35" }, { nome: 1, posizione: 1 });
if (stazione && stazione.posizione) {
  tabella(db.osservazioni.aggregate([
    { $geoNear: { near: stazione.posizione, distanceField: "distanza_m", maxDistance: 10000, spherical: true,
                  query: { anno: PERIODO_A, presente: true, "uso.evento": true, "uso.risoluzione_5": true } } },
    { $group: { _id: "$gbif.specie", eventi: { $sum: 1 }, km_medi: { $avg: "$distanza_m" } } },
    { $sort: { eventi: -1 } }
  ]).toArray().map(r => ({ specie: r._id ?? "(non a specie)", eventi: r.eventi,
                           km_medi: Math.round(r.km_medi / 100) / 10 })), ["specie", "eventi", "km_medi"]);
} else { print("stazione non trovata: caricare prima scripts/31_mongo_stazioni.py\n"); }

// -------------------------------------------------------------------------------------
// O6. Piano di esecuzione di O5: MongoDB usa l'indice 2dsphere?
// Risultato: stadio GEO_NEAR_2DSPHERE sull'indice posizione_2dsphere (nessuna lettura completa della collezione).
// -------------------------------------------------------------------------------------
print("O6. Piano di esecuzione della ricerca geografica");
if (stazione && stazione.posizione) {
  const piano = db.osservazioni.find({ posizione: { $nearSphere: { $geometry: stazione.posizione, $maxDistance: 10000 } } })
                  .explain("queryPlanner").queryPlanner.winningPlan;
  printjson(piano);
}
