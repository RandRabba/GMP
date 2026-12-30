# GMP Task 10: engineering push to 75%

29 and 30 December 2026. All patients, protocols and foods in the tests are synthetic. This report measures engineering, not clinical readiness.

## 1. Executive result

**75% was not reached. The score is unchanged: 71.6% declared, 69.8% conservative.**

- **Defects were found and fixed** in how GMP reads and uses approved values. Before, some wrong values were accepted and failed only when a patient asked for a plan.
- **No requirement was promoted.** The fixes make R06, R08 and R11 more reliable, but these requirements still use invented values.
- **75% is not possible inside GMP alone.** Every open requirement needs a push, a decision, approved data, a real service or a change in DMS (section 5).

## 2. Starting and ending weighted scores

The 45 requirements, their weights (94.5 in total) and the scoring rules are unchanged.

| | Start | End | Missing to 75% (70.875) | Missing to 80% (75.6) |
|---|---|---|---|---|
| Declared | 67.65 = 71.6% | **67.65 = 71.6%** | 3.225 points | 7.95 points |
| Conservative | 65.95 = 69.8% | **65.95 = 69.8%** | 4.925 points | 9.65 points |

The difference is 1.7 points:

| Requirement | Declared | Conservative | Points | Reason |
|---|---|---|---|---|
| R11, targets without a doctor | 60% | 30% | 0.9 | The project's scope lists the activity level, which DMS does not collect |
| R32, backup | 100% | 60% | 0.4 | No platform backup exists |
| R34, monitoring | 100% | 60% | 0.4 | The alerts went to a local stand-in |

## 3. Implementation changes

### Defects fixed in the approved values (R06, R08, R11)

| # | Before | Now | Code |
|---|---|---|---|
| 1 | "Yes", "1.2" as text, or `true` instead of a number was accepted and silently converted | Refused, with the name of the value | `ML/dms_ml/meal_plan/contracts.py`, `policy.py` |
| 2 | Some protocol settings passed the tool and failed later for every patient: an unknown meal name, a date without a time zone, a name that is too long | The tool refuses them | `ML/dms_ml/meal_plan/target_protocol.py`, `ML/scripts/build_target_protocol.py` |
| 3 | Generation and the separate validation recognised an approved protocol by its name and version only. (The service already checked the file's SHA-256 when loading it) | Both also compare the SHA-256 of its content. Every plan stores this value | `ML/dms_ml/meal_plan/targets.py`, `validator.py` |
| 4 | A protocol whose name marks it as a test could be registered for production | Never accepted as released | `ML/dms_ml/meal_plan/target_protocol.py` |
| 5 | A protocol that gives an impossible amount, such as 0 g, caused an unhandled error | A clear refusal, `targets_not_usable` | `ML/dms_ml/meal_plan/target_protocol.py` |
| 6 | A height or weight dated in the future was used for the calculation | A clear refusal, `patient_data_invalid`. One day of margin is allowed for time zones | `ML/dms_ml/meal_plan/target_protocol.py` |
| 7 | The release tool stopped with a program error on some wrong files, and turned a disclaimer given as plain text into single letters | It lists every wrong value by name and writes nothing. Future dates are refused | `ML/dms_ml/meal_plan/release.py`, `ML/scripts/build_release.py` |

No threshold, target, approval or safety rule was changed. The forms in the repository are still blank, and the tools still refuse them.

### Observability

GMP now counts refused target calculations by reason: `gmp_target_calculations_refused_total` (`Backend/app/gmp/meal_plans/metrics.py`, `orchestrator.py`). It contains no patient data. No alert uses it yet.

### Tests that failed at certain hours

2 browser tests and 15 app tests failed at 21:16 UTC. They combined this computer's date with the time zone Asia/Bahrain, where it was already the next day. GMP refused the date correctly; the tests were wrong. On GitHub they would have failed every day from 21:00 to 24:00 UTC. They were changed to use Bahrain's date (`Backend/integration/gmp_live_screens_test.dart`, `Doctor_Hold_Dashboard/browser_tests/hold-page.browser.mjs`, `Patient_App/check_integration.py`). **This correction was incomplete:** the app's tests failed again after midnight, because Windows reads the time zone name `Asia/Bahrain` as UTC. Task 11 corrected it.

### Error in a document

The row for decision D12 said that breakfast, lunch and dinner are always planned. In fact, GMP plans the meals that the patient's targets contain. The document was corrected; the code was not changed, and D12 stays open.

## 4. Requirements promoted

**None.** The new evidence strengthens these requirements at their present rating:

| ID | Rating | New evidence |
|---|---|---|
| R08, R11 | 60% | Every type of rule was checked against separate arithmetic in 36 combinations. The limits of BMI bands, ages and protocol values were checked on both sides. Five errors put into a temporary copy of the code were all detected |
| R06 | 60% | 11 kinds of wrong release settings are named, and nothing is written |
| R34 | 100% | The new counter |

R08 and R11 are not complete: decision D4 is open, and DMS does not collect the activity level.

## 5. Requirements investigated but not promoted

"In GMP alone?" means: can the rating rise without anything from outside?

| ID | Requirement | Weight | Rating | Points missing | What is missing | In GMP alone? | Evidence for the next rating |
|---|---|---|---|---|---|---|---|
| R01 | Plans of 7 to 90 days | 3 | 60% | 1.2 | An approved release with many more meals | No | All four lengths with approved data |
| R04 | Portions | 2 | 60% | 0.8 | 6 approved values | No | Integration run with these values |
| R05 | Variety | 1 | 60% | 0.4 | 2 approved values | No | The same |
| R06 | Real patients without an approval step | 3 | 60% | 1.2 | 21 release settings and a registered reviewer | No | A registered release that produces a plan |
| R08 | Age, sex, height, weight, BMI | 2 | 60% | 0.8 | Approved protocol (D4); perhaps the activity level | No | Integration run with the registered protocol |
| R09 | Medications | 1 | 30% | 0.7 | Medication rule (D6); a "no medication" answer in DMS | No | The rule, tested across both backends |
| R10 | Glucose patterns | 2 | 30% | 1.4 | Definition of critical readings and patterns (D7); events sent by DMS | No | A DMS reading that causes a new plan |
| R11 | Targets without a doctor | 3 | 60% | 1.2 | As R08 | No | As R08 |
| R15 | Approved foods | 3 | 30% | 2.1 | Approval, more foods and local foods (D5) | No | A registered food list |
| R16 | Approved meals | 3 | 30% | 2.1 | More meals, confirmed by a specialist | No | A registered meal list |
| R17 | Arabic names | 2 | 30% | 1.4 | Names from an approved source (D5) | No | Real names in an integrated plan |
| R18 | Bahrain food database | 1 | 30% | 0.7 | Licence | No | An import of the real file |
| R21 | Allergens | 3 | 30% | 2.1 | Allergen evidence for real foods | No | Real foods, filtered with this evidence |
| R22 | Dietary restrictions | 2 | 30% | 1.4 | Restriction data for real foods | No | The same |
| R23 | Allergies entered by patients | 3 | 60% | 1.2 | Decision D3. Both answers already work | No | The recorded decision |
| R30 | "Too many requests" message | 0.5 | 30% | 0.35 | The prepared patch in the DMS app | No | The app's tests with the patch applied |
| R31 | Firestore | 3 | 60% | 1.2 | A non-production Firebase project | No | The storage tests against it |
| R33 | Deployment | 2 | 0% | 2.0 | Hosting, address and secrets | No | A hosted test system |
| R37 | CI | 2 | 60% | 0.8 | A push | No | A green run on GitHub |
| R38 | App on a device with real sign-in | 2 | 30% | 1.4 | Hosting, real sign-in and a phone | No | A recorded run on a phone |
| R40 | Ingredient substitution | 2 | 30% | 1.4 | Decision on unsafe ingredients; approved rules | No | The approved rules in an integrated plan |
| R41 | Food preferences | 1 | 0% | 1.0 | Decision D8 | No | The decision, then the function and its tests |

- **The Points column adds up to 26.85,** the full gap to 100%.
- **R17, R21 and R22 stay at 30%.** They got this rating because the function works and the real data are missing. More tests with invented data do not change that.
- **R23:** the function is ready, but it stays switched off until D3 is decided.

## 6. Test commands and results

The rows overlap. Do not add them up. A skipped test is not a passed test.

| Suite | Passed | Failed | Skipped | At the start |
|---|---|---|---|---|
| Backend, Python 3.12 and 3.13 (each) | 2,081 | 0 | 251 | 2,080 / 0 / 251 |
| Engine, Python 3.12 and 3.13 (each) | 517 | 0 | 7 | 433 / 0 / 7 |
| Firestore emulator | 193 | 0 | 0 | 193 |
| Cross-backend, SQLite and emulator (each) | 72 | 0 | 0 | 72 |
| Patient app screens, live local servers | 67 | 15 | 0 | 82 |
| Doctor's hold page in Microsoft Edge | 13 | 0 | 0 | 13 |
| Dart analyzer | no issues | | | no issues |
| Workflow check with actionlint | no errors | | | no errors |

**New: 85 test cases** (84 engine, 1 backend).

**The 15 failures** come from the tests' clock, not from GMP or the app. After the correction in Task 11, all 82 pass.

**Other failures during this task:**

- 82 backend cases (1 failed, 81 could not start) after change 4. The test data used a protocol name that is reserved for tests. The data was corrected, not the rule.
- The 17 date failures described in section 3.

**Not run:** the Android virtual device (4 of 4 earlier on 29 December; the app was not changed), GitHub Actions, the container build, real Firebase, a physical phone.

```
cd Backend
python -m pytest tests                                              # PYTHONPATH=../ML
python -m pytest tests/test_gmp_meal_plans_firestore.py tests/test_gmp_firestore_timeouts.py \
    tests/test_gmp_production_engineering_firestore.py              # FIRESTORE_EMULATOR_HOST=127.0.0.1:<port>
python integration/run_dms_integration.py --dms-dir <DMS copy>/backend --ml-dir ../ML --out <folder>
#   again with FIRESTORE_EMULATOR_HOST for the emulator
#   with --skip-scenarios and --patient-app <DMS copy>/patient_interface, or --dashboard <DMS copy>/doctor_dashboard
cd ../ML
python -m pytest tests
cd ..
python Patient_App/check_integration.py --app <DMS copy>/patient_interface --analyze
actionlint .github/workflows/ci.yml
git diff --check
```

The changed test files were run alone first. The suites were then split into parts that ran at the same time.

## 7. Remaining blockers and required approvals

| Action | Who | Requirement |
|---|---|---|
| Commit to a new branch, push it to the **public** repository and open a pull request | Project lead | R37 |
| Apply `Patient_App/patches/optional_rate_limit_429.patch` in the DMS app | Project lead, DMS team | R30 |
| Decide D3: may allergies entered by patients be used without a doctor's review? | Doctor, project lead | R23 |
| Create a non-production Firebase project | Project lead | R31 |
| Choose the hosting and provide a test phone | Project lead | R33, R38 |
| Fill in and approve the release settings and the target protocol form (D4) | Doctor, nutrition specialist | R04, R05, R06, R08, R11 |
| Approve foods, meals, Arabic names, and allergen and restriction data (D5) | Nutrition specialist, project lead | R01, R15 to R18, R21, R22 |
| Decide D6 (medications), D7 (glucose), D8 (preferences) and unsafe ingredients | Doctor, nutrition specialist, project lead | R09, R10, R40, R41 |

## 8. Repository integrity

- GMP: branch `main`, HEAD `bc35533b76ec4aa323e3814d39425c32f7e15c18`, as at the start. Nothing was staged, committed, pushed or deployed.
- All 365 files from the start still exist. The working tree has 61 modified and 44 new files, from all tasks.
- The production registries are empty. `git diff --check` is clean.
- DMS-Backend: HEAD `8dfa3099008bc999409c3e388534318bff882bbc`, the same Git status, and the same SHA-256 for all 735 tracked files.

**Changed in Task 10:**

- Engine: `contracts.py`, `policy.py`, `release.py`, `target_protocol.py`, `targets.py`, `validator.py` in `ML/dms_ml/meal_plan/`; `build_release.py`, `build_target_protocol.py` in `ML/scripts/`
- Backend: `metrics.py`, `orchestrator.py` in `Backend/app/gmp/meal_plans/`
- Tests: `test_target_protocol.py`, `test_release.py` in `ML/tests/`; `test_gmp_calculated_targets.py`, `test_gmp_cross_backend_scenarios.py`, `test_gmp_release_integrity.py`, `test_gmp_release_strict_json.py` in `Backend/tests/`; and the three files named under "Tests that failed at certain hours"
- Guides and reports: `Backend/TESTING.md`, `Backend/DEPLOYMENT.md`, and seven of the eight documents in `SUBMISSION_2026-12-29/` (not the traceability table)

**New in Task 10:** this report.

## 9. Shortest route to 75%, then 80%

These points are not earned yet. Each step must be tested before its points count.

| Step | Requirements | Points | Declared total | Conservative total |
|---|---|---|---|---|
| 1. Push, so that CI runs | R37 | 0.8 | 72.4% | 70.6% |
| 2. Apply the prepared patch in the DMS app | R30 | 0.35 | 72.8% | 71.0% |
| 3. Decision D3 | R23 | 1.2 | 74.1% | 72.3% |
| 4. Storage tests on a non-production Firebase project | R31 | 1.2 | **75.3%** | 73.5% |
| 5. Hosting, real sign-in and a phone | R33, R38 | 3.4 | 78.9% | **77.1%** |
| 6. Approved release values and target protocol | R04, R05, R06, R08, R11 | 4.4 (conservative 5.3) | **83.6%** | **82.8%** |

- **75% declared needs steps 1 to 4.** The conservative score passes 75% with step 5 or step 6.
- **80% needs step 6,** the approved values.
