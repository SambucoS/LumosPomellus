# Celle H3 del turismo (script 15)

Generato il 2026-11-18 17:15 UTC. Celle H3 risoluzione 5, pesi per superficie (EPSG:6933), celle sotto lo 0.1% scartate.

## Unita' NPS

| esito | unita' |
|---|---:|
| confine | 367 |
| fuori_perimetro | 30 |
| non_trovato | 3 |

Fuori perimetro (Alaska, Hawaii, territori; nessuna cella): 30 unita' - Alagnak WR, Aniakchak NM & PRES, Bering Land Bridge NPRES, Buck Island Reef NM, Cape Krusenstern NM, Christiansted NHS, Denali NP & PRES, Gates of the Arctic NP & PRES, Glacier Bay NP & PRES, Haleakala NP, Hawaii Volcanoes NP, Kalaupapa NHP, Kaloko Honokohau NHP, Katmai NP & PRES, Kenai Fjords NP, Klondike Gold Rush NHP Alaska, Kobuk Valley NP, Lake Clark NP & PRES, National Park of American Samoa, Noatak NPRES, Pearl Harbor NMEM, Pu'uhonua o Honaunau NHP, Pu'ukohola Heiau NHS, Salt River Bay NHP & EPRES, San Juan NHS, Sitka NHP, Virgin Islands NP, War in the Pacific NHP, Wrangell-St. Elias NP & PRES, Yukon-Charley Rivers NPRES

Visite 2023 nelle unita' nel perimetro con confine: 311,974,243 su 315,182,171 (escluse le unita' fuori perimetro; 99.0%).

| categoria | unita' | con confine | visite 2023 |
|---|---:|---:|---:|
| lineare | 6 | 6 | 32,316,093 |
| misto | 71 | 71 | 20,129,921 |
| naturale | 103 | 103 | 175,190,786 |
| senza sigla | 11 | 8 | 7,619,103 |
| storico | 179 | 179 | 79,926,268 |

Celle per unita': mediana 2, massimo 158; in una cella sola: 157 unita'.

Le 10 piu' estese:

| zona | km2 | celle |
|---|---:|---:|
| Death Valley NP | 13,901 | 65 |
| Yellowstone NP | 8,901 | 45 |
| Mojave NPRES | 6,426 | 33 |
| Everglades NP | 6,199 | 44 |
| Lake Mead NRA | 6,048 | 46 |
| Glen Canyon NRA | 5,060 | 41 |
| Grand Canyon NP | 4,869 | 38 |
| Glacier NP | 4,080 | 27 |
| Olympic NP | 3,717 | 36 |
| Big Bend NP | 3,282 | 22 |

Non collegate (si correggono in raw/turismo/nps_codici_manuali.csv, colonne zona,codice_nps):

| zona | candidati piu' simili (codice) |
|---|---|
| National Capital Parks Central | national capital parks (NACA), sitka national historical park (SITK), pecos national historical park (PECO) |
| National Capital Parks East | national capital parks (NACA), sitka national historical park (SITK), pecos national historical park (PECO) |
| President's Park | greenbelt park (GREE) |

Collegamento delle unita':

| modo | unita' |
|---|---:|
| nome | 376 |
| nome proprio | 12 |
| manuale | 7 |
| nessuno | 3 |
| suddivisione | 2 |

Collegate senza il nome completo (da controllare a occhio):

| zona | confine NPS |
|---|---|
| Aniakchak NM & PRES | Aniakchak National Preserve (ANIA) |
| Chiricahua NP | Chiricahua National Monument (CHIR) |
| Craters of the Moon NM & PRES | Craters of the Moon National Monument + Craters of the Moon National Preserve (CRMO+CRMP) |
| Denali NP & PRES | Denali National Preserve (DENA) |
| Gates of the Arctic NP & PRES | Gates of the Arctic National Preserve (GAAR) |
| Glacier Bay NP & PRES | Glacier Bay National Preserve (GLBA) |
| Great Sand Dunes NP & PRES | Great Sand Dunes National Park (GRSA) |
| Katmai NP & PRES | Katmai National Preserve (KATM) |
| Klondike Gold Rush NHP Alaska | Klondike Gold Rush National Historical Park (KLGO) |
| Klondike Gold Rush NHP Seattle | Klondike Gold Rush National Historical Park (KLGO) |
| Lake Clark NP & PRES | Lake Clark National Preserve (LACL) |
| Ozark NSR | Ozark National Scenic Riverways (OZAR) |
| Saint Croix NSR | Saint Croix National Scenic Riverway (SACN) |
| Wrangell-St. Elias NP & PRES | Wrangell-St. Elias National Preserve (WRST) |

## Regioni NUTS 2

Ogni codice prende il confine della versione NUTS piu' recente che lo contiene; per ogni paese e anno si usano le regioni con il dato, dalla versione piu' recente, scartando quelle che si sovrappongono per piu' del 5% a quelle gia' scelte (doppioni). Aggregati UE ed extra-regio esclusi.

| esito | regioni |
|---|---:|
| confine | 343 |
| fuori_perimetro | 40 |

Versione dei confini delle regioni usate: 2010: 2, 2013: 33, 2016: 5, 2021: 43, 2024: 260

Fuori perimetro (riquadro europeo, Russia, Ucraina, Bielorussia, Georgia, Turchia): ES70 Canarias, FRA1 Guadeloupe, FRA2 Martinique, FRA3 Guyane, FRA4 La Réunion, FRA5 Mayotte, FRY1 Guadeloupe, FRY2 Martinique , FRY3 Guyane, FRY4 La Réunion , FRY5 Mayotte, NO0B Svalbard og Jan Mayen, PT20 Região Autónoma dos Açores, PT30 Região Autónoma da Madeira, TR10 İstanbul, TR21 Tekirdağ, Edirne, Kırklareli, TR22 Balıkesir, Çanakkale, TR31 İzmir, TR32 Aydın, Denizli, Muğla, TR33 Manisa, Afyonkarahisar, Kütahya, Uşak, TR41 Bursa, Eskişehir, Bilecik, TR42 Kocaeli, Sakarya, Düzce, Bolu, Yalova, TR51 Ankara, TR52 Konya, Karaman, TR61 Antalya, Isparta, Burdur, TR62 Adana, Mersin, TR63 Hatay, Kahramanmaraş, Osmaniye, TR71 Kırıkkale, Aksaray, Niğde, Nevşehir, Kırşehir, TR72 Kayseri, Sivas, Yozgat, TR81 Zonguldak, Karabük, Bartın, TR82 Kastamonu, Çankırı, Sinop, TR83 Samsun, Tokat, Çorum, Amasya, TR90 Trabzon, Ordu, Giresun, Rize, Artvin, Gümüşhane, TRA1 Erzurum, Erzincan, Bayburt, TRA2 Ağrı, Kars, Iğdır, Ardahan, TRB1 Malatya, Elazığ, Bingöl, Tunceli, TRB2 Van, Muş, Bitlis, Hakkari, TRC1 Gaziantep, Adıyaman, Kilis, TRC2 Şanlıurfa, Diyarbakır, TRC3 Mardin, Batman, Şırnak, Siirt

Celle per regione: mediana 66, massimo 863.

Paesi e anni con regioni di piu' versioni o con doppioni scartati: 55 su 389.

Paesi e anni con meno del 95% della superficie coperta (dati mancanti):

nessuno

Per paese (anni, versioni usate, doppioni scartati):

| paese | anni | versioni | doppioni | copertura minima |
|---|---|---|---:|---:|
| AL | 2018-2023 (6) | 2024 | 0 | 100% |
| AT | 2012-2023 (12) | 2024 | 0 | 100% |
| BE | 2012-2023 (12) | 2024 | 0 | 100% |
| BG | 2012-2023 (12) | 2024 | 0 | 100% |
| CH | 2016-2023 (7) | 2024 | 0 | 100% |
| CY | 2012-2023 (12) | 2024 | 0 | 100% |
| CZ | 2012-2023 (12) | 2024 | 0 | 100% |
| DE | 2012-2023 (12) | 2024 | 0 | 100% |
| DK | 2012-2023 (12) | 2024 | 0 | 100% |
| EE | 2012-2023 (12) | 2024 | 0 | 100% |
| EL | 2013-2023 (11) | 2024 | 0 | 100% |
| ES | 2012-2023 (12) | 2024 | 0 | 100% |
| FI | 2012-2023 (12) | 2024 | 0 | 100% |
| FR | 2012-2023 (12) | 2013, 2024 | 0 | 100% |
| HR | 2012-2023 (12) | 2016, 2024 | 2 | 100% |
| HU | 2012-2023 (12) | 2013, 2024 | 2 | 100% |
| IE | 2013-2023 (10) | 2013, 2024 | 0 | 100% |
| IS | 2012-2023 (10) | 2024 | 0 | 100% |
| IT | 2012-2023 (12) | 2024 | 0 | 100% |
| LI | 2012-2023 (12) | 2024 | 0 | 98% |
| LT | 2012-2023 (12) | 2013, 2024 | 2 | 100% |
| LU | 2012-2023 (12) | 2024 | 0 | 100% |
| LV | 2012-2023 (12) | 2024 | 0 | 100% |
| ME | 2012-2023 (6) | 2024 | 0 | 100% |
| MK | 2012-2023 (12) | 2024 | 0 | 100% |
| MT | 2012-2023 (12) | 2024 | 0 | 98% |
| NL | 2012-2023 (12) | 2021, 2024 | 2 | 100% |
| NO | 2012-2023 (9) | 2016, 2024 | 0 | 99% |
| PL | 2012-2023 (12) | 2013, 2024 | 0 | 100% |
| PT | 2012-2023 (12) | 2021, 2024 | 0 | 100% |
| RO | 2012-2023 (12) | 2024 | 0 | 100% |
| RS | 2020-2023 (4) | 2024 | 0 | 100% |
| SE | 2012-2023 (12) | 2024 | 0 | 100% |
| SI | 2012-2023 (11) | 2024 | 0 | 100% |
| SK | 2012-2023 (12) | 2024 | 0 | 100% |
| UK | 2012-2016 (3) | 2010, 2013, 2021 | 0 | 100% |

