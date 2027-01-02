# USDA SR Legacy, the 15 added candidate foods and the 15 local meals

2 January 2027. **These foods are candidates: 13 from USDA SR Legacy, a second source, and 2 from USDA Foundation Foods. With the first 39, GMP has 54 candidate foods. Nobody has reviewed or approved them: not their nutrition, allergens or diets. Thirteen of the fifteen local meals use them; these meals are drafts too. One food and one meal with fava beans are withdrawn. No score changed.**

## Decisions of the project lead, 2 January 2027

**These are project decisions, not clinical approvals. No professional has reviewed them.**

1. An allergy that the patient enters is used at once, without waiting for a doctor. No nutrition professional is connected to the app. *DMS still holds such an allergy back until one of its settings is changed (`Backend/integration/DMS_INTERFACES.md`, part 4).*
2. When the allergy changes, GMP makes a new plan without the allergen. It says that no meal is available only if none is found.
3. Dietary restrictions are not supported in this version. GMP no longer needs them for a plan, but one that is recorded is still respected.
4. GMP offers no fava beans, because they can be dangerous in G6PD deficiency (favism) and the app does not ask about it.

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
| 173753 | Broadbeans (fava beans), mature seeds, cooked, boiled, without salt | 110 (NC) | 19.65 (NC) | 7.6 (-) | 0.4 (-) | 5.4 (-) | **Withdrawn** |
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

## Withdrawn: fava beans

The food 173753 and the meal RCP-0105 are **withdrawn: risk in G6PD deficiency, which the app does not ask about**. Their records stay in the files, with this reason. No release, plan, replacement or manual phone mode contains them, even when every food is treated as approved. The list is `ML/dms_ml/meal_plan/withdrawn.py`; the generator and the independent validator both check it.

The list also names the fava bean dish of the Bahrain tables (FOOD_0045), which GMP does not use today. Somebody must check whether the falafel of those tables (FOOD_0044) is made with fava beans before it is ever used.

## Allergen evidence for the 15 foods

`ML/data/allergen_evidence/gmp_allergen_evidence_additions_v1.json`, 130 statements. They are candidates, and nobody has reviewed them. The evidence of the first 39 foods is unchanged.

| Food | Present | Absent | Unknown |
|---|---|---|---|
| Olive oil, fava beans, chickpeas, lentils, rice, red tomato, orange | - | All 14 groups | - |
| Medjool dates | - | 13 groups | Sulphites: dried fruit is often treated, and the record does not say |
| Bulgur | Gluten | The other 13 | - |
| Both pita breads | Gluten | - | The other 13: USDA does not list the ingredients |
| Yogurt, feta | Milk | - | The other 13 |
| Tahini | Sesame | - | The other 13 |
| Roasted chicken breast | - | - | All 14: a marinade or an injected broth would not be listed |

- **"Absent" means absent as an ingredient**, and only where the USDA record is one plain commodity. Cross-contact is "not assessed", except for the raw orange, for which the existing method allows "excluded".
- **The existing method speaks of raw or dry commodities.** Here it is also used for pulses, rice and bulgur cooked in water, and for olive oil. A reviewer must confirm that.
- **Absence counts only after decision REL-2** (`allergen_absence_basis` in the decision form). It is still open. Without the answer "ingredient_level", a release treats every absence as unknown, and patients with an allergy get no plan.

## The 15 local meals

**Drafts.** The project lead chose the foods, the amounts and the Arabic names on 2 January 2027. All amounts are engineering drafts for review, not portions for a patient. Nobody has reviewed the meals, and their meal categories are only proposed.

Grams marked * are a PROPOSED DRAFT amount, because USDA publishes no household measure for that record. All other grams are the weight of a USDA household measure of the same record.

| Meal | Type | Ingredients | Energy kcal | Carbohydrate g | Protein g | Fat g | Fibre g |
|---|---|---|---|---|---|---|---|
| **Withdrawn:** RCP-0105 Boiled fava beans with olive oil, tomato and white pita bread | Breakfast | Fava beans 85 g (1/2 cup), olive oil 4.5 g (1 tsp), red tomato 123 g (1 medium), white pita 60 g (1 large) | 320.42 | 54.91 | 13.00 | 5.81 | 7.39 |
| RCP-0106 Feta cheese with whole-wheat pita bread, tomato and cucumber | Breakfast | Feta 30 g*, whole-wheat pita 64 g (1 large), red tomato 123 g (1 medium), cucumber 50 g* | 278.83 | 43.71 | 13.58 | 7.15 | **incomplete** |
| RCP-0205 Roasted chicken breast with white rice, plain low-fat yogurt and cucumber | Lunch | Chicken 86 g (1/2 breast), rice 158 g (1 cup), yogurt 113 g (4 oz container), cucumber 50 g* | 425.46 | 53.94 | 37.17 | 5.35 | **incomplete** |
| RCP-0206 Lentils and bulgur with olive oil, plain low-fat yogurt and tomato | Lunch | Lentils 99 g (1/2 cup), bulgur 182 g (1 cup), olive oil 4.5 g (1 tsp), yogurt 113 g (4 oz container), red tomato 123 g (1 medium) | 399.01 | 66.48 | 21.55 | 7.31 | 17.49 |
| RCP-0305 Whole chickpeas with tahini, olive oil and white pita bread | Dinner | Chickpeas 82 g (1/2 cup), tahini 15 g (1 tbsp), olive oil 4.5 g (1 tsp), white pita 60 g (1 large) | 428.51 | 59.08 | 15.28 | 15.41 | 8.95 |
| SNK-0108 Medjool date with plain low-fat yogurt | Snack | Date 24 g (1 pitted), yogurt 113 g (4 oz container) | 137.67 | 25.95 | 6.37 | 1.79 | 1.61 |
| SNK-0109 Navel orange with walnuts | Snack | Orange 140 g (1 fruit), walnuts 14 g* | 160.81 | 18.05 | 3.31 | 9.97 | 3.53 |
| RCP-0107 Whole chickpeas with olive oil, tomato and cucumber | Breakfast | Chickpeas 164 g (1 cup), olive oil 4.5 g (1 tsp), red tomato 123 g (1 medium), cucumber 50 g* | 337.85 | 51.23 | 15.93 | 9.08 | **incomplete** |
| RCP-0108 Boiled eggs with potato and tomato | Breakfast | Eggs 100.6 g (2 eggs), potato 150 g raw weight*, red tomato 123 g (1 medium) | 278.39 | 29.69 | 16.28 | 10.66 | **incomplete** |
| RCP-0109 Rolled oats cooked in water with banana and walnuts | Breakfast | Oats 40 g dry*, banana 115 g (1 banana), walnuts 14 g* | 358.11 | 55.44 | 8.29 | 12.45 | **incomplete** |
| SNK-0110 Navel orange with a Medjool date | Snack | Orange 140 g (1 fruit), date 24 g (1 pitted) | 132.28 | 34.51 | 1.71 | 0.25 | 4.41 |
| RCP-0207 Whole chickpeas with white rice and tomato | Lunch, dinner | Chickpeas 164 g (1 cup), rice 79 g (1/2 cup), red tomato 123 g (1 medium), olive oil 4.5 g (1 tsp) | 433.58 | 72.01 | 17.74 | 9.21 | 14.26 |
| RCP-0208 Lentils with potato and carrots | Lunch, dinner | Lentils 198 g (1 cup), potato 100 g raw weight*, carrots 50 g*, olive oil 4.5 g (1 tsp) | 360.16 | 60.36 | 20.07 | 5.58 | **incomplete** |
| RCP-0209 Whole chickpeas with potato and spinach | Lunch, dinner | Chickpeas 164 g (1 cup), potato 100 g raw weight*, spinach 50 g*, olive oil 4.5 g (1 tsp) | 390.68 | 62.13 | 17.77 | 9.32 | **incomplete** |
| SNK-0111 Cantaloupe with strawberries | Snack | Cantaloupe 160 g (1 cup, cubes), strawberries 100 g* | 87.07 | 21.02 | 1.95 | 0.51 | **incomplete** |

- **Incomplete fibre:** USDA publishes no fibre for feta and for the records of cucumber, potato, oats and strawberries used here, so GMP shows no fibre total for these eight meals.
- **Yogurt:** USDA lists this measure as amount 0.5, "container (4 oz)", 113 g. GMP reads it as one 4 oz container, because 4 oz are about 113 g.
- **Preparation:** most foods are already in their cooked state. Potato, carrots, spinach and eggs are weighed raw, and oats dry; their USDA values are for that state. Oil is added uncooked. No frying, absorption or yield factor is used. Lemon, garlic and added salt are not included.
- **Not released:** thirteen of these meals have at least one food that needs an approved review first. Until then a release leaves the meal out. **RCP-0109 and SNK-0111 are different:** they use only foods of the first 39, so they follow the release settings, like the first 19 meals. They also still need their review.
- **Files:** `ML/data/phase3_drafts/template_definitions_draft_local_meals.json`, and its validation `ML/data/candidate_templates/gmp_template_validation_local_meals_v1.json`.

## How GMP treats them

- **Not released without a review.** Only the first 39 foods follow the release settings without an approved food review, as before; they are a closed list in the code (`FIRST_FOODS` in `ML/dms_ml/meal_plan/release.py`). **Every other food needs an approved review, whatever its source.** Until then a release leaves it out and lists it under `excluded_foods` in the manifest. This also holds for a food that somebody adds later.
- **Unknown allergens block the food.** A group without evidence is "unknown", and a patient with that allergy never receives the food. An approved food review alone does not change this.
- **The release is named per food**, in the candidate catalogue, the released catalogue, its manifest and the review worksheet.
- **One id, one source.** An id that is in both USDA releases is refused.
- **Missing is never zero.** The zeros above are USDA's own published values, and the fibre of feta stays missing.
- **Values without a stated derivation** need a reviewer's explicit acceptance, as with Foundation foods.
- **The earlier data is unchanged:** the 39 foods, the 19 meals, the allergen evidence and their hashes. The new foods have files of their own (one for SR Legacy, one for the two Foundation foods), and so have the local meals.
- **Arabic names:** the project lead confirmed the names of the 15 foods and the 15 meals on 2 January 2027. All 54 foods and 34 meals now have a name in `ML/data/release/gmp_release_settings_v1.json`. A name is not an approval.

## Limits

- A USDA record is not a verified match for a local product. Local bread, yogurt, oil or tahini can differ, above all in salt and fat.
- USDA states no derivation for most protein, fat and fibre values of SR Legacy here.
- Feta is one more food whose energy was calculated by another method. The release decision about such values (REL-1 in the decision form) names the 18 among the first 39 foods.
- USDA states no allergens, no ingredients and no suitability for a diet for these foods.
- **Few meals are left with an allergy.** With synthetic approvals, every one of the 14 allergies, milk with gluten, and milk with tree nuts gets a valid 7-day plan when a meal may be used 7 or 4 times in 7 days. RCP-0207, RCP-0208, RCP-0209 and SNK-0111 were added for this. Still, only 2 or 3 breakfasts and 4 lunches are left, and the lunches are all chickpeas or lentils. With a limit of 3, five of these 16 cases lack breakfasts (gluten, eggs, tree nuts, and both pairs), and fish lacks lunches and dinners. The variety rule (P07, P08) is not decided.

## Build it again

```
cd ML
python scripts/build_usda_sr_legacy_source.py --zip <the official zip>
python scripts/build_allergen_evidence_additions.py
python scripts/build_readiness_packages.py --new-drafts
```

Any other zip is refused. `--new-drafts` adds an empty review for a food that has none, and never changes an existing one. Tests: `ML/tests/test_usda_sr_legacy.py` for the foods, `ML/tests/test_local_meals.py` for the meals, and `ML/tests/test_allergy_plans.py` for the evidence, the plans with an allergy and the fava beans. Two tests of the foods compare every value with the zip; they run only when `DMS_USDA_SR_LEGACY_ZIP` names the file.
