//
// P3 - Pressioni a confronto (OP4)
//
// Per ogni cella H3 di un gruppo di sette (una cella e le sue sei vicine) confronta i pixel con
// osservazioni di lucciole e i pixel di controllo: luce notturna, chioma, bosco, perdita di alberi
// e turismo. Il risultato ha una riga per cella e tipo di pixel, ordinata per luce media.
//
// Note:
//  - In un'applicazione le sette celle le calcolerebbe l'interfaccia (cella scelta dall'utente e
//    `h3.grid_ring`); qui sono fisse. La cella centrale (8544ca03fffffff) cade nel Great Smoky
//    Mountains NP.
//  - Il `$match` prende tutti i pixel delle celle, di qualsiasi `tipo`: è il `$group` a dividerli
//    in `osservazione` e `controllo`.
//  - `chioma_2000_pct` e `copertura.gruppi.bosco` non dipendono dall'anno; luce e perdita di
//    alberi vengono dall'elemento di `anni` dell'ANNO scelto (`$filter` + `$first`). Se per quell'anno
//    un pixel non ha il dato, `$avg` lo ignora; se mancano tutti, la media è `null`.
//  - Il turismo è un dato della zona (visite, USA) o della regione (notti di pernottamento, Europa),
//    non della cella: la cella riceve `quota = peso * valore`, dove `peso` è la quota di area della
//    zona che cade nella cella. Più zone nella stessa cella si sommano; se i visitatori di una zona
//    sono già contati in un'altra che la contiene (parco e sentiero) vengono contati due volte.
//    Visite e notti sono misure diverse e restano in due campi separati.
//  - Una cella è o negli USA o in Europa: uno dei due `$lookup` resta vuoto. Se nessuna zona o
//    regione copre la cella, `visite_cella` e `notti_cella` sono `null` (non 0).
//  - I `$lookup` usano gli indici su `celle.h3` di `zone_turistiche` e `regioni_turismo`
//    (indexes/crea_indici.js, sezione 5 della relazione). Richiedono MongoDB 5.0 o superiore.
//  - Le due righe di una cella (osservazione e controllo) hanno gli stessi valori di turismo.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file queries/P3_pressioni_confronto.js
//       (sul database completo: .../lucciole). Se non si indica il database, si usa `lucciole`.
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// Anno di riferimento per luce, perdita di alberi, visite e notti (2017-2023 coperti da tutti i dati).
const ANNO = 2023;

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

const risultato = lucciole.pixel
  .aggregate([
    { $match: { cella_h3: { $in: CELLE } } },
    {
      $set: {
        dati_anno: {
          $first: {
            $filter: {
              input: "$anni",
              as: "a",
              cond: { $eq: ["$$a.anno", ANNO] },
            },
          },
        },
      },
    },
    {
      $group: {
        _id: { cella: "$cella_h3", tipo: "$tipo" },
        n: { $sum: 1 },
        lucciole: { $sum: "$lucciole" },
        chioma_media: { $avg: "$chioma_2000_pct" },
        bosco_medio: { $avg: "$copertura.gruppi.bosco" },
        luce_media: { $avg: "$dati_anno.luce_nw_cm2_sr" },
        perdita_media: { $avg: "$dati_anno.perdita_cumulata_pct" },
      },
    },
    {
      $lookup: {
        from: "zone_turistiche",
        localField: "_id.cella",
        foreignField: "celle.h3",
        let: { cella: "$_id.cella" },
        pipeline: [
          {
            $set: {
              c: {
                $first: {
                  $filter: {
                    input: "$celle",
                    as: "c",
                    cond: { $eq: ["$$c.h3", "$$cella"] },
                  },
                },
              },
              v: {
                $first: {
                  $filter: {
                    input: "$visite",
                    as: "v",
                    cond: { $eq: ["$$v.anno", ANNO] },
                  },
                },
              },
            },
          },
          {
            $project: {
              _id: 1,
              quota: { $multiply: ["$c.peso", "$v.visite"] },
            },
          },
        ],
        as: "zone_USA",
      },
    },
    {
      $lookup: {
        from: "regioni_turismo",
        localField: "_id.cella",
        foreignField: "celle.h3",
        let: { cella: "$_id.cella" },
        pipeline: [
          {
            $set: {
              c: {
                $first: {
                  $filter: {
                    input: "$celle",
                    as: "c",
                    cond: { $eq: ["$$c.h3", "$$cella"] },
                  },
                },
              },
              n: {
                $first: {
                  $filter: {
                    input: "$notti",
                    as: "n",
                    cond: { $eq: ["$$n.anno", ANNO] },
                  },
                },
              },
            },
          },
          {
            $project: { _id: 1, quota: { $multiply: ["$c.peso", "$n.notti"] } },
          },
        ],
        as: "regioni_UE",
      },
    },
    {
      $set: {
        visite_cella: {
          $cond: [
            { $gt: [{ $size: "$zone_USA" }, 0] },
            { $sum: "$zone_USA.quota" },
            null,
          ],
        },
        notti_cella: {
          $cond: [
            { $gt: [{ $size: "$regioni_UE" }, 0] },
            { $sum: "$regioni_UE.quota" },
            null,
          ],
        },
      },
    },
    { $sort: { luce_media: -1 } },
  ])
  .toArray();

print(
  "Anno di riferimento:",
  ANNO,
  "- righe (cella x tipo):",
  risultato.length
);
risultato.forEach((r) => printjson(r));
