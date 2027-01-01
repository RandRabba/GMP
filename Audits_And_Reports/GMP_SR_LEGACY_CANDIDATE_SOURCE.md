# USDA SR Legacy and the 15 added candidate foods

2 January 2027. **These foods are candidates: 13 from USDA SR Legacy, a second source, and 2 from USDA Foundation Foods. With the first 39, GMP has 54 candidate foods. Nobody has reviewed or approved them: not their nutrition, allergens or diets. No score changed.**

## Why

Local meals need foods such as pita bread and cooked pulses. The first source, USDA Foundation Foods, does not have them with complete values. SR Legacy has. Which foods to add was a project choice of the project lead, not a clinical approval. Until now GMP used SR Legacy only in the engineering demo, whose data is marked `synthetic_test`. The demo and its data are unchanged.

## The source

| | |
|---|---|
| Source | USDA FoodData Central, **SR Legacy, April 2018** |
| Official file | `FoodData_Central_sr_legacy_food_csv_2018-04.zip`, 6,074,592 bytes, [download](https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip) |
| SHA-256 of the file | `b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0` |
| Licence | Public domain, CC0 1.0. USDA asks to be named as the source |
| Citation | U.S. Department of Agriculture, Agricultural Research Service. FoodData Central, SR Legacy (April 2018). fdc.nal.usda.gov. |
| In GMP | `ML/data/usda_sr_legacy/usda_fdc_sr_legacy_2018-04.source.json`, 13 records with every published value. The zip is not in the repository |
| SHA-256 of the content | `aaa2e32a64bb690d02269b6b7b6b6002fa810a05dd70cc1b16772acc6eb0e93c`, checked each time it is loaded |

**SR Legacy is old.** USDA released it for the last time in April 2018 and does not update it. Every record carries the flag `USDA_SR_LEGACY_LAST_RELEASED_2018_NOT_UPDATED`, and the review worksheet says so for each food.

## The 13 foods from SR Legacy

Per 100 g, as USDA published them. In brackets: the USDA derivation code; `-` means that USDA states none. NC and NR are calculated, A is analysed, JA is aggregated from analysed data, JO is aggregated from data of several kinds, O and Z are estimated (Z: assumed zero).

| FDC id | USDA description | Energy kcal | Carbohydrate g | Protein g | Fat g | Fibre g | Note |
|---|---|---|---|---|---|---|---|
| 174915 | Bread, pita, white, enriched | 275 (NC) | 55.7 (NC) | 9.1 (-) | 1.2 (-) | 2.2 (-) | Enriched; sodium 536 mg |
| 174916 | Bread, pita, whole-wheat | 262 (NC) | 55.89 (NC) | 9.8 (-) | 1.71 (NR) | 6.1 (NR) | Sodium 421 mg |
| 171413 | Oil, olive, salad or cooking | 884 (NC) | 0 (NC) | 0 (A) | 100 (O) | 0 (-) | Grade not stated |
| 173753 | Broadbeans (fava beans), mature seeds, cooked, boiled, without salt | 110 (NC) | 19.65 (NC) | 7.6 (-) | 0.4 (-) | 5.4 (-) | |
| 173757 | Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt | 164 (NC) | 27.42 (NC) | 8.86 (-) | 2.59 (-) | 7.6 (-) | |
| 172421 | Lentils, mature seeds, cooked, boiled, without salt | 116 (NC) | 20.13 (NC) | 9.02 (-) | 0.38 (-) | 7.9 (-) | Colour not stated |
| 170287 | Bulgur, cooked | 83 (NC) | 18.58 (NC) | 3.08 (-) | 0.24 (-) | 4.5 (-) | Salt not stated; sodium 5 mg |
| 169757 | Rice, white, long-grain, regular, unenriched, cooked without salt | 130 (NC) | 28.17 (NC) | 2.69 (-) | 0.28 (-) | 0.4 (-) | |
| 170886 | Yogurt, plain, low fat | 63 (NC) | 7.04 (NC) | 5.25 (-) | 1.55 (-) | 0 (-) | |
| 171477 | Chicken, broilers or fryers, breast, meat only, cooked, roasted | 165 (NC) | 0 (Z) | 31.02 (-) | 3.57 (-) | 0 (Z) | Without skin; salt not stated |
| 170189 | Seeds, sesame butter, tahini, from roasted and toasted kernels (most common type) | 595 (NC) | 21.19 (NC) | 17 (-) | 53.76 (-) | 9.3 (-) | Sodium 115 mg |
| 168191 | Dates, medjool | 277 (NC) | 74.97 (NC) | 1.81 (A) | 0.15 (A) | 6.7 (A) | **Few samples:** the protein, fat and fibre values rest on 2 data points |
| 170457 | Tomatoes, red, ripe, raw, year round average | 18 (NC) | 3.89 (NC) | 0.88 (JO) | 0.2 (JO) | 1.2 (JA) | The ordinary red tomato |

The reason for each record is stored with it (`source_decision.record_choice`).

**Choices of the project lead, 2 January 2027:** Medjool dates, not Deglet Noor (171726), which fits equally well; and the ordinary red tomato beside the grape tomato (Foundation 321360), because it is a different kind and not a duplicate.

## The 2 foods from Foundation

They were already in GMP's Foundation source file (release 2026-10-29), but not among its first 39 foods.

| FDC id | USDA description | Energy kcal | Carbohydrate g | Protein g | Fat g | Fibre g | Note |
|---|---|---|---|---|---|---|---|
| 2259796 | Cheese, feta, whole milk, crumbled | 273.472498 (NC) | 5.58318 (NC) | 19.70782 (NC) | 19.08 (A) | **not published** | USDA publishes no ordinary energy value (208) here. By GMP's present rule the value with specific Atwater factors (958) is used, and a reviewer must accept it. Sodium 1034 mg |
| 746771 | Oranges, raw, navels | 47 (NC) | 11.8 (NC) | 0.91 (NC) | 0.15 (A) | 2 (A) | |

## Not added from SR Legacy

| Food | Why |
|---|---|
| Feta (173420) | The Foundation record is used. Both have the same USDA food number (NDB 1019) |
| Orange (169097) | The Foundation record is used |
| Raw cucumber (168409) | Foundation has it: 2346406, already a GMP food, with the same USDA food number (NDB 11205) |
| Dates, deglet noor (171726) | The project lead chose Medjool |

## How GMP treats them

- **Not released without a review.** Only the first 39 foods follow the release settings without an approved food review, as before; they are a closed list in the code (`FIRST_FOODS` in `ML/dms_ml/meal_plan/release.py`). **Every other food needs an approved review, whatever its source.** Until then a release leaves it out and lists it under `excluded_foods` in the manifest. This also holds for a food that somebody adds later.
- **Unknown allergens block the food.** All 14 allergen groups are "unknown" for all 15 foods, also where the food is obvious, such as milk in yogurt. A patient with any allergy never receives them. An approved food review alone does not change this; the allergen evidence must be added too.
- **The release is named per food**, in the candidate catalogue, the released catalogue, its manifest and the review worksheet.
- **One id, one source.** An id that is in both USDA releases is refused.
- **Missing is never zero.** The zeros above are USDA's own published values, and the fibre of feta stays missing.
- **Values without a stated derivation** need a reviewer's explicit acceptance, as with Foundation foods.
- **The earlier data is unchanged:** the 39 foods, the 19 meals, the allergen evidence and their hashes. The new foods have files of their own (one for SR Legacy, one for the two Foundation foods), and no meal uses them yet.
- **Arabic names:** the project lead confirmed the 15 names on 2 January 2027; they were drafted with an AI assistant. All 54 foods and 19 meals now have a name in `ML/data/release/gmp_release_settings_v1.json`. A name is not an approval.

## Limits

- A USDA record is not a verified match for a local product. Local bread, yogurt, oil or tahini can differ, above all in salt and fat.
- USDA states no derivation for most protein, fat and fibre values of SR Legacy here.
- Feta is one more food whose energy was calculated by another method. The release decision about such values (REL-1 in the decision form) names the 18 among the first 39 foods.
- USDA states no allergens, no ingredients and no suitability for a diet for these foods.

## Build it again

```
cd ML
python scripts/build_usda_sr_legacy_source.py --zip <the official zip>
python scripts/build_readiness_packages.py --new-drafts
```

Any other zip is refused. `--new-drafts` adds an empty review for a food that has none, and never changes an existing one. Tests: `ML/tests/test_usda_sr_legacy.py`. Two of them compare every value with the zip; they run only when `DMS_USDA_SR_LEGACY_ZIP` names the file.
