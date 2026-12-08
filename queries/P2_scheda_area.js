//
// P2 - Scheda di un'area (OP1)
//
// Per una cella H3 e un anno costruisce un solo documento con le lucciole osservate e le pressioni
// che vi agiscono: osservazioni per fonte, pixel (luce, perdita di alberi, uso del suolo), stazioni
// di misura con le sostanze sopra soglia e turismo (visite negli USA, notti in Europa).
//
// Note:
//  - La cella e l'anno non sono scritti a mano: `scegliCellaEAnno()` prende, dal 2023 all'indietro,
//    la prima cella che ha osservazioni, pixel e almeno una stazione misurata in quell'anno.
//    In un'applicazione li sceglierebbe l'utente sulla mappa.
//  - Lo stage `$documents` crea il documento di partenza senza leggere nessuna collezione; ogni
//    `$lookup` cerca poi per uguaglianza sul codice della cella (`localField`/`foreignField`, con gli
//    indici della sezione 5 della relazione) e filtra l'anno nella `pipeline`. Richiede MongoDB 5.1.
//  - I pixel si dividono in `osservazione` (con lucciole) e `controllo` (senza). La luce è quella
//    dell'ultimo anno <= ANNO in cui il pixel ha il dato (i controlli ce l'hanno solo nel 2012, 2017
//    e 2023); si assume `anni` in ordine crescente. Perdita di alberi, bosco e prati: medie dei
//    pixel; la perdita è quella dell'ANNO (media `null` se manca a tutti).
//  - Una stazione-anno entra se è nel perimetro. Per ogni stazione si elencano solo le sostanze con
//    `supera_eqs_media: true`, con nome e soglia dal catalogo `sostanze`. Il superamento è
//    "giudicabile" se il limite di quantificazione (`loq_mediano_ug_l`) è <= soglia; se il limite
//    manca lo consideriamo giudicabile (stessa scelta di P1).
//  - Turismo: come in P3 la cella riceve `quota = peso * valore` per ogni zona o regione che la copre;
//    più zone si sommano (e un visitatore può essere contato due volte se una zona ne contiene
//    un'altra); `visite_cella` e `notti_cella` sono `null` (non 0) se nessuna zona o regione copre la
//    cella. Una cella è o negli USA o in Europa: uno dei due resta vuoto.
//
// Uso:  mongosh "mongodb://localhost:27017/lucciole_sample" --file queries/P2_scheda_area.js
//       (sul database completo: .../lucciole). Se non si indica il database, si usa `lucciole`.
//

const lucciole = db.getName() === "test" ? db.getSiblingDB("lucciole") : db;

// ---- Scelta di cella e anno -----------------------------------------------------------

function scegliCellaEAnno() {
  for (let anno = 2023; anno >= 2012; anno--) {
    const stazioni = lucciole.misure_annuali
      .find({ anno: anno, nel_perimetro: true }, { celle: 1 })
      .sort({ _id: 1 })
      .limit(200);
    for (const m of stazioni) {
      for (const c of m.celle || []) {
        const haOsservazioni = lucciole.osservazioni.findOne(
          { cella_h3: c.h3, anno: anno },
          { _id: 1 }
        );
        const havePixel = lucciole.pixel.findOne(
          { cella_h3: c.h3 },
          { _id: 1 }
        );
        if (haOsservazioni && havePixel) return { cella: c.h3, anno: anno };
      }
    }
  }
  throw new Error(
    "Nessuna cella con osservazioni, pixel e stazioni nello stesso anno."
  );
}

const { cella: CELLA, anno: ANNO } = scegliCellaEAnno();
print("Cella:", CELLA, "- anno:", ANNO);

// ---- Pipeline -------------------------------------------------------------------------

const risultato = lucciole
  .aggregate([
    // documento di partenza con cella e anno richiesti
    { $documents: [{ cella: CELLA, anno: ANNO }] },

    // osservazioni della cella nell'anno, per fonte, con e senza lucciole
    {
      $lookup: {
        from: "osservazioni",
        localField: "cella",
        foreignField: "cella_h3",
        pipeline: [
          { $match: { anno: ANNO } },
          {
            $group: {
              _id: { fonte: "$fonte", presente: "$presente" },
              n: { $sum: 1 },
            },
          },
          {
            $project: {
              _id: 0,
              fonte: "$_id.fonte",
              presente: "$_id.presente",
              n: 1,
            },
          },
          { $sort: { fonte: 1, presente: -1 } },
        ],
        as: "osservazioni",
      },
    },

    // pixel della cella: con lucciole (osservazione) e senza (controllo)
    {
      $lookup: {
        from: "pixel",
        localField: "cella",
        foreignField: "cella_h3",
        pipeline: [
          {
            $set: {
              d_luce: {
                $last: {
                  $filter: {
                    input: "$anni",
                    as: "a",
                    cond: {
                      $and: [
                        { $lte: ["$$a.anno", ANNO] },
                        { $gt: ["$$a.luce_nw_cm2_sr", null] },
                      ],
                    },
                  },
                },
              },
              d_anno: {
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
              _id: "$tipo",
              pixel: { $sum: 1 },
              luce_media: { $avg: "$d_luce.luce_nw_cm2_sr" },
              anno_luce: { $max: "$d_luce.anno" },
              perdita_media: { $avg: "$d_anno.perdita_cumulata_pct" },
              bosco_medio: { $avg: "$copertura.gruppi.bosco" },
              prati_medi: { $avg: "$copertura.gruppi.prati" },
            },
          },
          {
            $project: {
              _id: 0,
              tipo: "$_id",
              pixel: 1,
              luce_media: 1,
              anno_luce: 1,
              perdita_media: 1,
              bosco_medio: 1,
              prati_medi: 1,
            },
          },
          { $sort: { tipo: 1 } },
        ],
        as: "pixel",
      },
    },

    // stazioni misurate nella cella e sostanze sopra soglia (con nome, soglia e giudicabilità)
    {
      $lookup: {
        from: "misure_annuali",
        localField: "cella",
        foreignField: "celle.h3",
        pipeline: [
          { $match: { anno: ANNO, nel_perimetro: true } },
          {
            $project: {
              _id: 0,
              stazione_id: 1,
              sopra: {
                $filter: {
                  input: "$sostanze",
                  as: "s",
                  cond: { $eq: ["$$s.supera_eqs_media", true] },
                },
              },
            },
          },
          {
            $lookup: {
              from: "sostanze",
              localField: "sopra.id",
              foreignField: "_id",
              as: "cat",
            },
          },
          {
            $project: {
              stazione_id: 1,
              sopra: {
                $map: {
                  input: "$sopra",
                  as: "s",
                  in: {
                    $let: {
                      vars: {
                        c: {
                          $first: {
                            $filter: {
                              input: "$cat",
                              as: "c",
                              cond: { $eq: ["$$c._id", "$$s.id"] },
                            },
                          },
                        },
                      },
                      in: {
                        id: "$$s.id",
                        nome: "$$c.nome",
                        soglia_ug_l: "$$c.eqs.media_annua_ug_l",
                        media_ug_l: "$$s.media_ug_l",
                        giudicabile: {
                          $lte: [
                            { $ifNull: ["$$s.loq_mediano_ug_l", 0] },
                            "$$c.eqs.media_annua_ug_l",
                          ],
                        },
                      },
                    },
                  },
                },
              },
            },
          },
        ],
        as: "misure",
      },
    },

    // visite delle zone NPS (USA) ripartite sulla cella con il peso
    {
      $lookup: {
        from: "zone_turistiche",
        localField: "cella",
        foreignField: "celle.h3",
        let: { cella: "$cella" },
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

    // notti delle regioni NUTS 2 (Europa) ripartite sulla cella con il peso
    {
      $lookup: {
        from: "regioni_turismo",
        localField: "cella",
        foreignField: "celle.h3",
        let: { cella: "$cella" },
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

    // compone la scheda
    {
      $project: {
        _id: 0,
        cella: 1,
        anno: 1,
        osservazioni: 1,
        pixel: 1,
        stazioni_misurate: { $size: "$misure" },
        misure_sopra_soglia: "$misure",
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
  ])
  .toArray();

risultato.forEach((r) => printjson(r));
