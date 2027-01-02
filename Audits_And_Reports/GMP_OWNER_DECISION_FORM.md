# GMP: decision form

For the project lead, the doctor and the nutrition specialist. **Decided by the project lead: D8 and the Arabic names in D5-2 (30 December 2026), and D3-A, D3-R and P18 (2 January 2027). None of this is a clinical approval. Everything else is open, and the form recommends nothing.** Version of 2 January 2027.

**How to use it**

- Write the decision, then your name and role, the date, and the source or evidence (guideline, document, person). A line without all of these does not count.
- Leave a line empty if it is undecided. GMP then refuses instead of guessing.
- "Possible entries" are what the software accepts. **They are technical limits, not advice.**
- Codes D3 to D12 are those of `Documentation/GMP_REMAINING_BLOCKERS.md`. `GMP_DOCTOR_QUICK_DECISION_FORM.md` uses other codes and does not contain D3 to D12; use this form for them.
- Foods, meals, quantities, Arabic names, allergens and restrictions are reviewed in `GMP_FOOD_AND_MEAL_REVIEW_WORKSHEET.xlsx`.

**Who decides:** PL = project lead, DR = doctor, NS = nutrition specialist, DO = data owner, DP = data-protection owner.

## 1. People

| Role | Name | Position or registration | Contact known to the project lead (yes / no) | Date |
|---|---|---|---|---|
| Project lead | | | | |
| Doctor | | | | |
| Nutrition specialist | | | | |
| Reviewer of Arabic names | | | | |
| Data-protection owner | | | | |

**Question for the project lead:** may a named person release foods and meals, or must each be approved by a registered reviewer first? The release tool asks for a registered reviewer only for ingredient substitution rules, while some project documents ask for one for everything.

| Decision | Decided by (name, role) | Date | Source or evidence |
|---|---|---|---|
| ☐ A named person is enough ☐ A registered reviewer for every food and meal | | | |

## 2. Decisions D3 to D12

| Code | Question | Choices | Who | Decision | Decided by (name, role) | Date | Source or evidence |
|---|---|---|---|---|---|---|---|
| D3-A | May **allergies** that a patient entered be used before a doctor has reviewed them? | (a) yes (b) only "I have none" (c) no | DR, PL | (a) yes, at once | Project lead | 2027-01-02 | Written instruction of the project lead. Not a clinical approval: no professional has reviewed it |
| D3-R | The same for **dietary restrictions** | (a) yes (b) only "I have none" (c) no | DR, PL | Not supported in this version. One that is recorded is still respected | Project lead | 2027-01-02 | Written instruction of the project lead. Not a clinical approval: no professional has reviewed it |
| D4 | May GMP calculate nutrition targets with the values of section 4? | (a) yes, one activity factor for everyone (b) yes, with each patient's activity level; DMS must collect it first (c) no, a doctor enters them | DR or NS, PL | | | | |
| D5-1 | Which food data may be used? | (a) Bahrain database, with a written licence (b) USDA only at first (c) another licensed source: name it | PL, NS, DO | | | | |
| D5-2 | Who supplies Arabic names and local dishes? | Name | PL | **Arabic names:** the project lead supplies them. **Local dishes: still open** | Project lead | 2026-12-30 | The project lead reviewed the 58 names (39 foods, 19 meals) as a native speaker; they were drafted with an AI assistant. They are in `ML/data/release/gmp_release_settings_v1.json` |
| D6 | What may medications do? The two values are in section 3 (P16, P17) | (a) only allow or block a plan (b) rules written by a clinician | DR | | | | |
| D7-1 | Which glucose readings are critical, abnormal but controlled, or normal? | Written rule with limits, measurement context and the largest age of a reading | DR | | | | |
| D7-2 | May readings or patterns change future meals? | (a) no (b) yes, by a written rule | DR | | | | |
| D7-3 | A critical reading that was measured **before** the doctor's clearance and arrives later does not undo the clearance | confirm / change | DR | | | | |
| D7-4 | An older critical reading that arrives **after** a normal one opens a new episode | confirm / change | DR | | | | |
| D8 | Are food likes and dislikes part of this version? | (a) yes (b) later | PL | (a) yes | Project lead | 2026-12-30 | Written instruction of the project lead |
| D9 | How long are plans kept, and is there a PDF? | (a) adapt the rule of 20 November (delete after 6 or 3 months, notice 7 days before, PDF) (b) cancel it (c) other | PL, DP | | | | |
| D10 | Does GMP measure results such as HbA1c or adherence? | (a) no (b) later (c) now | PL, DR | | | | |
| D11 | Who chooses the length of a plan? | (a) the patient (b) GMP recommends, by a written rule | PL, DR | | | | |
| D12 | May breakfast, lunch or dinner be left out for a patient? | (a) no (b) yes; DMS must change | DR or NS, PL | | | | |

For D8: GMP stores liked and disliked foods and orders the meals by them; an allergy always comes first. The screen is merged into the DMS app (`b7ad1d5`). The function stays switched off until a food catalogue is released (`Backend/DEPLOYMENT.md`, section 2).

## 3. The 21 blank release values

They go into `ML/data/release/gmp_release_settings_v1.json`. While one is blank, nothing can be released. Section 6 explains how to see the effect of values before you sign.

| Code | Setting | Meaning | Possible entries | Who | Value | Decided by (name, role) | Date | Source or evidence |
|---|---|---|---|---|---|---|---|---|
| P01 | `portion.min_scale` | Smallest portion of a planned meal, as a multiple of the meal's quantities | above 0, up to 1 | NS, DR | | | | |
| P02 | `portion.max_scale` | Largest portion, as a multiple | 1 to 5 | NS, DR | | | | |
| P03 | `portion.scale_step` | Step between two portion sizes | above 0, up to 1 | NS, DR | | | | |
| P04 | `portion.amount_step` | Rounding of each quantity, in grams | above 0, up to 100 | NS, DR | | | | |
| P05 | `portion.min_adjustment` | Smallest change to one item of the patient's own meal, as a multiple | above 0, up to 1 | NS, DR | | | | |
| P06 | `portion.max_adjustment` | Largest change to such an item | 1 to 5 | NS, DR | | | | |
| P07 | `variety.window_days` | Number of days in which repetition is counted | 1 to 90 | NS, PL | | | | |
| P08 | `variety.max_uses_in_window` | How often one meal may appear in these days | 1 to 90 | NS, PL | | | | |
| P11 | `preservation.max_history_meals_per_type` | How many recent own meals are considered for each meal type | 0 to 20 | PL | | | | |
| P12 | `eligible_diabetes_types` | Who may receive a plan | one or more of: type1, type2, gestational, prediabetes, other | DR | | | | |
| P13 | `required_patient_fields` | Data that must be known before a plan | any of: date_of_birth, sex, height, weight; or none | DR | | | | |
| P14 | `require_known_conditions` | Must other medical conditions be known? | yes / no | DR | | | | |
| P15 | `condition_rules` | For each condition: plan normally, or no plan | condition: no_dietary_rule_needed / block; or no rules | DR | | | | |
| P16 | `require_known_medications` | Must medications be known? (D6) | yes / no | DR | | | | |
| P17 | `medication_rule` | A patient who takes medication (D6) | block_when_active / approved_no_rule_needed | DR | | | | |
| P22 | `disclaimers` | Text shown with every plan | one or more sentences | DR, PL | | | | |
| REL-1 | `alternative_energy` | Use the 18 USDA energy values that were calculated by another method? | accept / exclude | NS | | | | |
| REL-2 | `allergen_absence_basis` | What proves that an allergen is absent? none = nothing does; ingredient_level = the food itself, without looking at cross-contact; ingredient_and_cross_contact = both | none / ingredient_level / ingredient_and_cross_contact | DR | | | | |
| REL-3 | `include_draft_template_amounts` | Use meals that contain draft quantities (29 of 51)? | yes / no | NS | | | | |
| REL-4 | `released_by` | Who releases | Name or project role | PL | | | | |
| REL-5 | `released_at` | When | Date and time | PL | | | | |

**Already filled in from the project's requirements or as technical values. Please confirm or correct:**

| Code | Setting | Present value | Who | Confirm or new value | Decided by (name, role) | Date | Source or evidence |
|---|---|---|---|---|---|---|---|
| P09 | `preservation.enabled`: keep the patient's own meals when they fit | yes | PL | | | | |
| P10 | `preservation.accept_estimated_portions`: use portions that were only estimated | no | DR | | | | |
| P18 | `require_known_restrictions`: dietary restrictions must be known | no | DR | no | Project lead | 2027-01-02 | Written instruction of the project lead. Not a clinical approval: no professional has reviewed it |
| P19 | `allow_ambiguous_basis`: use foods whose measurement basis is unclear | no | NS | | | | |
| P20 | `max_candidates_per_slot`: portion sizes tried for each meal (technical) | 8 | PL | | | | |
| P21 | `max_search_steps`: limit of the search (technical) | 200000 | PL | | | | |

## 4. The 13 blank values for nutrition targets

They go into `ML/data/release/gmp_target_protocol_settings_v1.json`. They are needed only if D4 is (a) or (b).

| Code | Setting | Meaning | Possible entries | Who | Value | Decided by (name, role) | Date | Source or evidence |
|---|---|---|---|---|---|---|---|---|
| T01 | `bmr_equation` | Formula for energy at rest | mifflin_st_jeor_1990 / harris_benedict_roza_shizgal_1984 | DR or NS | | | | |
| T02 | `activity_factor` | One factor for every patient | 1.0 to 2.5 | DR or NS | | | | |
| T03 | `bmi_bands` | Change of energy for a BMI range | for each range: BMI from, BMI to, factor above 0.3 up to 1.5, reason; or no ranges | DR or NS | | | | |
| T04 | `carbohydrate` | Carbohydrate target | percent of energy, or grams per day | DR or NS | | | | |
| T05 | `protein` | Protein target | not_targeted; or percent of energy, grams per day or grams per kg of body weight, as range, minimum or maximum, for the day or also for each meal | DR or NS | | | | |
| T06 | `fat` | Fat target | as for protein | DR or NS | | | | |
| T07 | `slot_distribution` | Share of the day for each meal | fractions for breakfast, lunch, dinner and snacks; together 1 | DR or NS | | | | |
| T08 | `tolerance_percent` | Permitted distance from a target | above 0, up to 50 | DR or NS | | | | |
| T09 | `min_age_years` | Youngest patient | 0 to 120 | DR | | | | |
| T10 | `max_age_years` | Oldest patient | 0 to 120 | DR | | | | |
| T11 | `source` | Where these values come from | document, guideline, person and date | DR or NS | | | | |
| T12 | `released_by` | Who releases | Name or project role | PL | | | | |
| T13 | `released_at` | When | Date and time | PL | | | | |

## 5. Unsafe ingredients

Today GMP drops a whole meal when one ingredient is not safe for the patient, for example because of an allergy. The exchange is built and tested with invented rules, but no rule exists, so it never happens. Each rule must state its reasons (U-2) itself, and the new ingredient must pass every check that a planned food passes.

| Code | Question | Choices | Who | Decision | Decided by (name, role) | Date | Source or evidence |
|---|---|---|---|---|---|---|---|
| U-1 | May GMP exchange one unsafe ingredient instead? | (a) no, drop the meal (b) yes, only under an approved rule | NS, DR, PL | | | | |
| U-2 | If (b): for which reasons? | allergy / dietary restriction / both | NS, DR | | | | |
| U-3 | If (b): what must be known about the new ingredient? | Written evidence needed, including cross-contact | NS, DR | | | | |
| U-4 | If (b): who approves each rule? It must be a registered reviewer | Name | PL | | | | |

**Each rule** (only if U-1 is (b); one line for each):

| Replace | With | Quantity of the new ingredient for 1 g of the old one | For which meals | Approved by (name, role) | Date | Source or evidence |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |

## 6. See the effect of values before signing

`python scripts/plan_feasibility.py <experiment.json>` in the folder `ML` counts for how many invented patients a plan is possible with the values you enter. It is an experiment: **a high number does not mean that the values are suitable.** `ML/README.md` explains it.

## 7. Approvals

A signature confirms only the lines that the person filled in above.

| Approval | Name | Role | Date | Signature or document |
|---|---|---|---|---|
| Clinical: D3, D4, D6, D7, D10 to D12, P01 to P06, P10, P12 to P18, P22, REL-2, section 4, section 5, section 8 | | | | |
| Nutrition: D4, D5, D12, P01 to P08, P19, REL-1, REL-3, section 4, section 5 | | | | |
| Project lead: section 1, D3 to D5, D8 to D12, P07 to P09, P11, P20 to P22, REL-4, REL-5, T12, T13, U-1, U-4 | | | | |
| Data protection: D9 | | | | |

## 8. Allergy texts in the patient app

GMP compares the patient's allergy information now with the information that the plan was made from. The project lead accepted the texts below **as drafts**. No doctor has reviewed them. The exact English and Arabic words are in `Patient_App/lib/gmp_allergy.dart`.

| Code | Draft to review | Choices | Who | Decision | Decided by (name, role) | Date | Source or evidence |
|---|---|---|---|---|---|---|---|
| A-1 | The notice above every plan and on the replacement screen | accept / change | DR | | | | |
| A-2 | The allergy information changed after the plan: the text "Do not follow this plan" | accept / change | DR | | | | |
| A-3 | In that case the app hides all meals, also when an allergy was removed | accept / change | DR | | | | |
| A-4 | The change could not be checked: the app shows the meals, with a warning | accept / change | DR | | | | |
| A-5 | No plan because the allergy information is missing or not reviewed: the text | accept / change | DR | | | | |

**After signing:** a developer enters the values, and the tools check them. A signed form releases nothing by itself.
