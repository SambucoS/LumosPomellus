// =====================================================================================
// Confronti sulle acque: Europa e USA a parita' di condizioni (database `lucciole`)
// Collezioni lette: misure_annuali, sostanze, soglie_comuni. Collezione scritta: sostanze_confrontabili.
//
//   M0. Quali sostanze si possono confrontare? Selezione con un criterio che NON guarda le frequenze di
//       rilevamento (altrimenti il confronto sarebbe falsato da un effetto di selezione), salvata come
//       collezione materializzata con data e criterio.
//   M7. Frequenze di rilevamento confrontate per categoria d'acqua (fiumi con fiumi, falde con falde)
//   M7b. Lo stesso confronto sopra una soglia comune di rilevamento, uguale per Europa e USA (sensibilita' dei
//        laboratori, decisione D8)
//   M8. Superamenti della soglia di media annua, contati solo dove il laboratorio puo' giudicarli
//   M9. Tendenze 2012-2017 -> 2018-2023 sulle STESSE stazioni
//   Ogni query da' un riepilogo per classe di sostanza e il dettaglio degli insetticidi.
//
// Esecuzione:
//   - VS Code, estensione "MongoDB for VS Code": aprire il file (e' un "playground") e premere Play;
//   - terminale:  mongosh mongodb/query/04_confronti_acque.mongodb.js
//   - Compass: copiare nella shell la parte iniziale (costanti e M0), poi un blocco alla volta.
// "Risultato" = quanto ottenuto sul PC il 04/11/2026 dopo le decisioni D6 (rilevata = valore strettamente sopra
// il limite), D7 (limiti <= 0 = non dichiarati) e D8 (soglia comune, per M7b). M7 e M9 non cambiano con D7. La prima esecuzione, prima di D6, aveva fatto scoprire il problema: aldrin "rilevato" nel 4% delle falde
// europee e un calo uniforme di tutte le classi in Europa in M9 (vedi docs/diario_mongodb.md).
// =====================================================================================

db = db.getSiblingDB("lucciole");

const MIN_CAMPIONI = 1000;                 // per area, 2012-2023, perche' una sostanza sia confrontabile
const CATEGORIE = ["RW", "LW", "GW"];
const NOME_CATEGORIA = { RW: "fiumi", LW: "laghi", GW: "falde" };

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

// -------------------------------------------------------------------------------------
// M0. Selezione delle sostanze confrontabili, materializzata nella collezione `sostanze_confrontabili`.
// Criterio: sostanza dell'elenco EEA con almeno MIN_CAMPIONI campioni in Europa E negli USA (2012-2023,
//           stazioni nel perimetro). Non guarda quante volte la sostanza e' stata trovata.
// Concetti: $group con somme condizionate per area, $lookup verso `sostanze`, variabile di sistema $$NOW,
//           $out (sostituisce per intero la collezione di destinazione: e' una "vista materializzata").
// Risultato: 156 sostanze (59 insetticidi, 55 erbicidi, 29 fungicidi, 12 metaboliti, 1 nematicida), 95 con soglia
//            di media annua.
// -------------------------------------------------------------------------------------
print("M0. Selezione delle sostanze confrontabili");
db.misure_annuali.aggregate([
  { $match: { nel_perimetro: true, anno: { $gte: 2012, $lte: 2023 } } },
  { $unwind: "$sostanze" },
  { $match: { "sostanze.id": { $exists: true } } },
  { $group: { _id: "$sostanze.id",
              campioni_europa: { $sum: { $cond: [ { $eq: ["$area", "Europa"] }, "$sostanze.n", 0 ] } },
              campioni_usa:    { $sum: { $cond: [ { $eq: ["$area", "USA"] }, "$sostanze.n", 0 ] } },
              stazioni_anno_europa: { $sum: { $cond: [ { $eq: ["$area", "Europa"] }, 1, 0 ] } },
              stazioni_anno_usa:    { $sum: { $cond: [ { $eq: ["$area", "USA"] }, 1, 0 ] } } } },
  { $match: { campioni_europa: { $gte: MIN_CAMPIONI }, campioni_usa: { $gte: MIN_CAMPIONI } } },
  { $lookup: { from: "sostanze", localField: "_id", foreignField: "_id", as: "s" } },
  { $set: { s: { $first: "$s" } } },
  { $project: { nome: "$s.nome", classe: "$s.classe", insetticida: "$s.insetticida",
                aa_eqs_ug_l: "$s.eqs.media_annua_ug_l",
                campioni_europa: 1, campioni_usa: 1, stazioni_anno_europa: 1, stazioni_anno_usa: 1,
                criterio: { $literal: `almeno ${MIN_CAMPIONI} campioni in Europa e negli USA, 2012-2023, stazioni nel perimetro` },
                data_selezione: "$$NOW" } },
  { $out: "sostanze_confrontabili" }
], { allowDiskUse: true }).toArray();      // toArray() forza l'esecuzione: $out non restituisce documenti

const SEL = db.sostanze_confrontabili.find().toArray();
const IDS = SEL.map(s => s._id);
const IDS_SOGLIA = SEL.filter(s => s.aa_eqs_ug_l != null).map(s => s._id);
const conta = {};
SEL.forEach(s => { conta[s.classe] = (conta[s.classe] || 0) + 1; });
print(`Sostanze confrontabili: ${SEL.length} (con soglia AA-EQS: ${IDS_SOGLIA.length})`);
printjson(conta);
print("");

// Parte comune a M7 e M9: misure delle sostanze confrontabili, nel perimetro, per categoria d'acqua.
const misure_confrontabili = (da, a) => [
  { $match: { nel_perimetro: true, anno: { $gte: da, $lte: a },
              categoria_acqua: { $in: CATEGORIE }, "sostanze.id": { $in: IDS } } },
  { $unwind: "$sostanze" },
  { $match: { "sostanze.id": { $in: IDS } } }
];
// Parte comune finale: classe e nome dalla selezione (pochi documenti: $lookup economico).
const con_classe = [
  { $lookup: { from: "sostanze_confrontabili", localField: "_id.sostanza", foreignField: "_id", as: "s" } },
  { $set: { classe: { $first: "$s.classe" }, nome: { $first: "$s.nome" } } },
  { $unset: "s" }
];

// -------------------------------------------------------------------------------------
// M7. A parita' di categoria d'acqua, le frequenze di rilevamento USA ed Europa sono diverse?  (2018-2023)
//     Per ogni sostanza e categoria con almeno 200 campioni in entrambe le aree si confrontano le due
//     frequenze; il riepilogo per classe conta in quante sostanze e' piu' alta l'una o l'altra area
//     (confronto appaiato, non influenzato dal fatto che alcune sostanze sono misurate molto piu' di altre)
//     e riporta la frequenza mediana.
// Concetti: $group in due passaggi (prima per area, poi affiancando le due aree), $lookup sul risultato
//           piccolo, $facet (due uscite dalla stessa pipeline), accumulatore $median.
// Risultato: nei fiumi la frequenza e' piu' alta negli USA per 36 insetticidi su 56 (erbicidi 33 su 54); nelle
//            falde e' piu' alta in Europa (insetticidi 28 su 47, erbicidi 34 su 51). Neonicotinoidi molto piu'
//            frequenti negli USA: imidacloprid nei fiumi 30,0% contro 10,8%, in falda 12,7% contro 1,2%;
//            clothianidin in falda 39,6% contro 0,5%; tiametoxam in falda 19,9% contro 0,2%. Gli insetticidi
//            storici sono quasi a zero in entrambe le aree, tranne gli HCH (lindano 20,9% nei laghi europei):
//            sono quasi tutti dei Paesi Bassi, che hanno limiti cento volte piu' bassi degli altri paesi (vedi M7b).
// -------------------------------------------------------------------------------------
print("M7. Frequenza di rilevamento per categoria d'acqua, Europa e USA, 2018-2023");
const m7 = db.misure_annuali.aggregate([
  ...misure_confrontabili(2018, 2023),
  { $group: { _id: { sostanza: "$sostanze.id", categoria: "$categoria_acqua" },
              n_eu: { $sum: { $cond: [ { $eq: ["$area", "Europa"] }, "$sostanze.n", 0 ] } },
              r_eu: { $sum: { $cond: [ { $eq: ["$area", "Europa"] }, "$sostanze.rilevate", 0 ] } },
              n_us: { $sum: { $cond: [ { $eq: ["$area", "USA"] }, "$sostanze.n", 0 ] } },
              r_us: { $sum: { $cond: [ { $eq: ["$area", "USA"] }, "$sostanze.rilevate", 0 ] } } } },
  { $match: { n_eu: { $gte: 200 }, n_us: { $gte: 200 } } },
  { $set: { f_eu: { $divide: ["$r_eu", "$n_eu"] }, f_us: { $divide: ["$r_us", "$n_us"] } } },
  ...con_classe,
  { $facet: {
      per_classe: [
        { $group: { _id: { classe: "$classe", categoria: "$_id.categoria" },
                    sostanze: { $sum: 1 },
                    piu_alta_usa: { $sum: { $cond: [ { $gt: ["$f_us", "$f_eu"] }, 1, 0 ] } },
                    piu_alta_europa: { $sum: { $cond: [ { $gt: ["$f_eu", "$f_us"] }, 1, 0 ] } },
                    freq_mediana_europa: { $median: { input: "$f_eu", method: "approximate" } },
                    freq_mediana_usa: { $median: { input: "$f_us", method: "approximate" } } } },
        { $sort: { "_id.classe": 1, "_id.categoria": 1 } } ],
      insetticidi: [
        { $match: { classe: "insetticida" } },
        { $sort: { nome: 1, "_id.categoria": 1 } } ] } }
], { allowDiskUse: true }).toArray()[0];
tabella(m7.per_classe.map(r => ({ classe: r._id.classe, categoria: NOME_CATEGORIA[r._id.categoria],
  sostanze: r.sostanze, piu_alta_usa: r.piu_alta_usa, piu_alta_europa: r.piu_alta_europa,
  mediana_europa: tre(r.freq_mediana_europa), mediana_usa: tre(r.freq_mediana_usa) })),
  ["classe", "categoria", "sostanze", "piu_alta_usa", "piu_alta_europa", "mediana_europa", "mediana_usa"]);
print("M7. Dettaglio insetticidi");
tabella(m7.insetticidi.map(r => ({ insetticida: r.nome, categoria: NOME_CATEGORIA[r._id.categoria],
  campioni_europa: r.n_eu, freq_europa: tre(r.f_eu), campioni_usa: r.n_us, freq_usa: tre(r.f_us) })),
  ["insetticida", "categoria", "campioni_europa", "freq_europa", "campioni_usa", "freq_usa"]);

// -------------------------------------------------------------------------------------
// M7b. Come M7, ma sopra una SOGLIA COMUNE di rilevamento per sostanza, uguale nelle due aree  (2018-2023)
// Perche': la frequenza di rilevamento dipende dalla sensibilita' del laboratorio. I Paesi Bassi misurano il
//          lindano con un limite mediano di 0,00008 ug/L (Francia 0,001, Italia 0,006): trovano tracce ovunque, e
//          da soli portavano il lindano al 20,9% nei laghi europei. La soglia comune (collezione `soglie_comuni`,
//          scritta dallo script 32) e' il piu' alto dei due limiti mediani, Europa e USA. Si contano solo i campioni
//          con limite non superiore alla soglia (n_sc) e, tra questi, quelli quantificati sopra la soglia
//          (rilevate_sc). E' un'analisi di sensibilita': una conclusione di M7 e' solida se M7b ha lo stesso segno.
// Concetti: stessa pipeline di M7 su campi diversi (riuso degli stadi comuni), $lookup verso una collezione di
//           riferimento scritta da un altro processo (`soglie_comuni`).
// Risultato: con la soglia comune le conclusioni di M7 si dividono in tre gruppi.
//            - Solide (stesso segno, divario piu' ampio): nei fiumi frequenza piu' alta negli USA per 33 insetticidi
//              su 55, 39 erbicidi su 54 e tutti i 12 metaboliti; neonicotinoidi molto piu' frequenti negli USA in ogni
//              categoria (imidacloprid nei fiumi 30,3% contro 7,4%, in falda 12,9% contro 0,7%; clothianidin in falda
//              60,5% contro 0,1%; tiametoxam in falda 31,8% contro 0,1%).
//            - Deboli: nelle falde resta piu' alta in Europa (insetticidi 22 su 47, erbicidi 27 su 49), ma quasi solo
//              per differenze di pochi millesimi, con mediane a 0 in entrambe le aree.
//            - Non solide: nei laghi l'Europa era piu' alta per 22 insetticidi su 37, ora per 6 (USA 8). Era la
//              sensibilita' dei laboratori: HCH dal 12,6-20,9% allo 0-0,1%, diazinon dal 9,9% allo 0,6%,
//              imidacloprid dal 16,6% al 2,8%.
// -------------------------------------------------------------------------------------
print("M7b. Frequenza di rilevamento sopra la soglia comune, per categoria d'acqua, Europa e USA, 2018-2023");
const m7b = db.misure_annuali.aggregate([
  ...misure_confrontabili(2018, 2023),
  { $match: { "sostanze.n_sc": { $exists: true } } },
  { $group: { _id: { sostanza: "$sostanze.id", categoria: "$categoria_acqua" },
              n_eu: { $sum: { $cond: [ { $eq: ["$area", "Europa"] }, "$sostanze.n_sc", 0 ] } },
              r_eu: { $sum: { $cond: [ { $eq: ["$area", "Europa"] }, "$sostanze.rilevate_sc", 0 ] } },
              n_us: { $sum: { $cond: [ { $eq: ["$area", "USA"] }, "$sostanze.n_sc", 0 ] } },
              r_us: { $sum: { $cond: [ { $eq: ["$area", "USA"] }, "$sostanze.rilevate_sc", 0 ] } } } },
  { $match: { n_eu: { $gte: 200 }, n_us: { $gte: 200 } } },
  { $set: { f_eu: { $divide: ["$r_eu", "$n_eu"] }, f_us: { $divide: ["$r_us", "$n_us"] } } },
  ...con_classe,
  { $lookup: { from: "soglie_comuni", localField: "_id.sostanza", foreignField: "_id", as: "sc" } },
  { $set: { soglia: { $first: "$sc.soglia_ug_l" } } },
  { $unset: "sc" },
  { $facet: {
      per_classe: [
        { $group: { _id: { classe: "$classe", categoria: "$_id.categoria" },
                    sostanze: { $sum: 1 },
                    piu_alta_usa: { $sum: { $cond: [ { $gt: ["$f_us", "$f_eu"] }, 1, 0 ] } },
                    piu_alta_europa: { $sum: { $cond: [ { $gt: ["$f_eu", "$f_us"] }, 1, 0 ] } },
                    freq_mediana_europa: { $median: { input: "$f_eu", method: "approximate" } },
                    freq_mediana_usa: { $median: { input: "$f_us", method: "approximate" } } } },
        { $sort: { "_id.classe": 1, "_id.categoria": 1 } } ],
      insetticidi: [
        { $match: { classe: "insetticida" } },
        { $sort: { nome: 1, "_id.categoria": 1 } } ] } }
], { allowDiskUse: true }).toArray()[0];
tabella(m7b.per_classe.map(r => ({ classe: r._id.classe, categoria: NOME_CATEGORIA[r._id.categoria],
  sostanze: r.sostanze, piu_alta_usa: r.piu_alta_usa, piu_alta_europa: r.piu_alta_europa,
  mediana_europa: tre(r.freq_mediana_europa), mediana_usa: tre(r.freq_mediana_usa) })),
  ["classe", "categoria", "sostanze", "piu_alta_usa", "piu_alta_europa", "mediana_europa", "mediana_usa"]);
print("M7b. Dettaglio insetticidi");
tabella(m7b.insetticidi.map(r => ({ insetticida: r.nome, categoria: NOME_CATEGORIA[r._id.categoria],
  soglia_ug_l: r.soglia == null ? null : Number(r.soglia.toPrecision(3)), campioni_europa: r.n_eu, freq_europa: tre(r.f_eu), campioni_usa: r.n_us,
  freq_usa: tre(r.f_us) })),
  ["insetticida", "categoria", "soglia_ug_l", "campioni_europa", "freq_europa", "campioni_usa", "freq_usa"]);

// -------------------------------------------------------------------------------------
// M8. Dove il laboratorio PUO' giudicarlo (limite di quantificazione mediano <= soglia AA-EQS),
//     quante stazioni-anno superano la soglia di media annua?  (2012-2023)
// Perche': se il limite del laboratorio e' sopra la soglia, qualunque valore misurato la supera per forza,
//          e un non rilevamento non dice se la soglia e' rispettata.
// Concetti: la soglia cambia da sostanza a sostanza. Invece di fare un $lookup per ognuno dei milioni di
//           elementi dell'array, prima si COMPRIMONO le righe raggruppando per (sostanza, area, limite, esito)
//           e solo dopo si fa il $lookup della soglia sui pochi gruppi rimasti: stesso risultato, molto meno lavoro.
//           $ifNull dentro $cond: un limite mancante non conta come "basso".
// Risultato: giudicabili il 54% delle stazioni-anno di insetticidi in Europa e il 37% negli USA; tra queste, sopra
//            soglia lo 0,2% in Europa e l'1,7% negli USA. Imidacloprid 28,5% negli USA contro 4,3% in Europa;
//            clothianidin 11,2% contro 0,8%; tiametoxam 7,6% contro 1,3%. (Prima di D7: Europa 0,3%, imidacloprid
//            4,7%, tiametoxam 1,7%: i limiti a 0 rendevano "giudicabili" stazioni-anno che non lo erano.) Per deltametrina, mevinfos,
//            azinfos-etile e fention nessuna stazione-anno e' giudicabile: nessun laboratorio arriva alla soglia.
// -------------------------------------------------------------------------------------
print("M8. Superamenti della soglia di media annua dove il laboratorio puo' giudicarli, 2012-2023");
const giudicabile = { $lte: [ { $ifNull: ["$_id.loq", 1e9] }, "$soglia" ] };
const m8 = db.misure_annuali.aggregate([
  { $match: { nel_perimetro: true, anno: { $gte: 2012, $lte: 2023 }, "sostanze.id": { $in: IDS_SOGLIA } } },
  { $unwind: "$sostanze" },
  { $match: { "sostanze.id": { $in: IDS_SOGLIA } } },
  { $group: { _id: { sostanza: "$sostanze.id", area: "$area", loq: "$sostanze.loq_mediano_ug_l",
                     sopra: { $ifNull: ["$sostanze.supera_eqs_media", false] } },
              n: { $sum: 1 } } },
  { $lookup: { from: "sostanze_confrontabili", localField: "_id.sostanza", foreignField: "_id", as: "s" } },
  { $set: { soglia: { $first: "$s.aa_eqs_ug_l" }, classe: { $first: "$s.classe" }, nome: { $first: "$s.nome" } } },
  { $group: { _id: { sostanza: "$_id.sostanza", area: "$_id.area" },
              classe: { $first: "$classe" }, nome: { $first: "$nome" }, soglia: { $first: "$soglia" },
              stazioni_anno: { $sum: "$n" },
              giudicabili: { $sum: { $cond: [giudicabile, "$n", 0] } },
              sopra: { $sum: { $cond: [ { $and: [giudicabile, "$_id.sopra"] }, "$n", 0 ] } } } },
  { $facet: {
      per_classe: [
        { $group: { _id: { classe: "$classe", area: "$_id.area" },
                    sostanze: { $sum: 1 }, stazioni_anno: { $sum: "$stazioni_anno" },
                    giudicabili: { $sum: "$giudicabili" }, sopra: { $sum: "$sopra" } } },
        { $sort: { "_id.classe": 1, "_id.area": 1 } } ],
      insetticidi: [
        { $match: { classe: "insetticida" } },
        { $sort: { nome: 1, "_id.area": 1 } } ] } }
], { allowDiskUse: true }).toArray()[0];
tabella(m8.per_classe.map(r => ({ classe: r._id.classe, area: r._id.area, sostanze: r.sostanze,
  stazioni_anno: r.stazioni_anno, quota_giudicabili: tre(r.giudicabili / r.stazioni_anno),
  sopra_soglia: r.sopra, quota_sopra_tra_giudicabili: r.giudicabili ? tre(r.sopra / r.giudicabili) : null })),
  ["classe", "area", "sostanze", "stazioni_anno", "quota_giudicabili", "sopra_soglia", "quota_sopra_tra_giudicabili"]);
print("M8. Dettaglio insetticidi");
tabella(m8.insetticidi.map(r => ({ insetticida: r.nome, soglia_ug_l: r.soglia, area: r._id.area,
  stazioni_anno: r.stazioni_anno, giudicabili: r.giudicabili, sopra_soglia: r.sopra,
  quota_sopra: r.giudicabili ? tre(r.sopra / r.giudicabili) : null })),
  ["insetticida", "soglia_ug_l", "area", "stazioni_anno", "giudicabili", "sopra_soglia", "quota_sopra"]);

// -------------------------------------------------------------------------------------
// M9. Sulle STESSE stazioni, la frequenza di rilevamento e' cambiata tra 2012-2017 e 2018-2023?
//     Stazioni con almeno 3 campioni della sostanza in ciascun periodo.
// Concetti: $group in tre passaggi (stazione-sostanza-periodo; stazione-sostanza con $push; sostanza-area),
//           $size per tenere solo chi e' misurato in entrambi i periodi, $filter + $first per estrarre i due
//           periodi, conteggi delle stazioni in aumento e in calo, $facet.
// Perche': il numero di stazioni cambia molto negli anni; confrontare le stesse stazioni elimina l'effetto
//          "si e' cominciato a misurare altrove". Cautela: se i laboratori diventano piu' sensibili, la
//          frequenza puo' salire anche a contaminazione costante.
// Risultato: Europa stabile per erbicidi (3,8% -> 3,6%) e fungicidi (2,7% -> 2,7%), insetticidi in calo (1,1% ->
//            0,6%); USA in leggero aumento (erbicidi 11,2% -> 12,5%, insetticidi 2,1% -> 2,8%). Neonicotinoidi in
//            direzioni opposte: USA imidacloprid 22,2% -> 25,3%, clothianidin 9,6% -> 17,1%, tiametoxam 10,9% ->
//            16,1%; Europa imidacloprid 11,1% -> 7,8%, tiametoxam 2,7% -> 1,6% (divieto UE all'aperto dal 2018).
//            Prima di D6 l'Europa sembrava calare per tutte le classi (insetticidi 7,3% -> 2,1%): era l'effetto
//            dei non rilevati scritti con il valore del limite, piu' frequenti nel 2012-2017.
// -------------------------------------------------------------------------------------
print("M9. Frequenza di rilevamento 2012-2017 e 2018-2023 sulle stesse stazioni");
const m9 = db.misure_annuali.aggregate([
  ...misure_confrontabili(2012, 2023),
  { $group: { _id: { stazione: "$stazione_id", sostanza: "$sostanze.id",
                     periodo: { $cond: [ { $lte: ["$anno", 2017] }, "P1", "P2" ] } },
              area: { $first: "$area" }, n: { $sum: "$sostanze.n" }, ril: { $sum: "$sostanze.rilevate" } } },
  { $match: { n: { $gte: 3 } } },
  { $group: { _id: { stazione: "$_id.stazione", sostanza: "$_id.sostanza" }, area: { $first: "$area" },
              periodi: { $push: { p: "$_id.periodo", n: "$n", ril: "$ril" } } } },
  { $match: { periodi: { $size: 2 } } },
  { $project: { area: 1,
                p1: { $first: { $filter: { input: "$periodi", cond: { $eq: ["$$this.p", "P1"] } } } },
                p2: { $first: { $filter: { input: "$periodi", cond: { $eq: ["$$this.p", "P2"] } } } } } },
  { $set: { f1: { $divide: ["$p1.ril", "$p1.n"] }, f2: { $divide: ["$p2.ril", "$p2.n"] } } },
  { $group: { _id: { sostanza: "$_id.sostanza", area: "$area" },
              stazioni: { $sum: 1 },
              n1: { $sum: "$p1.n" }, r1: { $sum: "$p1.ril" }, n2: { $sum: "$p2.n" }, r2: { $sum: "$p2.ril" },
              in_aumento: { $sum: { $cond: [ { $gt: ["$f2", "$f1"] }, 1, 0 ] } },
              in_calo: { $sum: { $cond: [ { $lt: ["$f2", "$f1"] }, 1, 0 ] } } } },
  ...con_classe,
  { $facet: {
      per_classe: [
        { $group: { _id: { classe: "$classe", area: "$_id.area" },
                    sostanze: { $sum: 1 }, coppie_stazione_sostanza: { $sum: "$stazioni" },
                    n1: { $sum: "$n1" }, r1: { $sum: "$r1" }, n2: { $sum: "$n2" }, r2: { $sum: "$r2" },
                    in_aumento: { $sum: "$in_aumento" }, in_calo: { $sum: "$in_calo" } } },
        { $sort: { "_id.classe": 1, "_id.area": 1 } } ],
      insetticidi: [
        { $match: { classe: "insetticida", stazioni: { $gte: 20 } } },
        { $sort: { nome: 1, "_id.area": 1 } } ] } }
], { allowDiskUse: true }).toArray()[0];
const righe9 = r => ({ freq_2012_2017: tre(r.r1 / r.n1), freq_2018_2023: tre(r.r2 / r.n2),
                       in_aumento: r.in_aumento, in_calo: r.in_calo });
tabella(m9.per_classe.map(r => ({ classe: r._id.classe, area: r._id.area, sostanze: r.sostanze,
  coppie_stazione_sostanza: r.coppie_stazione_sostanza, ...righe9(r) })),
  ["classe", "area", "sostanze", "coppie_stazione_sostanza", "freq_2012_2017", "freq_2018_2023", "in_aumento", "in_calo"]);
print("M9. Dettaglio insetticidi (almeno 20 stazioni)");
tabella(m9.insetticidi.map(r => ({ insetticida: r.nome, area: r._id.area, stazioni: r.stazioni, ...righe9(r) })),
  ["insetticida", "area", "stazioni", "freq_2012_2017", "freq_2018_2023", "in_aumento", "in_calo"]);
