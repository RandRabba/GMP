# GMP: Generate My Plan

GMP generates a personalised meal plan for a person with diabetes for **7, 14, 30 or 90 days**:
breakfast, lunch, dinner and snacks for every day of the plan.

- Every plan is validated independently before the patient sees it. Nutrition targets are checked, allergens are excluded, and a missing value is never treated as zero.
- The patient can replace a meal; the whole new plan is checked and validated again.
- **There is no doctor approval of plans or replacements.** A doctor is involved in one case only: the medical safety stop described below.

GMP is the meal-plan component of the DMS (Diabetes Management System) graduation project; DMS has its own repository. It is a **separate backend** that talks to the DMS System Backend only through authenticated APIs.

## Folder structure

| Folder | Contents |
|---|---|
| [`Backend/`](Backend/) | GMP Backend (FastAPI): plan requests, storage and history, meal replacement, the glucose safety hold, doctor hold endpoints, rate limiting, preflight checks. Tests included. |
| [`ML/`](ML/) | `dms_ml.meal_plan`: the generator, validator, nutrition targets, allergen and restriction rules, replacement engine, release builder; food data (USDA) and meal templates; tests. |
| [`Patient_App/`](Patient_App/) | The GMP screens and client of the Flutter patient app (`patient_interface/`), plus a patch with the app's integration hooks. |
| [`Doctor_Hold_Dashboard/`](Doctor_Hold_Dashboard/) | The doctor's **Critical Glucose Hold** page for the DMS doctor dashboard (`doctor_dashboard/`): view, history, evaluation and clearance only. |
| [`Documentation/`](Documentation/) | The current scope and decisions, the requirement completion matrix, the implementation report, the blockers and the test results. |
| [`Audits_And_Reports/`](Audits_And_Reports/) | Earlier audits, phase reports and review packages (project history). |

## Architecture

```
Patient app (Flutter) ──Firebase ID token──▶ GMP Backend ──in-process──▶ dms_ml.meal_plan
Doctor dashboard ───────Firebase ID token──▶ GMP Backend   (hold view / clear only)
GMP Backend ◀──service assertion──▶ DMS System Backend      (patient-data bundle, doctor link check,
                                                             glucose classification events)
```

- The two backends are separate.
- There is no shared database and no direct database access between them.

## Confirmed scope decisions

| Decision | What it means |
|---|---|
| **D2 = (a)** | A critical glucose event triggers **exactly one** plan regeneration. If readings stay critical, new plan generation is suspended (a Critical Glucose Hold) until the patient's linked doctor evaluates the patient and clears the hold with a written decision reference. This is a medical safety stop, not an approval workflow. |
| **D1 = (b)** | The doctor dashboard includes **only** the hold view / history / clearance. There is no assessment preview, no view of plans or replacements, and no target, allergy, restriction, plan or replacement approval screen. |
| **Replacements** | Meal replacements are blocked **only while a Critical Glucose Hold is active**. An open glucose episode alone does not block them. |

Open decisions (D3–D12) and every remaining blocker are listed in [`Documentation/GMP_REMAINING_BLOCKERS.md`](Documentation/GMP_REMAINING_BLOCKERS.md).

## Status

**Measured on 30 December 2026 over 45 weighted requirements** ([matrix](Audits_And_Reports/SUBMISSION_2026-12-29/GMP_VERIFIED_ENGINEERING_MATRIX.md)):

| Measure | Value |
|---|---|
| Verified engineering completion | 73.4% |
| Conservative result (stricter rating of backup, monitoring and nutrition targets) | 70.6% |
| Requirements with passing tests | 76.2% |
| Integration verified (synthetic data; locally, and R37 on GitHub Actions) | 52.9% |
| Deployment verified | 0% |

**CI:** [GitHub Actions run 52766873999](https://github.com/RandRabba/GMP/actions/runs/52766873999), commit `2c5ce69`: all 9 jobs green (result reported by the project lead). **15 worksheet tests were skipped in that run**, because `openpyxl` was not installed.
**The later changes have been verified locally but are not covered by GitHub Actions run 52766873999, which verifies commit `2c5ce69` only.** These later changes require a subsequent green CI run; pushing them is not enough. They are: the 15 worksheet tests now run, the storage failure tests also cover `update`, and the access rule tests are added to CI.

Start with the [executive summary](Audits_And_Reports/SUBMISSION_2026-12-29/GMP_EXECUTIVE_SUMMARY.md). Older documents contain
other percentages (60.9% over 38 requirements, 47.2% with a formula that includes clinical approval); they are history.

**Not production-ready:** GMP is not deployed, and real patients cannot yet receive plans (see the blockers document).

## Data and licences

- **Food composition data:** USDA FoodData Central (public domain).
- **The Bahrain Food Composition Table is not included.** It is not distributed without written permission. The reader code exists, but the data is excluded.
- **All patients, readings and plans in the tests are synthetic.** No real patient data is included.

## Running the tests

| Component | Command |
|---|---|
| ML | `cd ML && pip install -c ../Backend/constraints.txt pydantic pytest tzdata && python -m pytest tests` |
| Backend | `cd Backend && pip install -r requirements.txt -c constraints.txt && PYTHONPATH=../ML python -m pytest tests` |

Windows commands, the Firestore emulator and the integration tests: `Backend/TESTING.md`.

The patient-app and dashboard files are meant to be placed into `patient_interface/` and `doctor_dashboard/`; see their READMEs.
