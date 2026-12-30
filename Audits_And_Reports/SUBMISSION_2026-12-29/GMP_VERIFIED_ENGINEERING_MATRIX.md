# GMP: verified engineering matrix

30 December 2026. All evidence uses synthetic patients and data. **An engineering score is not clinical readiness.**

## Result

| Measurement | Declared | Conservative |
|---|---|---|
| **Verified engineering completion** | **70.90 of 94.5 = 75.0%** | **68.30 of 94.5 = 72.3%** |
| Points missing to 75% (70.875) | **0** (0.025 above it) | 2.575 |
| Points missing to 80% (75.6) | **4.70** | 7.30 |
| Integration verified | 53.5 of 94.5 = 56.6% (26 of 45) | 51.5 of 94.5 = 54.5% (24 of 45) |
| Requirements with passing tests | 72.5 of 94.5 = 76.7% (34 of 45) | 67.5 of 94.5 = 71.4% (32 of 45) |
| Deployment verified | 0% | 0% |

The conservative result differs in five requirements:

- **R32 (backup) and R34 (monitoring)** count as 60%, because no platform backup and no alert service exist.
- **R11 (targets without a doctor)** counts as 30%, because the project's scope also lists the activity level, which DMS does not collect.
- **R40 (unsafe ingredient) and R41 (preferences)** keep their old 30% and 0%, because nobody has decided yet that GMP should have these functions.

## Latest change: "too many requests" in the app, +0.35 points

| ID | Weight | Before | Now | Points | Evidence |
|---|---|---|---|---|---|
| R30 | 0.5 | 30% = 0.15 | 100% = 0.5 | **+0.35** | `Backend/integration/gmp_rate_limit_live_test.dart`: the merged app (DMS commit `9140bfb`) against a local GMP server with the default limits, with synthetic data. 2 passed in each of 3 runs, and again in the whole patient app job (92 passed, 0 skipped). DMS: 588 passed, 4 skipped, 0 failed (result reported by the project owner) |

- **The test finds the original defect:** with the app code of `8dfa309` it fails, because the app shows a general error after the server's 429.
- **CI for this change is green:** [GitHub Actions run 52808451275](https://github.com/RandRabba/GMP/actions/runs/52808451275) (CI run 6), commit `b48808d`: all 9 jobs, including the patient app job with this test, in 4m 27s. A physical phone and a hosted server were not tested.
- Full record: `../GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 5.

## Earlier change: storage on a real Firestore project, +1.2 points

| ID | Weight | Before | Now | Points | Evidence |
|---|---|---|---|---|---|
| R31 | 3 | 60% = 1.8 | 100% = 3 | **+1.2** | `Backend/tests/test_gmp_firestore_real_project.py` on the project `gmp-verification-test`, commit `5c7bdf2`: 15 passed, 0 skipped (result reported by the project owner) |

- **The first run failed:** 8 failed, 7 passed, minutes after the indexes were deployed. All 8 failures said "a required index is missing or still being built". The second run passed without a code change.
- **Times on the real project:** a 7-day plan was created in 1.2 s and read in 0.3 s; a 90-day plan in 3.9 s and 0.8 s.
- **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.** The test project holds synthetic data only.
- Full record: `../GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 4.

## Earlier change: CI evidence, +0.8 points

| ID | Weight | Before | Now | Points | Evidence |
|---|---|---|---|---|---|
| R37 | 2 | 60% = 1.2 | 100% = 2 | **+0.8** | [GitHub Actions run 52766873999](https://github.com/RandRabba/GMP/actions/runs/52766873999), commit `2c5ce69`: all 9 jobs green (result reported by the project lead). **15 worksheet tests were skipped in that run**, because `openpyxl` was not installed. |

- **The later changes are covered by a second run:** [GitHub Actions run 52782371084](https://github.com/RandRabba/GMP/actions/runs/52782371084) (CI run 4), commit `5c7bdf2`: all 9 jobs green. That commit contains them: `openpyxl` is installed for the 15 worksheet tests, the storage failure tests also cover `update`, and the access rule tests are part of CI. The number of skipped tests in that run was not read from its log.
- **R37 counts as "integration verified" because of this run:** GitHub Actions ran the suites on clean Linux machines, including GMP with the actual System Backend code. It is not a deployment.

## 80% sprint: no score changed

80% was not reached; every open requirement needs something from outside GMP. Five defects were found and fixed: a blocker of the first CI run (R37), a stored change reported as refused (R25, R26, R28), a patient record without a size limit (R27, R31) and growing memory (R36). It earned **0 points**. Details: `../GMP_80_PERCENT_COMPLETION_SPRINT_REPORT.md`.

## Local score improvement: no score changed

No open requirement can be completed inside GMP alone, so the finished ones were tested harder. Two defects were found and fixed: an account with an unusual id got a server error (R24, R28), and the validator accepted an incomplete record of what a changed meal gained or lost (R03). It earned **0 points**. Details: `../GMP_LOCAL_SCORE_IMPROVEMENT_REPORT.md`.

## Independent verification: no score changed

All 45 scores were recalculated and every cited test was run. Two defects in food preferences (R41) were found and fixed: a preference could cost the patient one of their own meals, and a list that contained a withdrawn food could not be saved again. It earned **0 points**. Details: `../GMP_INDEPENDENT_VERIFICATION_REPORT.md`.

## Maximum completion task: +0.9 points

| ID | Weight | Before | Now | Points | New function | Evidence |
|---|---|---|---|---|---|---|
| R40 | 2 | 30% = 0.6 | 60% = 1.2 | **+0.6** | The missing unsafe case: one food with an allergen or against a dietary restriction is exchanged, only under a rule that states this reason: `ML/dms_ml/meal_plan/preservation.py` | `ML/tests/test_unsuitable_food_exchange.py` (30 cases); `test_a9_a_food_with_the_patients_allergen_is_exchanged_only_under_a_rule_for_that_case`, across both backends |
| R41 | 1 | 0% = 0 | 30% = 0.3 | **+0.3** | GMP stores liked and disliked foods and orders the meals by them; off by default: `Backend/app/gmp/meal_plans/preferences.py` | `ML/tests/test_food_preferences.py` (19 cases), `Backend/tests/test_gmp_food_preferences.py` (23 cases); `test_a10_food_preferences_kept_by_gmp_order_the_meals_and_never_beat_the_allergy` |

- **R40 is not 100%:** the exchange is not decided (U-1 to U-4 in the decision form), and every rule used is invented.
- **R41 is not 60%:** an essential part is missing, because the app has no screen for preferences. Decision D8 is open.
- **Not raised:** R09 and R10. DMS cannot state "no medication" and sends no glucose events, so more code in GMP would not complete them. Details: `../MAXIMUM_COMPLETION_2026-12-30/GMP_MAXIMUM_COMPLETION_REPORT.md`.

## Task 14: no score changed

All 45 requirements were evaluated again. The contents of the container now run on Linux with all tests (R33), a check for the first hosted environment exists and was rehearsed with both backends (R38), and the files for a Firebase test project are ready (R31). None of this is a deployment, a real sign-in or a real project, so it earned **0 points**. Details: `../GMP_TASK14_MAJOR_BLOCKERS_80_PERCENT_EXECUTION_2026-12-30.md`.

## Task 13: no score changed

All 45 requirements were checked again: the service against its code, the engine through its evidence and a full test run. Ten defects around the service were found and fixed, among them: an outage of Google's sign-in certificates told patients to sign in again (R24, R28, R34, R35, R36). It earned **0 points**, because these requirements already had 100%. Task 12 changed no score either. Details: `../GMP_TASK13_MAXIMUM_VERIFIED_PROGRESS_2026-12-30.md`.

## Task 11: no score changed

Task 11 removed a hidden obstacle for R31: the storage tests could run only on the emulator, so nothing could have verified a real Firebase project. There is now a test file for that. It also fixed two weaknesses that appear only on a real network (R28, R31, R34). It earned **0 points**, because no real project was used. Details: `../GMP_TASK11_ENGINEERING_PUSH_TO_75_2026-12-29.md`.

## Task 10: no score changed

Task 10 fixed defects in how approved values are read and used (R06, R08, R11), and added a counter for refused target calculations (R34). It earned **0 points**: R06, R08 and R11 still use invented values, and R34 already had 100%. Details: `../GMP_TASK10_ENGINEERING_PUSH_TO_75_2026-12-29.md`.

## Score that changed in Task 9

| ID | Weight | Before | Now | Points | New function | Evidence |
|---|---|---|---|---|---|---|
| R11 | 3 | 30% = 0.9 | 60% = 1.8 | **+0.9** | A target protocol can now set protein and fat: `ML/dms_ml/meal_plan/target_protocol.py` `MacronutrientRule`. A tool turns approved values into the protocol file: `ML/scripts/build_target_protocol.py` | `ML/tests/test_target_protocol.py`: 21 new test cases. `test_h6_approved_protein_and_fat_rules_reach_the_plan_through_the_protocol_file`: the whole path with the actual System Backend code, on SQLite and the emulator |

**Why 60%.** The missing part of GMP's own code was protein and fat. It now exists and is tested with invented values, which is the rubric's 60%. R08 has the same rating with the same open decision.

**Why not 100%.** No protocol is approved (D4). GMP uses one activity factor for all patients, which is one of the two options in D4. If the decision is to use each patient's activity level, DMS must collect it.

**Not raised:** R17, R21 and R22. Their function also works with invented data, but their 30% was given for exactly that state: the function works and the real data are missing. Raising them would change the rubric.

## Improved in Task 8, but not promoted

Seven new test cases run GMP with the actual System Backend code, on SQLite and on the Firestore emulator. They found no defect.

| ID | Score | New evidence in `Backend/tests/test_gmp_cross_backend_scenarios.py` | Why the score stays |
|---|---|---|---|
| R08 | 60% | `test_h1_age_sex_height_weight_and_bmi_decide_the_targets_without_a_doctor`, `test_h2_missing_or_declined_information_gives_no_targets_and_no_plan` | The protocol is invented (D4), and DMS does not collect the activity level |
| R11 | 30%, now 60% | The same, and `test_h3_a_replacement_keeps_the_calculated_targets_and_new_weight_counts_from_then_on` | These tests alone earned nothing. See Task 9 above |
| R01 | 60% | `test_h4_every_longer_plan_is_complete_validated_and_read_back`: 14, 30 and 90 days | Invented release and a loosened variety limit; too few meals for 90 days |
| R05 | 60% | The same test checks the limit in every period of 7 days | The two real variety values are blank |
| R22 | 30% | `test_h5_a_restricted_patient_receives_a_plan_of_foods_confirmed_for_the_restriction` | The restriction data are invented; no food has real ones |

**A rule was applied strictly here.** Proof across both backends with an approved protocol or release would allow 100%. With invented values it does not, because the approved values are part of these requirements.

## Scores that changed in the task before Task 8 (68.2% to 70.6%)

| ID | Before | Now | Points | New evidence | Why it meets the level |
|---|---|---|---|---|---|
| R29 | 60% | 100% | +1.2 | The whole app, installed on an Android virtual device, against GMP and the System Backend: `Backend/integration/gmp_device_test.dart`, 4 of 4 journeys, run twice | Proven across the actual components, with test sign-in. **Not a physical phone and not real Firebase**; those are counted under R38 |
| R32 | 60% | 100% | +0.4 | Scheduled backup (`backup.py` `rotate`) and a full restore drill: `test_g2_after_a_total_loss_the_scheduled_backup_brings_back_plans_and_holds`, on SQLite and the emulator | Patients and the doctor continue across both backends after a total loss |
| R34 | 60% | 100% | +0.4 | Alert delivery (`monitor.py` `Delivery`) and a drill: `test_g1_when_the_system_backend_stops_the_monitor_tells_somebody` | A real failure between the two backends is detected by a separate process and delivered |
| R18 | 0% | 30% | +0.3 | `catalogue_source.py` and the steps after it already existed; the first audit wrongly recorded "no code". New: `test_bahrain_shaped_records_become_a_validated_plan_of_bahrain_foods` | An essential part is missing: the licence and the data |
| **Total** | | | **+2.3** | | |

**Two of these are judgements, and the conservative result leaves them out.** In R32 and R34 the platform part does not exist: there are no platform backups, and the receiver of the alerts was a local stand-in. The rule counts such a missing part as a gate for release, as it already does for R07 and R24. A stricter reader would leave both at 60%.

**One possible increase was not taken.** Both settings of R23 are now proven across the two backends, so the rule could allow 100% (+1.2). It stays at 60%, because decision D3 is open and the function is switched off by default.

## History of the score

All on 29 December, with the same rule: reconciliation audit 60.75 (64.3%); after Task 3 63.55 (67.2%); after Task 5 64.45 (68.2%), unchanged in Task 6; after the Android, alert and backup work 66.75 (70.6%), unchanged in Task 8; after Task 9 67.65 (71.6%), unchanged in Tasks 10 to 17. On 30 December, after the maximum completion task, 68.55 (72.5%), unchanged after the independent verification, the local score improvement task and the 80% sprint. After the CI evidence for commit `2c5ce69`, 69.35 (73.4%). After the tests on a real Firestore project, 70.55 (74.7%). After the app change for "too many requests", 70.90 (75.0%).

## Scoring rule

Unchanged. It comes from `../GMP_VERIFIED_ENGINEERING_RECONCILIATION_2026-12-29.md`, section 2.

- **Weights:** critical 3, high 2, medium 1, low 0.5. Total 94.5.
- **100%:** integration or deployment verified. "Integration verified" means proven on this computer across the real components, with test sign-in and synthetic patients.
- **60%:** implemented and locally verified. **30%:** an essential part is missing. **0%:** absent.
- The ratings are judgements. The arithmetic is exact.

## The 45 requirements

Code and tests for each row: `GMP_REQUIREMENTS_TRACEABILITY.md`.

| ID | Requirement | Weight | Score | Points | Implemented | Locally verified | Integration verified | Browser verified | Deployment verified | Clinical or data approval | Highest proof | Still missing | Possible in GMP alone? | Needs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R01 | Complete plans for 7, 14, 30 and 90 days for a real patient | 3 | 60% | 1.8 | Yes | Yes | No | - | No | Not given | Integration, synthetic settings | A release with approved values; many more meals | No | Clinical, data |
| R02 | Refuse other durations | 0.5 | 100% | 0.5 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R03 | Independent validation of every plan | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R04 | Personal portion sizes within limits | 2 | 60% | 1.2 | Yes | Yes | No | - | No | Not given | Integration, synthetic limits | 6 approved portion values | No | Clinical |
| R05 | Meal variety | 1 | 60% | 0.6 | Yes | Yes | No | - | No | Not given | Integration, loosened limits | 2 variety values; more meals | No | Decision, data |
| R06 | Real patients without an approval step | 3 | 60% | 1.8 | Yes | Yes | No | - | No | Not given | Integration, synthetic settings | 21 blank release settings; no release registered | No | Clinical |
| R07 | Patient data from the System Backend | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration | A deployed System Backend | Complete | - |
| R08 | Use age, sex, height, weight, BMI | 2 | 60% | 1.2 | Yes | Yes | No | - | No | Not given | Integration, synthetic protocol | A released protocol; activity level is not collected | No | Clinical, DMS |
| R09 | Use medications | 1 | 30% | 0.3 | Partly | Partly | No | - | No | Not given | Unit | Medication rule (D6); a way to state "none" | No | Clinical, DMS |
| R10 | Use glucose readings and patterns | 2 | 30% | 0.6 | Partly | Partly | No | Hold page only | No | Not given | Integration, injected events | Classification and pattern rule (D7); the sender | No | Clinical, DMS |
| R11 | Nutrition targets without a doctor | 3 | 60% | 1.8 | Yes | Yes | No | - | No | Not given | Integration, synthetic protocol | An approved protocol (D4); activity level is not collected | No | Clinical, DMS |
| R12 | Plans respect the targets | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R13 | Missing values never become zero | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R14 | Measured, calculated or estimated values stay labelled | 1 | 100% | 1 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R15 | A food database adequate for real patients | 3 | 30% | 0.9 | Partly | Partly | No | - | No | Not given | Candidate data checked | More foods, local foods, approval (D5) | No | Data, clinical |
| R16 | Enough meals for 90 days and for restricted patients | 3 | 30% | 0.9 | Partly | Partly | No | - | No | Not given | Candidate data checked | Many more meals; confirmed amounts | No | Data, clinical |
| R17 | Meal and food names in Arabic and English | 2 | 30% | 0.6 | Partly | Partly | No | - | No | Not given | Integration, app screen, synthetic names | The real Arabic names: 0 of 39 foods, 0 of 19 meals (D5) | No | Decision, data |
| R18 | Bahrain Food Composition Database | 1 | 30% | 0.3 | Partly: reader, review, publication | Partly | No | - | No | - | Unit: synthetic records in the format of the database | Licence and the data (D5); food reviews | No | External |
| R19 | A known allergen is never offered | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R20 | Unknown allergen information is never "safe" | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R21 | Allergic patients receive plans | 3 | 30% | 0.9 | Partly | Partly | No | - | No | Not given | Unit, synthetic data | Allergen evidence; more meals | No | Data |
| R22 | Restrictions honoured; restricted patients receive plans | 2 | 30% | 0.6 | Partly | Partly | No | - | No | Not given | Integration, synthetic data | Restriction data per food | No | Data |
| R23 | Patient-entered allergies usable without review | 3 | 60% | 1.8 | Yes | Yes | No | - | No | Not given | Integration, both settings, repeatable | Decision D3 | No | Decision |
| R24 | Patient isolation and sign-in | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration, test tokens | Real Firebase sign-in | Complete | - |
| R25 | Replace exactly one meal, re-validated | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R26 | Concurrent requests: one winner | 2 | 100% | 2 | Yes | Yes | Yes | - | No | - | Emulator, separate clients | - | Complete | - |
| R27 | Plan history kept | 2 | 100% | 2 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R28 | GMP API | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration, real HTTP | - (behaviour of the future platform's proxy, see R33) | Complete | - |
| R29 | App shows plans and replacement | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration: whole app on an Android virtual device | - (real sign-in and a physical phone: see R38) | Complete | - |
| R30 | App handles "too many requests" | 0.5 | 100% | 0.5 | Yes | Yes | Yes | - | No | - | Integration: the merged app against a local GMP server with the default limits | - (a physical phone and a hosted server: see R38) | Complete | - |
| R31 | Firestore storage | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration: real non-production Firestore project | - (production Firestore: untested) | Complete | - |
| R32 | Backup and restore | 1 | 100% | 1 | Yes | Yes | Yes | - | No | - | Integration: restore drill with both backends | - (platform backups: see R33) | Complete | - |
| R33 | Deployment (hosting, address, secrets) | 2 | 0% | 0 | Partly: container, start check | Partly: contents run on Linux | No | - | No | - | None | Hosting, address, secrets. Container and start check are ready | No | External |
| R34 | Logging and monitoring | 1 | 100% | 1 | Yes | Yes | Yes | - | No | - | Integration: alert drill with both backends | - (service that informs a person: see R33) | Complete | - |
| R35 | Configuration checks | 0.5 | 100% | 0.5 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R36 | Rate limiting | 1 | 100% | 1 | Yes | Yes | Yes | - | No | - | Integration | Shared limit across instances | Complete | - |
| R37 | Automated tests | 2 | 100% | 2 | Yes | Yes | Yes | - | No | - | GitHub Actions: all 9 jobs green, commits `2c5ce69` and `5c7bdf2` | - | Complete | - |
| R38 | End-to-end with real services | 2 | 30% | 0.6 | Partly | Partly | No | - | No | - | Local only | Staging, real Firebase, a device | No | External |
| R39 | Keep the patient's own meals | 2 | 100% | 2 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R40 | Substitute an unsafe or unsuitable ingredient | 2 | 60% | 1.2 | Yes | Yes | No | - | No | Not given | Integration, synthetic rules | The decision; approved rules | No | Decision, clinical |
| R41 | Food preferences | 1 | 30% | 0.3 | Partly: storage, interface, ranking | Partly | No | - | No | - | Integration, switched on for the test | A screen in the app; decision D8 | No | Decision, DMS |
| R42 | Meal slots per patient | 1 | 100% | 1 | Yes | Yes | Yes | - | No | - | Integration | Optional main meals (D12) is a gate | Complete | - |
| R43 | Visible only after validation | 3 | 100% | 3 | Yes | Yes | Yes | - | No | - | Integration, emulator | - | Complete | - |
| R44 | Real food references only | 1 | 100% | 1 | Yes | Yes | Yes | - | No | - | Integration | - | Complete | - |
| R45 | Patient information entry | 2 | 100% | 2 | Yes | Yes | Yes | - | No | - | Integration, app | - | Complete | - |

- "Locally verified: Partly" means that the existing part has passing tests, but an essential part is missing.
- "Browser verified" covers only the doctor's hold page (13 tests in Microsoft Edge). The matrix has no row of its own for that page, so it earns no points. The patient app was tested as Flutter screens and as a whole on an Android virtual device, not on a physical phone.

## What blocks the missing 23.60 points

| What is needed | Requirements | Missing points | Who |
|---|---|---|---|
| Hosting, real sign-in and a phone | R33, R38 | 3.4 | Project lead |
| Approved release values, target protocol, more meals | R01, R04, R05, R06, R08, R11 | 5.6 | Doctor, nutrition specialist, project lead |
| Medication and glucose rules | R09, R10 | 2.1 | Doctor, DMS team |
| Food data, allergen evidence, Arabic names, licence | R15, R16, R17, R18, R21, R22 | 9.8 | Data supplier, project lead, nutrition specialist |
| Decision D3: patient-entered allergies | R23 | 1.2 | Doctor, project lead |
| Decision D8: food preferences | R41 | 0.7 | Project lead, DMS team |
| Decision on unsafe ingredients, and approved rules | R40 | 0.8 | Project lead, nutrition specialist |
| **Total** | | **23.60** | |

Each requirement is counted once, under its main blocker. Some need more than one.

## Every blocked requirement

| Class | Meaning | Requirements |
|---|---|---|
| A | Can be completed today | None left |
| B | Needs one technical permission | None left |
| C | Needs a product or clinical decision, or approved data | R01, R04, R05, R06, R15, R16, R17, R18, R21, R22, R23, R40 |
| C and D | Needs a decision **and** a DMS change | R08, R09, R10, R11, R41 |
| D | Needs a DMS change only | None left (R30 is complete) |
| E | Needs hosting or a real service | R33, R38 |

| ID | Smallest precise blocker | Action that removes it |
|---|---|---|
| R33 | No host, address or secrets | Choose the platform (PL-10) and provide the three |
| R38 | No staging, real sign-in or phone | After R33: one synthetic patient completes the flow on a phone |
| R04 | 6 portion values are blank | A nutrition specialist fills them in the release settings |
| R05 | 2 variety values are blank | The same, for the variety values |
| R06 | 21 release settings are blank, no reviewer is registered | Approve the settings and name a reviewer |
| R01 | No approved release; too few meals for 90 days | R06, then more meals (R16) |
| R08 | No released protocol; activity level is not collected | Decision D4; DMS collects the activity level |
| R11 | The same | Decision D4; the same DMS change, unless D4 chooses one factor for all |
| R09 | No medication rule; "no medication" cannot be stated | Decision D6; a DMS field |
| R10 | No definition of a critical reading; nothing sends events | Decision D7; DMS sends the event |
| R15 | 39 candidate foods, none approved | Decision D5 and a food source |
| R16 | 19 draft meals | More meals with confirmed amounts |
| R17 | No Arabic names | Decision D5: name the supplier; the names go into the release settings |
| R18 | No licence | Written permission for the Bahrain database, then food reviews |
| R21 | No accepted allergen evidence for enough foods | A reviewer decides per food and allergen |
| R22 | No restriction data for any food | The same, per restriction |
| R23 | Decision D3 | Choose: refuse, or accept unreviewed entries. Both work and are tested |
| R40 | No policy for unsafe ingredients | Decide whether exchanging is allowed at all; then approve rules |
| R41 | Decision D8; the app has no screen | Decide whether preferences are used; then a screen in the DMS app |

## All open requirements, ranked

Smallest effort first, then most points. The effort is an estimate of the outside work. **None of these points is earned.**

| # | ID | Requirement | Score | Points to gain | Outside effort | Ready in GMP |
|---|---|---|---|---|---|---|
| 1 | R23 | Patient-entered allergies usable without review | 60% | 1.2 | Small | Both answers work and are tested |
| 2 | R33 | Deployment (hosting, address, secrets) | 0% | 2 | Medium | Container file, start check, instructions |
| 3 | R06 | Real patients without an approval step | 60% | 1.2 | Medium | Release builder and all checks |
| 4 | R04 | Personal portion sizes within limits | 60% | 0.8 | Medium | Calculation and limits |
| 5 | R05 | Meal variety | 60% | 0.4 | Medium | The rule itself |
| 6 | R15 | A food database adequate for real patients | 30% | 2.1 | Large | 39 candidate foods, review steps |
| 7 | R16 | Enough meals for 90 days and for restricted patients | 30% | 2.1 | Large | 19 draft meals |
| 8 | R21 | Allergic patients receive plans | 30% | 2.1 | Large | Allergy filter and checks |
| 9 | R10 | Use glucose readings and patterns | 30% | 1.4 | Large | Regeneration and hold |
| 10 | R17 | Meal and food names in Arabic and English | 30% | 1.4 | Large | Display, checks and a place in the release for the names |
| 11 | R22 | Restrictions honoured; restricted patients receive plans | 30% | 1.4 | Large | Restriction filter and checks |
| 12 | R38 | End-to-end with real services | 30% | 1.4 | Large | The flow on a virtual device with test sign-in |
| 13 | R40 | Substitute an unsafe or unsuitable ingredient | 60% | 0.8 | Large | Replacement for targets, allergens and restrictions, each under its own permission |
| 14 | R01 | Complete plans for 7, 14, 30 and 90 days for a real patient | 60% | 1.2 | Large | All four lengths |
| 15 | R11 | Nutrition targets without a doctor | 60% | 1.2 | Large | Calculation of energy, carbohydrate, protein and fat; form and tool for the approved values |
| 16 | R41 | Food preferences | 30% | 0.7 | Large | Storage, interface and ranking, switched off |
| 17 | R08 | Use age, sex, height, weight, BMI | 60% | 0.8 | Large | Calculation from the patient data |
| 18 | R09 | Use medications | 30% | 0.7 | Large | Medications are read and shown to the engine |
| 19 | R18 | Bahrain Food Composition Database | 30% | 0.7 | Large | Reader, review and publication steps |

## Dependency graph

```mermaid
graph LR
  dms[Changes in DMS] --> act[Activity level collected] --> R08
  act --> R11
  dms --> send[Glucose events sent] --> R10
  dms --> none[No medication can be stated] --> R09
  host[Hosting] --> R33 --> R38
  D4[D4 target protocol] --> R11
  D4 --> R08
  D6[D6 medication rule] --> R09
  D7[D7 glucose rule] --> R10
  val[Approved release values] --> R04
  val --> R05
  val --> R06
  D5[D5 food sources and names] --> R15 --> R16 --> R01
  D5 --> R17
  D5 --> R18
  R06 --> R01
  allergen[Allergen and restriction evidence] --> R21
  allergen --> R22
  R16 --> R21
  D3[D3 patient-entered allergies] --> R23
  D8[D8 preferences] --> R41
  sub[Decision on unsafe ingredients] --> R40
```

- **Complete, nothing blocks them (26):** R02, R03, R07, R12, R13, R14, R19, R20, R24, R25, R26, R27, R28, R29, R30, R31, R32, R34, R35, R36, R37, R39, R42, R43, R44, R45.
- **Blocked by something outside GMP (19):** all others in the graph.
