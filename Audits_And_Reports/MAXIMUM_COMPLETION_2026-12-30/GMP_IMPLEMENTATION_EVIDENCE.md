# GMP: implementation evidence

30 December 2026. What was built in the maximum completion task, and the tests that prove it. All patients, foods, rules and sign-ins are synthetic. DMS code came only from a separate copy of its public commit `8dfa3099008bc999409c3e388534318bff882bbc`.

## 1. Test results

**The rows overlap. Do not add them up.** A skipped test is not a passed test.

| Suite | Before: passed / failed / skipped | After: passed / failed / skipped |
|---|---|---|
| Backend, Python 3.13 and 3.12 (each) | 2,185 / 0 / 281 | **2,207 / 0 / 285** |
| Engine, Python 3.13 and 3.12 (each) | 556 / 0 / 22 | **603 / 0 / 22** |
| GMP with the DMS System Backend, SQLite | 74 / 0 / 0 | **76 / 0 / 0** |
| GMP with the DMS System Backend, Firestore emulator | 74 / 0 / 0 | **76 / 0 / 0** |
| Access rules on the emulator (rules for a test project) | 19 / 0 / 0 | **21 / 0 / 0** |
| Review worksheet and decision form, with openpyxl | 33 / 0 / 0 | **33 / 0 / 0** |
| Doctor's hold page in Microsoft Edge | 13 / 0 / 0 | **13 / 0 / 0** |
| Dashboard unit tests, with the hold page | 407 / 0 / 1 | **408 / 0 / 1** |
| Patient app: screen tests, and against live local servers | 82 / 0 / 0 | **82 / 0 / 0** |

- **The "before" figures are the last recorded results** (Tasks 14 and 17, and the reconciliation audit for the dashboard). The suites were not run again before the first change, because the code was the same.
- **Four suites also ran against the Firestore emulator:** plan storage (89 passed), storage failures (21), required indexes (7) and concurrent use, `Backend/tests/test_gmp_production_engineering_firestore.py` (73). None failed.
- **Not run:** CI on GitHub, a built container, real Firebase, a physical phone. The Linux and Android virtual device tests were not repeated; their last results are from Task 14.

### Why tests are skipped

| Suite | Skipped | Reason | Run separately? |
|---|---|---|---|
| Backend | 285 | They need the Firestore emulator, the emulator with access rules, the DMS System Backend, or a real Firebase test project | Yes, in the rows above. The tests for a real project were not run |
| Engine | 15 | They need the spreadsheet package openpyxl | Yes: 33 / 0 / 0 |
| Engine | 7 | 2 need the DMS files, 5 need the licensed Bahrain file, a USDA archive or a module that is not in this repository | No |
| Dashboard | 1 | Existing skip in the DMS dashboard | No |

## 2. New functions

### R40: exchange of one unsafe food

- **What it does:** when exactly one food of a patient's own meal contains their allergen or breaks their dietary restriction, GMP can exchange that food instead of dropping the meal.
- **When it happens:** only under a reviewed rule that names the reason, `allergen` or `dietary_restriction`. A food with both problems needs both. No rule exists, so GMP still drops the meal.
- **What protects the patient:** the new food passes every check of a planned food; the meal must meet its targets; the independent validator works out the reason again.
- **Code:** `ML/dms_ml/meal_plan/preservation.py`, `ML/dms_ml/meal_plan/templates.py`, `ML/dms_ml/meal_plan/restrictions.py`, `ML/dms_ml/meal_plan/validator.py`, `ML/dms_ml/meal_plan/release.py`.

| Test | What it proves |
|---|---|
| `ML/tests/test_unsuitable_food_exchange.py` (30 cases) | The exchange, each reason, and every case in which the meal must still be dropped |
| `test_no_plan_ever_contains_the_allergen_whatever_the_rules_say` | Rules from every test food to every other one, for each allergen: no plan contains it |
| `test_a9_a_food_with_the_patients_allergen_is_exchanged_only_under_a_rule_for_that_case` | The same across both backends. A bread that nobody confirmed as free of tree nuts was refused as the new food |

### R41: food preferences

- **What it does:** a patient's liked and disliked foods change the order in which GMP tries new meals and suggests replacements.
- **What it cannot do:** admit a food that a safety rule excludes, refuse a plan, or change an amount or a target. The patient's own confirmed meals are kept as before. **Correction:** in this version that was not always true. The independent verification found and fixed it: `../GMP_INDEPENDENT_VERIFICATION_REPORT.md`.
- **Switch:** `DMS_GMP_FOOD_PREFERENCES`, off by default. While it is off, the interface answers "not available" and nothing is stored.
- **Product choice to confirm:** a dislike counts more than variety between days; the variety limits still hold.
- **Code:** `Backend/app/gmp/meal_plans/preferences.py`, `ML/dms_ml/meal_plan/builder.py`, `ML/dms_ml/meal_plan/replacement.py`.

| Test | What it proves |
|---|---|
| `ML/tests/test_food_preferences.py` (16 cases) | The order, its limits, and that nothing changes without preferences |
| `Backend/tests/test_gmp_food_preferences.py` (22 cases) | Off by default; own data only; wrong input, damaged records, storage failures; backups, including older ones |
| `test_a10_food_preferences_kept_by_gmp_order_the_meals_and_never_beat_the_allergy` | Across both backends: a disliked food disappears, and a liked food with the patient's allergen is never planned |

## 3. Defects fixed in the doctor's hold page

| Defect | Now | Test |
|---|---|---|
| When DMS could not be reached, the page said that the patient has no account id | It says that the information could not be loaded | Browser test 09 and one new unit test |
| After a failed clearance, the decision reference that the doctor had typed was gone | The text stays. The evaluation must be confirmed again | Browser test 09 |

## 4. Do the tests detect mistakes?

20 deliberate errors were put into a temporary copy, one at a time. The first round missed 4 of the 19 errors used then, so the tests were extended. **In the final code, all 20 were detected.**

## 5. Problems during the work

- **One permission covered both reasons at first.** The decision form asks about allergies and restrictions separately, so it was split before the final test run.
- **One app test failed in the first run**, because the temporary copy of the app had no DMS backend folder next to it. With the complete copy it passed.

No existing test was removed or weakened.
