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
| **D5-2** (names only) | The project lead supplies the Arabic names of the foods and meals. Local dishes are still open. |
| **D8 = (a)** | Food likes and dislikes are part of this version. They only change the order of meals. |

Open decisions (the rest of D3–D12) and every remaining blocker are listed in [`Audits_And_Reports/GMP_REMAINING_BLOCKERS.md`](Audits_And_Reports/GMP_REMAINING_BLOCKERS.md); [`Documentation/GMP_REMAINING_BLOCKERS.md`](Documentation/GMP_REMAINING_BLOCKERS.md) is the earlier list.

## Status

**Measured on 31 December 2026 over 45 weighted requirements** ([ledger](Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md); the [matrix](Audits_And_Reports/SUBMISSION_2026-12-29/GMP_VERIFIED_ENGINEERING_MATRIX.md) of the submission is older and shows 75.0%):

| Measure | Value |
|---|---|
| Verified engineering completion | 77.2% |
| Conservative result (stricter rating of backup, monitoring, hosting, nutrition targets and ingredient exchange) | 74.2% |
| Requirements with passing tests | 82.0% |
| Integration verified (synthetic data; locally, R37 on GitHub Actions, R31 on a Firestore test project) | 56.6% |
| Deployment verified (complete and running; the short hosted test is described below) | 0% |

**CI:** [GitHub Actions run 52766873999](https://github.com/RandRabba/GMP/actions/runs/52766873999), commit `2c5ce69`: all 9 jobs green (result reported by the project lead). **15 worksheet tests were skipped in that run**, because `openpyxl` was not installed.
**The later changes are covered by a second run:** [GitHub Actions run 52782371084](https://github.com/RandRabba/GMP/actions/runs/52782371084) (CI run 4), commit `5c7bdf2`: all 9 jobs green. That commit contains them: `openpyxl` is installed for the 15 worksheet tests, the storage failure tests also cover `update`, and the access rule tests are part of CI. The number of skipped tests in that run was not read from its log.

**Firestore (R31):** tested on `gmp-verification-test`, a dedicated non-production project, with synthetic data and commit `5c7bdf2` (result reported by the project owner). The first run had 8 failures, because the indexes were not ready. The second, without a code change, had 15 passed and 0 skipped ([record](Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md), section 4). **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**

**"Too many requests" in the app (R30):** proven: the merged app (DMS commit `9140bfb`) against a local GMP server with the default limits, with synthetic data ([record](Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md), section 5). **CI for this change is green:** [GitHub Actions run 52808451275](https://github.com/RandRabba/GMP/actions/runs/52808451275) (CI run 6), commit `b48808d`: all 9 jobs, including the patient app job with this test, in 4m 27s. A physical phone and a hosted server were not tested.

**Arabic names (R17) and food preferences (R41):** built and tested on one computer, with synthetic patients and a synthetic release ([record](Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md), section 6). All 54 candidate foods and 30 draft meals have an Arabic name; 15 of the foods and 11 local meals were added on 2 January 2027. A name is not an approval. One food and one meal with fava beans are withdrawn and never offered. The preferences screen is merged in DMS (`b7ad1d5`), and GMP is tested against that commit on one computer. Both are rated 60%. [GitHub Actions run 52837700141](https://github.com/RandRabba/GMP/actions/runs/52837700141) (CI run 10), commit `0dd8111`: all 9 jobs green in 5m 15s, still against DMS `9140bfb`. **CI against `b7ad1d5` is green:** [GitHub Actions run 52859088987](https://github.com/RandRabba/GMP/actions/runs/52859088987) (CI run 13), commit `e352174`: all 9 jobs green (reported by the project owner). **No catalogue is released, and the function is switched off.**

**Allergy notice:** when the patient's allergies change after a plan was made, the app hides the meals and says that the plan must not be followed. It is merged in DMS (`fd4c18e`), and GMP is tested against that commit on one computer, with synthetic data ([record](Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md), section 9). **CI against `fd4c18e` is green:** pull request 2, commit `e80137c`: 9 checks green, merged as `6f976d0` (reported by the project owner). On 2 January 2027 the notice was also tested on one real phone, with a test sign-in, local servers and synthetic data (section 10). The texts, and hiding the meals, still need a doctor's review. No score changed.

**Plans for patients with an allergy:** built and tested on one computer, with synthetic patients and synthetic approvals ([record](Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md), section 12). The 15 added foods have candidate allergen evidence, and after a changed allergy GMP can make a new plan of the same length from today (`POST /gmp/meal-plans/renew`). **Not usable yet:** the app does not call it, DMS still holds an unreviewed allergy back ([what DMS needs](Backend/integration/DMS_INTERFACES.md)), and no food is approved. The project lead decided this on 2 January 2027; no professional has reviewed it. No score changed.

**Hosting (R33):** GMP and a DMS test copy ran on Render Free for a short time on 31 December 2026, with synthetic accounts: 15 PASS, 0 FAIL, 1 NOT RUN ([record](Audits_And_Reports/GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md), section 8; [unedited report](Audits_And_Reports/staging-report-20261231-004127.json)). R33 is rated 60%, conservatively 30%. **This was not production, not a load test, not a phone test and not a clinical release.** The check that one patient cannot see another patient's plan was not run, because nothing is released. Both services were deleted afterwards.

Start with the [executive summary](Audits_And_Reports/SUBMISSION_2026-12-29/GMP_EXECUTIVE_SUMMARY.md). Older documents contain
other percentages (60.9% over 38 requirements, 47.2% with a formula that includes clinical approval); they are history.

**Not production-ready:** GMP is not hosted now, and real patients cannot yet receive plans (see the blockers document).

## Data and licences

- **Food composition data:** USDA FoodData Central (public domain): 41 candidate foods from Foundation Foods and 13 from SR Legacy, which was last released in 2018 ([added foods, local meals, source and limits](Audits_And_Reports/GMP_SR_LEGACY_CANDIDATE_SOURCE.md)). No food or meal is approved.
- **The Bahrain Food Composition Table is not included.** It is not distributed without written permission. The reader code exists, but the data is excluded.
- **All patients, readings and plans in the tests are synthetic.** No real patient data is included.

## Running the tests

| Component | Command |
|---|---|
| ML | `cd ML && pip install -c ../Backend/constraints.txt pydantic pytest tzdata && python -m pytest tests` |
| Backend | `cd Backend && pip install -r requirements.txt -c constraints.txt && PYTHONPATH=../ML python -m pytest tests` |

Windows commands, the Firestore emulator and the integration tests: `Backend/TESTING.md`.

The patient-app and dashboard files are meant to be placed into `patient_interface/` and `doctor_dashboard/`; see their READMEs.
