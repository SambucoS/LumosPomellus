// Output completo di stats() per ogni collezione del database `lucciole`, chiesto dalla consegna
// insieme agli explain(). Si usa $collStats, che e' cio' che db.collezione.stats() esegue internamente.
//
// Uso, dalla cartella principale del repository, con MongoDB acceso:
//   mongosh lucciole --quiet --file homework1/explain/stats.js
//
// Scrive homework1/explain/stats/<collezione>.json (output completo) e
// homework1/explain/stats/riepilogo.txt (documenti, dimensioni e indici, una riga per collezione).

const fs = require("fs");
const CARTELLA = "homework1/explain/stats";
const COLLEZIONI = ["sostanze", "soglie_comuni", "stazioni", "misure_annuali", "osservazioni",
                    "pixel", "sforzo_insetti", "zone_turistiche", "regioni_turismo"];
const MB = 1024 * 1024;

fs.mkdirSync(CARTELLA, { recursive: true });
const righe = [
  "Database: " + db.getName() + "  (" + new Date().toISOString().slice(0, 10) + ")",
  "collezione        documenti  dim. media (B)  dati (MB)  su disco (MB)  indici  indici (MB)",
];

for (const nome of COLLEZIONI) {
  const s = db[nome].aggregate([{ $collStats: { storageStats: { scale: 1 }, count: {} } }]).toArray()[0];
  fs.writeFileSync(`${CARTELLA}/${nome}.json`, EJSON.stringify(s, null, 2, { relaxed: true }) + "\n");
  const st = s.storageStats;
  righe.push(
    nome.padEnd(17) +
    String(st.count).padStart(10) +
    String(st.avgObjSize ?? 0).padStart(16) +
    (st.size / MB).toFixed(1).padStart(11) +
    (st.storageSize / MB).toFixed(1).padStart(15) +
    String(st.nindexes).padStart(8) +
    (st.totalIndexSize / MB).toFixed(1).padStart(13)
  );
}

fs.writeFileSync(`${CARTELLA}/riepilogo.txt`, righe.join("\n") + "\n");
print(righe.join("\n"));
print(`\nScritti ${COLLEZIONI.length} file JSON e riepilogo.txt in ${CARTELLA}/`);
