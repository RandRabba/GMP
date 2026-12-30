# GMP: independent verification report

30 December 2026. For the project lead and the reviewers of the project. All evidence uses synthetic data.

## 1. Result

- **The reported score is correct: 68.55 of 94.5 points (72.5%) declared, 65.95 (69.8%) conservative.** It was calculated again from the 45 rows with a separate script. Weights and rubric are the ones of the first audit.
- **Two defects were found in the food preferences (R41) and fixed.** The exchange of unsafe foods (R40) had none.
- **No score changed.**

**How independent this is:** the same assistant wrote the R40 and R41 code and did this audit. To compensate, the central R40 decision was calculated a second time by separate code, and errors were planted on purpose. A review by another person would be stronger evidence.

## 2. Are the two scores justified?

| Check | Result |
|---|---|
| 45 rows, total weight 94.5, same weights as in the first audit | Correct |
| Points per row and totals | Correct |
| Tests named in the rows | All exist, ran and passed: 73 test functions in the normal suites, 35 with DMS code or the emulator |
| Rows with 100% / 60% / 30% / 0% | 23 / 10 / 11 / 1 |

**Judgements a reader may question:**

| Row | Declared | Conservative | Why a stricter reader disagrees |
|---|---|---|---|
| R40 | 60% | 30% | The function is complete, but nobody has decided that GMP should exchange unsafe foods, and no rule exists. With R40 at 30%, the declared score would be 67.95 (71.9%) |
| R41 | 30% | 0% | Decision D8 is open and the app has no screen |
| R11 | 60% | 30% | The project's scope also lists the activity level, which DMS does not collect |
| R32, R34 | 100% | 60% | There are no platform backups and no real alert service |

**"100%" does not mean deployed.** It means proven on this computer, across the real components, with test sign-in. Nothing was ever deployed.

## 3. R40: exchange of an unsafe ingredient

| Requirement | Result | Evidence |
|---|---|---|
| Rules need explicit approval before production use | Holds | `usable_substitutions` in `ML/dms_ml/meal_plan/templates.py`; test_unapproved_substitutions_are_never_used |
| Every rule names a source and an authorized reviewer | Holds. No reviewer is registered, so no rule can be released | test_no_substitution_rule_can_be_released_while_no_reviewer_is_registered |
| Synthetic rules cannot enter production | Holds | The rule contract and the registry refuse to mix the two; the list of production registries is empty |
| Allergy, restriction, food-quality and nutrient checks still apply | Holds | The new food passes the same filter as every planned food; test_otherwise_the_whole_meal_is_dropped_as_before |
| The changed meal is validated again, independently | Holds | `validate_plan` works out the reason again; test_the_validator_recomputes_why_the_food_was_exchanged |
| No exchange when changing one portion is enough | Holds | Separate calculation (below), and a check in `validate_plan` |
| Exactly one ingredient changes | Holds | A meal with two unsafe foods is dropped |
| The confirmed meal is not changed | Holds | test_the_one_food_with_the_patients_allergen_is_exchanged_and_the_plan_is_validated |
| A release never creates or approves rules | Holds | `substitutions` is empty in the release file; test_a_reviewed_substitution_rule_is_released_and_listed checks the empty default |

**Second calculation:** separate code, written only from the rules, decided what should happen to 8,000 random meals: keep, change a portion, exchange or drop. **The engine agreed every time.** 207 of them were exchanges of an unsafe food. A shorter version (1,200 meals) is now a permanent test: `ML/tests/test_preservation_oracle.py`.

| Status | R40 |
|---|---|
| Implemented | Yes |
| Locally tested | Yes, with invented rules |
| Integration tested | Yes, with the DMS code, on both databases, with invented rules |
| Approved | No: decisions U-1 to U-4 are open and no rule exists |
| Deployed | No |

## 4. R41: food preferences

### Defects found and fixed

| Defect | Cause | Fix |
|---|---|---|
| **A preference could cost the patient one of their own confirmed meals.** This happened in 20 of 573 random plans (3.5%) | Avoiding a disliked breakfast changes the day's totals, so the patient's own dinner no longer fitted. The earlier report said that this cannot happen | The plan without preferences now decides where the patient's own meals are. Preferences only order the rest. No meal was lost in about 700 further plans |
| A preference could use up the search limit and so cause a refusal | The search with preferences had to succeed by itself | If it does not succeed, GMP uses the plan without preferences |
| **A patient could receive a list that GMP refused to save again** | A food that had left the food list was still returned | Only foods of the current list are returned |

The first two rows have the same cause and count as one defect. The feature is switched off, so no patient was affected.

### Requirements

| Requirement | Result | Evidence |
|---|---|---|
| One consistent form in the patient data | Holds: `FoodPreferences` in `ML/dms_ml/meal_plan/contracts.py`. GMP stores the values itself and ignores any that arrive from DMS | test_preferences_delivered_with_the_patient_data_are_never_used |
| Cannot override an allergy or restriction | Holds | test_a_liking_never_admits_a_food_the_patient_must_not_eat |
| A disliked food is not treated as unsafe | Holds: it is still used when nothing else fits | test_a_dislike_never_refuses_a_plan_or_breaks_the_variety_rule |
| Does not override the patient's own meals | **Did not always hold; fixed** | test_a_dislike_never_costs_the_patient_one_of_their_own_meals |
| Missing preferences are handled explicitly | Holds: no preference means the same plan as before. GMP does not distinguish "never asked" from "has none" | test_without_preferences_nothing_changes_not_even_a_hash |
| No undocumented behaviour | One product choice needs your confirmation with D8: a dislike counts more than variety between days. The variety limits still hold | test_a_dislike_counts_more_than_variety_from_day_to_day_and_within_a_day |

| Status | R41 |
|---|---|
| Implemented | Partly: storage, interface and ordering. The app has no screen |
| Locally tested | Yes |
| Integration tested | GMP with the DMS code, on both databases. Not from the app |
| Approved | No: decision D8 is open, so it is switched off |
| Deployed | No |

## 5. Clinical safety

- **Nothing clinical changed or was approved.** All 21 release values and all 13 values of the target protocol are still blank.
- **No food list, meal list, policy or category rule is released.** GMP still refuses every real plan request.
- **No documented approval for D3 to D12 was found.**
