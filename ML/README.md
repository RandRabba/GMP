# GMP: ML meal-plan library (`dms_ml.meal_plan`)

The engine the GMP Backend imports in-process. Runtime dependencies: **pydantic**, and **tzdata** for time zones (Windows has no time zone data of its own).

## Packages

| Package | Contents |
|---|---|
| `dms_ml/meal_plan/` | Contracts, catalogue and templates, eligibility (allergens, restrictions), portions, preservation of the patient's meals, builder / generator, the independent validator, nutrition targets (`target_protocol.py`), replacement engine, glucose interface, release builder (`release.py`). |

**Not included:** the Bahrain Food Composition Table tooling (`dms_ml/food_data/`, `meal_plan/catalogue_build.py` and its tests and scripts). It is offline only, it is not part of the runtime path, and its data cannot be distributed without written permission. It also depends on the separate DMS recommendation module.

## Other folders

| Folder | Contents |
|---|---|
| `data/` | GMP data only: USDA FoodData Central subsets and source extract, candidate catalogue / templates / policy, category rules, allergen evidence, demo inputs, the release settings file. |
| `scripts/` | Data and release tooling (`build_release.py`, `build_target_protocol.py`, USDA subset builders, allergen evidence, evaluation, demo export). |
| `tests/` | The meal-plan test suites. All fixtures are synthetic. |

## Production settings

**No target protocol is approved (decision D4).** `data/release/gmp_target_protocol_settings_v1.json` is a blank form; `build_target_protocol.py` checks it and writes the protocol file.

**No production release values are set.** In `data/release/gmp_release_settings_v1.json`, every clinical value and choice is `null`, so production requests are refused until the project owner supplies them. **The Arabic names are filled in:** `arabic_names` holds the names of all 54 candidate foods and 34 draft meals, supplied by the project lead (decision D5-2); `tests/test_arabic_names.py` compares them with the supplied list. They release nothing. Two parts are optional and empty: `dietary_attributes` (what is not stated is unknown) and `substitutions` (ingredient substitution rules; each needs a source and a registered reviewer, and none is registered; a rule replaces a food that the patient must not eat only if its `uses` name `allergen` or `dietary_restriction`, and by default it does not). Every Arabic name and dietary attribute must name one of the file's `sources` with its version and licence, and an attribute that contradicts the release's allergen evidence refuses the release.

**54 candidate foods from two USDA releases.** 41 come from Foundation Foods and 13 from SR Legacy, which was last released in April 2018 and is not updated. The 15 foods added after the first 39 are unreviewed, and none is released until its food review is approved, whatever its source. **34 draft meals:** the first 19, and 15 local meals in files of their own. Thirteen of these use the added foods and so cannot be released yet either; RCP-0109 and SNK-0111 use only the first 39 foods and follow the release settings. **Withdrawn:** the fava beans and their meal; no release, plan or replacement contains them (`dms_ml/meal_plan/withdrawn.py`). **Allergen evidence:** one file for the first 39 foods and one for the 15 added foods, both candidates: [source, foods and limits](../Audits_And_Reports/GMP_SR_LEGACY_CANDIDATE_SOURCE.md).

## Prepare approvals

These tools approve nothing and change no data of the library.

- **What would these values do?** `python scripts/plan_feasibility.py data/experiments/feasibility_example_v1.json --out <new file.json>` counts for how many invented patients a complete, validated plan is possible. Copy the example to try other values. They stay marked `EXPERIMENTAL - NOT APPROVED`, and a high count does not make them suitable.
- **Review of foods and meals:** `../Audits_And_Reports/GMP_FOOD_AND_MEAL_REVIEW_WORKSHEET.xlsx`. `python scripts/food_meal_worksheet.py check <file>` finds changed data and incomplete reviews; `export` writes the approved names and restrictions for the release form. Both need `openpyxl==3.1.5`; without it their tests are skipped.
- **Decisions and values:** `../Audits_And_Reports/GMP_OWNER_DECISION_FORM.md`. A test checks that it asks for every blank value.

## Run the tests

```
pip install -c ../Backend/constraints.txt pydantic pytest tzdata
python -m pytest tests
```

Result on 2 January 2027: 1071 passed, 0 failed, 3 skipped. One skipped test needs the separate DMS recommendation module, and two need the Bahrain food table. More tests are skipped without the USDA zip (`DMS_USDA_SR_LEGACY_ZIP`) or the System Backend (`DMS_SYSTEM_BACKEND_DIR`).

**Note:** the DMS glucose-prediction models and datasets live in the separate DMS ML repository and are not part of GMP.
