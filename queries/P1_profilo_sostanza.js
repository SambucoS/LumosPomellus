//
// P1 - Profilo di una sostanza, Europa e USA a confronto (OP3)
//
// Per una sostanza, per ognuna delle due aree: in quante stazioni-anno è stata misurata, quante
// sono "giudicabili", in quante la media annua supera la soglia di qualità (EQS) e con che
// frequenza i campioni superano la soglia comune. Il risultato ha una riga per area.
//
// Perché "giudicabili": un laboratorio con limite di quantificazione (`loq_mediano_ug_l`) sopra la
// soglia scrive "non rilevato" anche quando la sostanza c'è, quindi un "non superamento" misurato
// così non vale. Le quote di superamento si calcolano solo sui gruppi con limite <= soglia, per
// confrontare Europa e USA a parità di sensibilità dei laboratori.
//
// La sostanza non è scritta a mano: si prende la prima (per _id della misura) che negli USA ha
// una media annua sopra la soglia e che in Europa è stata rilevata almeno una volta.
//
// Note:
//  - Due soglie diverse. Il "giudicabile" e il superamento usano la soglia di qualità
//    `eqs.media_annua_ug_l` del catalogo `sostanze` (presa con il `$lookup`). `n_sc` (campioni
//    giudicabili con la soglia comune) e `rilevate_sc` (rilevamenti sopra la soglia comune) sono già
//    calcolati nelle misure con `soglie_comuni.soglia_ug_l` e qui si sommano soltanto.
//  - Quando la sostanza non è mai stata rilevata, `max_ug_l`, `supera_eqs_media`, `n_sc` e
//    `rilevate_sc` possono mancare nell'elemento: nel `$group` si usa `$ifNull`. Se manca il limite
//    (`loq_mediano_ug_l`), il gruppo si considera giudicabile: senza "non rilevati" non c'è niente
//    da interpretare. È una nostra scelta.
//  - L'ordine degli stage conta: il primo `$match` usa l'indice {sostanze.id, anno}; il `$group` di
//    compressione prima del `$lookup` fa leggere la soglia una volta per gruppo (pochi) e non per
//    ogni elemento (decine di migliaia).
//  - Le quote sono `null` se il denominatore è 0 (nessun giudicabile o nessun campione giudicabile).
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file queries/P1_profilo_sostanza.js
//       (sul database completo: .../lucciole). Se non si indica il database, si usa `lucciole`.
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

const ANNO_DA = 2012;
const ANNO_A = 2023;

// ---- Scelta della sostanza ------------------------------------------------------------

function scegliSostanza() {
  const candidate = lucciole.misure_annuali
    .find(
      {
        area: "USA",
        anno: { $gte: ANNO_DA, $lte: ANNO_A },
        nel_perimetro: true,
        "sostanze.supera_eqs_media": true,
      },
      { "sostanze.$": 1 }
    )
    .sort({ _id: 1 })
    .limit(200);
  for (const m of candidate) {
    const id = m.sostanze[0].id;
    const inEuropa = lucciole.misure_annuali.findOne(
      {
        area: "Europa",
        anno: { $gte: ANNO_DA, $lte: ANNO_A },
        nel_perimetro: true,
        sostanze: { $elemMatch: { id: id, rilevate: { $gt: 0 } } },
      },
      { _id: 1 }
    );
    if (inEuropa) return id;
  }
  throw new Error(
    "Nessuna sostanza sopra soglia negli USA e rilevata anche in Europa."
  );
}

const SOSTANZA = scegliSostanza();
print("Sostanza scelta:", SOSTANZA, "- anni:", ANNO_DA, "-", ANNO_A);

// ---- Pipeline -------------------------------------------------------------------------

const risultato = lucciole.misure_annuali
  .aggregate([
    // stazioni-anno nel perimetro che contengono la sostanza
    {
      $match: {
        "sostanze.id": SOSTANZA,
        anno: { $gte: ANNO_DA, $lte: ANNO_A },
        nel_perimetro: true,
      },
    },
    // tiene nell'array solo l'elemento della sostanza cercata
    {
      $set: {
        sostanze: {
          $filter: {
            input: "$sostanze",
            as: "s",
            cond: { $eq: ["$$s.id", SOSTANZA] },
          },
        },
      },
    },
    // un documento per ogni stazione-anno, con un solo elemento
    { $unwind: "$sostanze" },
    // comprime per area, limite di quantificazione ed esito del superamento
    {
      $group: {
        _id: {
          area: "$area",
          loq: "$sostanze.loq_mediano_ug_l",
          sopra_eqs: { $ifNull: ["$sostanze.supera_eqs_media", false] },
        },
        sostanza: { $first: "$sostanze.id" },
        stazioni_anno: { $sum: 1 },
        campioni: { $sum: "$sostanze.n" },
        rilevate: { $sum: "$sostanze.rilevate" },
        n_sc: { $sum: { $ifNull: ["$sostanze.n_sc", 0] } },
        rilevate_sc: { $sum: { $ifNull: ["$sostanze.rilevate_sc", 0] } },
      },
    },
    // nome e soglia di qualità dal catalogo (una lettura per gruppo)
    {
      $lookup: {
        from: "sostanze",
        localField: "sostanza",
        foreignField: "_id",
        as: "cat",
      },
    },
    // nome e soglia al primo livello e gruppi giudicabili (limite <= soglia; limite mancante = giudicabile)
    {
      $set: {
        nome_sostanza: { $first: "$cat.nome" },
        soglia_eqs: { $first: "$cat.eqs.media_annua_ug_l" },
        giudicabile: {
          $lte: [
            { $ifNull: ["$_id.loq", 0] },
            { $first: "$cat.eqs.media_annua_ug_l" },
          ],
        },
        cat: "$$REMOVE",
      },
    },
    // per area: totali
    {
      $group: {
        _id: "$_id.area",
        sostanza: { $first: "$nome_sostanza" },
        stazioni_anno: { $sum: "$stazioni_anno" },
        giudicabili: { $sum: { $cond: ["$giudicabile", "$stazioni_anno", 0] } },
        superamenti: {
          $sum: {
            $cond: [
              { $and: ["$giudicabile", "$_id.sopra_eqs"] },
              "$stazioni_anno",
              0,
            ],
          },
        },
        rilevate: { $sum: "$rilevate" },
        n_sc: { $sum: "$n_sc" },
        rilevate_sc: { $sum: "$rilevate_sc" },
      },
    },
    // frequenza sopra la soglia comune e quota di superamenti tra i giudicabili
    {
      $set: {
        freq_sopra_soglia_comune: {
          $cond: [
            { $gt: ["$n_sc", 0] },
            { $divide: ["$rilevate_sc", "$n_sc"] },
            null,
          ],
        },
        quota_superamenti: {
          $cond: [
            { $gt: ["$giudicabili", 0] },
            { $divide: ["$superamenti", "$giudicabili"] },
            null,
          ],
        },
      },
    },
    { $sort: { _id: 1 } },
  ])
  .toArray();

risultato.forEach((r) => printjson(r));
