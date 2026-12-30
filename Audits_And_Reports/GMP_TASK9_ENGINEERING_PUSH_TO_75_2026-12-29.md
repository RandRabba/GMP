# GMP Task 9: engineering push to 75%

29 December 2026. All patients, protocols and foods in the tests are synthetic. This report measures engineering, not clinical readiness.

## 1. Executive summary

**75% was not reached. The declared score rose from 70.6% to 71.6%, and the conservative score stays at 69.8%.**

- **One requirement advanced:** R11, nutrition targets without a doctor, from 30% to 60% (+0.9 points).
- **Two missing functions were built:** protein and fat targets, and a tool that turns approved target values into the file GMP reads.
- **No other open requirement can advance inside GMP.** Each one needs a decision, approved data, a change in DMS, a real service or a push.

## 2. Verified starting score

| | Points | Percent |
|---|---|---|
| Declared | 66.75 of 94.5 | 70.6% |
| Conservative | 65.95 of 94.5 | 69.8% |

The difference of 0.8 points is R32 (backup) and R34 (monitoring), at 0.4 each. Both work in GMP and passed drills with the System Backend. The declared score counts them as 100%. The conservative score counts them as 60%, because no platform backup exists and the alerts went to a local stand-in.

## 3. Engineering work completed

**Protein and fat targets** (`ML/dms_ml/meal_plan/target_protocol.py`). Decision D4 includes protein and fat, but a protocol could set only energy and carbohydrate. A protocol can now contain a rule for each:

- as a share of the energy, as grams per day, or as grams per kg of body weight;
- as a range, a minimum or a maximum;
- for the day only, or for every meal as well.

No value has a default. Amounts that cannot add up to the energy target are refused. A nutrient without a rule is not targeted, as before. Fibre was left out, because the decision documents propose no separate fibre target.

**Form and tool for the approved values** (`ML/data/release/gmp_target_protocol_settings_v1.json`, `ML/scripts/build_target_protocol.py`). Before, there was no way to create the protocol file except by writing it by hand.

- Every value to be decided is blank, and the tool lists each one that is missing.
- It refuses unknown names, wrong values and contradictions, and never overwrites a file.
- Its output is used only after somebody registers it in the code.

**Defects:** none was found in the existing behaviour. The error message for a wrong protocol file now names the correct tool.

## 4. Requirements advanced

| ID | Weight | Before | After | Points before | Points after | Evidence |
|---|---|---|---|---|---|---|
| R11 | 3 | 30% | 60% | 0.9 | 1.8 | `ML/tests/test_target_protocol.py` (21 new cases) and `test_h6_approved_protein_and_fat_rules_reach_the_plan_through_the_protocol_file` with the System Backend, on SQLite and the emulator |

**Why 60%:** the rubric gives 60% to a function that is "built and tested, but with synthetic data only". R08 has this rating with the same open decision.

**Why the conservative score keeps 30%:** the project's scope also lists the activity level, and DMS does not collect it. GMP uses one factor for all patients. D4 allows that option, but nobody has chosen it yet.

## 5. Requirements not advanced

| ID | Weight | Score | Points to gain | What was checked | Exact blocker |
|---|---|---|---|---|---|
| R01 | 3 | 60% | 1.2 | All four lengths work with invented values | Approved release; many more meals |
| R04 | 2 | 60% | 0.8 | Complete | 6 approved portion values |
| R05 | 1 | 60% | 0.4 | Complete | 2 approved variety values |
| R06 | 3 | 60% | 1.2 | Complete | 21 blank release settings; a registered reviewer |
| R08 | 2 | 60% | 0.8 | Complete with one activity factor | Approved protocol (D4) |
| R09 | 1 | 30% | 0.7 | There is no rule to build | Medication rule (D6); DMS cannot state "no medication" |
| R10 | 2 | 30% | 1.4 | Regeneration and hold work | Definition of critical readings and patterns (D7); DMS must send events |
| R15 | 3 | 30% | 2.1 | 39 candidate foods | Approval, more and local foods (D5) |
| R16 | 3 | 30% | 2.1 | 19 draft meals | More meals with amounts confirmed by a specialist |
| R17 | 2 | 30% | 1.4 | No food or meal in the repository has an Arabic name | Names from an approved supplier (D5) |
| R18 | 1 | 30% | 0.7 | Reader and review steps work with invented records | Licence |
| R21 | 3 | 30% | 2.1 | The filter works | Allergen evidence for real foods |
| R22 | 2 | 30% | 1.4 | The filter works, also across both backends | Restriction data for real foods |
| R23 | 3 | 60% | 1.2 | Both answers to D3 work | Decision D3 |
| R30 | 0.5 | 30% | 0.35 | Patch and test are ready | The patch must be applied in the DMS app |
| R31 | 3 | 60% | 1.2 | Everything passes on the emulator | A real, non-production Firestore project |
| R33 | 2 | 0% | 2.0 | No container program is installed on this computer | Hosting, address and secrets |
| R37 | 2 | 60% | 0.8 | Workflow valid; its test suites pass here | A green run on GitHub, which needs a push |
| R38 | 2 | 30% | 1.4 | The app works on a virtual device with test sign-in | Hosting, real sign-in and a phone |
| R40 | 2 | 30% | 1.4 | Unsuitable ingredients can be exchanged under a rule | Decision on unsafe ingredients; approved rules |
| R41 | 1 | 0% | 1.0 | Nothing exists | Decision D8 |

- **R17, R21 and R22 were not raised to 60%.** They got 30% because the function works and the real data are missing. More tests with invented data do not change that.
- **R29** is already at 100%. Its missing physical phone and real sign-in are counted under R38.

## 6. Tests

The rows overlap. Do not add them up.

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| Backend, Python 3.12 and 3.13 (each) | 2,080 | 0 | 251 |
| Engine, Python 3.12 and 3.13 (each) | 433 | 0 | 7 |
| Firestore emulator, with backup and failure tests | 193 | 0 | 0 |
| Cross-backend, SQLite and emulator (each) | 72 | 0 | 0 |
| Patient app screens, live local servers | 82 | 0 | 0 |
| Doctor's hold page in Microsoft Edge | 13 | 0 | 0 |
| Dart analyzer | no issues | | |
| Workflow check with actionlint | no errors | | |

**Three tests failed once** while five suites ran at the same time: two on the emulator and one in the browser. Each emulator test then passed 5 of 5 times, and all three suites passed completely with less load. The table shows those complete runs. The likely cause is the 10-second storage limit on an overloaded computer. This is not proven.

**Not run:** the Android virtual device (4 of 4 earlier the same day; no app file changed), GitHub Actions, the container build, real Firebase, a physical phone.

**Skipped tests** need the emulator or the System Backend (they have their own rows), or data that is not in this repository.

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
```

The suites were split into parts that ran at the same time.

## 7. Weighted score before and after

| | Before | Change | After |
|---|---|---|---|
| Declared points | 66.75 | +0.9 (R11) | **67.65 of 94.5** |
| Conservative points | 65.95 | 0 | **65.95 of 94.5** |
| Integration verified | 48 (23 of 45) | 0 | 48 = 50.8% (23 of 45) |
| Requirements with passing tests | 67 (31 of 45) | +3 (R11) | 70 = 74.1% (32 of 45) |

## 8. Declared final score

**71.6%** (67.65 of 94.5).

## 9. Conservative final score

**69.8%** (65.95 of 94.5). R32 and R34 count as 60%, and R11 as 30%.

## 10. Remaining to 75% (70.875 points)

**Declared: 3.225 points. Conservative: 4.925 points.** The shortest route for the declared score:

| Step | Requirement | Points | Total |
|---|---|---|---|
| 1. Push, so that CI runs | R37 | 0.8 | 72.4% |
| 2. Apply the prepared patch in the DMS app | R30 | 0.35 | 72.8% |
| 3. Decision D3 | R23 | 1.2 | 74.1% |
| 4. Storage tests on a non-production Firebase project | R31 | 1.2 | **75.3%** |

After these steps the conservative score is 73.5%. These points are not earned yet.

## 11. Remaining to 80% (75.6 points)

**Declared: 7.95 points. Conservative: 9.65 points.** After the four steps above:

| Step | Requirements | Points | Declared total | Conservative total |
|---|---|---|---|---|
| 5. Hosting, real sign-in and a phone | R33, R38 | 3.4 | 78.9% | 77.1% |
| 6. Approved release values and target protocol | R04, R05, R06, R08, R11 | 4.4 (conservative 5.3) | **83.6%** | **82.8%** |

## 12. Remaining to 100%

After step 6, 15.5 points remain: enough approved foods and meals (R01, R15, R16), allergen and restriction data (R21, R22), Arabic names (R17), the Bahrain licence (R18), medication and glucose rules (R09, R10), unsafe ingredients (R40) and preferences (R41). If the licence is refused, 100% is not possible with the current requirements.

## 13. Repository integrity

- Branch `main`, HEAD `bc35533b76ec4aa323e3814d39425c32f7e15c18`, as at the start.
- Nothing was staged, committed, pushed or deployed. All 362 files from the start still exist.
- The production registries are empty.

**New files in Task 9:** this report, `ML/scripts/build_target_protocol.py` and `ML/data/release/gmp_target_protocol_settings_v1.json`.

**Changed files in Task 9:**

- Code: `ML/dms_ml/meal_plan/target_protocol.py`, `Backend/app/gmp/meal_plans/release_inputs.py` (error message only)
- Tests: `ML/tests/test_target_protocol.py`, `Backend/tests/test_gmp_cross_backend_scenarios.py`
- Guides: `README.md`, `ML/README.md`, `Backend/DEPLOYMENT.md`
- Reports: the eight documents in `SUBMISSION_2026-12-29/`, and the status note in `GMP_VERIFIED_ENGINEERING_RECONCILIATION_2026-12-29.md`

`SUBMISSION_2026-12-29/GMP_TEST_EVIDENCE.md` lists every uncommitted file of all tasks.

## 14. DMS-Backend

Unchanged: HEAD `8dfa3099008bc999409c3e388534318bff882bbc`, the same Git status, and the same SHA-256 for all 735 tracked files. The tests used a separate copy.

## 15. Actions that need authorization

| Action | Who | Requirement |
|---|---|---|
| Commit to a new branch, push it to the **public** repository and open a pull request | Project lead | R37 |
| Apply `Patient_App/patches/optional_rate_limit_429.patch` in the DMS app | Project lead, DMS team | R30 |
| Decide D3: may allergies entered by patients be used without a doctor's review? | Doctor, project lead | R23 |
| Create a non-production Firebase project | Project lead | R31 |
| Choose the hosting and provide a test phone | Project lead | R33, R38 |
| Fill in and approve the release settings and the target protocol form (D4) | Doctor, nutrition specialist | R04, R05, R06, R08, R11 |
