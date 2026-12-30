# GMP: test evidence

30 December 2026. All patients, readings, foods and sign-ins are synthetic. Tests ran on a clean copy with Linux line endings, on Windows 11.

## 1. Results

**The table shows Task 14.** The latest results (Backend 2,224 passed, engine 615 passed, 0 failed) are in `../GMP_LOCAL_REGRESSION_TEST_REPORT.md`.

**The rows overlap. Do not add them up.** A skipped test is not a passed test.

| Suite | Passed | Failed | Skipped | Before the latest task |
|---|---|---|---|---|
| Backend, Python 3.13 and 3.12 (each) | 2,160 | 0 | 280 | 2,132 / 0 / 278 |
| Backend, Python 3.12 on Linux ** | 2,156 | 0 | 284 | - |
| Engine, Python 3.12 on Linux ** | 538 | 0 | 7 | - |
| Engine, Python 3.13 and 3.12 (each) | 538 | 0 | 7 | 517 / 0 / 7 |
| Firestore emulator | 199 | 0 | 0 | 199 |
| Access rules on the emulator (rules of DMS, and rules for a test project; each) *** | 19 | 0 | 0 | 19 |
| Tests for a real Firestore project, rehearsed on the emulator | 14 | 0 | 1 | 14 / 0 / 1 |
| Cross-backend, SQLite | 74 | 0 | 0 | 72 |
| Cross-backend, Firestore emulator | 74 | 0 | 0 | 72 |
| Whole app on an Android virtual device | 4 | 0 | 0 | the same |
| Patient app screens, live local servers | 82 | 0 | 0 | 82 |
| Doctor's hold page in Microsoft Edge | 13 | 0 | 0 | 13 |
| Dart analyzer on GMP's app files and both device and screen tests | no issues | | | no issues |

The virtual device was run again in Task 14, against the final code of GMP.

\*\* The base image of the container (Python 3.12.16, Debian) with its locked packages, on the Linux kernel of an Android virtual device. It is not a built container. Four tests need Node and are skipped there.

\*\*\* Task 14 repeated only the rules for a test project, now as a file in the repository. The result with the rules of DMS is from Task 13.

**A mistake in the tests was found and fixed in Task 10.** 2 browser tests and 15 app tests failed at 21:16 UTC. They sent a plan start date from this computer together with the time zone Asia/Bahrain, where it was already the next day, and GMP refused the date correctly. On GitHub this would happen every day from 21:00 to 24:00 UTC. **The first correction was wrong:** it set `TZ=Asia/Bahrain`, which Windows reads as UTC, and 15 app tests failed again. Task 11 uses `TZ=AST-3`, which means Bahrain's time on Windows and Linux. All 82 app tests then passed at 22:07 UTC, inside the hours in which they had failed. Linux itself has not been tested.

**Three tests failed once in Task 9 while five suites ran at the same time:** two on the emulator (`test_non_critical_reading_after_the_attempt_closes_the_episode`, `test_an_interrupted_restore_is_completed_by_running_it_again`) and one in the browser (02, "not seen in 15 s"). Each emulator test then passed 5 of 5 times, and all three suites passed completely with less load. The table shows those complete runs. The likely cause is the known 10-second storage limit on an overloaded computer; this is not proven.

- **New in Task 14: 51 test cases** (28 Backend, 21 engine, 2 cross-backend).
- **New in Task 13: 55 test cases** (36 run in the Backend suite; 19 need an emulator with access rules). Every row except the virtual device was repeated in Task 13, on the final code.
- **New in Task 12: 2 test cases.** The tests for a real Firestore project now always refuse the production project and any project that something else uses.
- **New in Task 11: 21 test cases** (13 run in the Backend suite; 8 need a real Firestore project or the rehearsal).
- **New in Task 10: 85 test cases** (84 engine, 1 backend).
- **New in Task 9: 22 test cases** (21 engine, 1 cross-backend).
- **New in Task 8: 7 test cases**, all cross-backend. Cross-backend tests are skipped in the plain Backend run.
- **New in Task 7: 25** (6 for scheduled backups, 10 for alert delivery, 3 cross-backend, 2 engine, 4 on the Android virtual device).
- **Backend skips:** tests that need the emulator or the System Backend. They have their own rows above.
- **Engine skips:** 2 compare contracts with the System Backend. The other 5 need the licensed Bahrain file, a USDA archive or a module that is not in this repository.
- **Not run again:** the dashboard's own unit tests (407 passed, 1 skipped in the reconciliation audit). They ran again in the maximum completion task: 408 passed, 1 skipped.
- **Never run:** CI on GitHub, a built container image, real Firebase or Firestore, a physical phone.

## 2. New tests

### Task 14: container, hosted environment, release data

| Test | What it proves |
|---|---|
| `Backend/tests/test_gmp_container.py` (8 cases) | The folders of the image are complete: every module loads and the service starts from them alone. The base image and all packages are fixed; local secrets are left out. Five deliberate mistakes in a copy were all found |
| `Backend/tests/test_gmp_staging_check.py` (14 cases) | The check of a hosted service passes for a correct service and fails for six kinds of faults. It refuses the production project and shows no secret |
| `test_g3_the_check_of_a_hosted_service_passes_for_both_backends_together` | The same check with the actual System Backend code: sign-in, stored plan, patient separation, doctor |
| `test_g4_the_system_backends_own_sender_is_understood_by_gmp` | The existing sender of glucose events in DMS and GMP understand each other. DMS does not call it yet |
| `test_the_files_for_the_test_project_use_these_indexes_and_allow_no_client`, `test_the_deployment_to_the_production_project_is_stopped` (5 cases) | The files for a Firebase test project are consistent and cannot be deployed to the production project by mistake |
| `test_a_measurement_with_the_patients_local_date_is_not_from_the_future` (2 cases) | A height or weight entered after midnight does not block a plan |
| New cases in `ML/tests/test_release.py` (19) | Names and restriction labels need a source with a licence, and must not contradict the allergen data |

### Task 13: protection of the running service

| Test | What it proves |
|---|---|
| `Backend/tests/test_gmp_service_protection.py` (22 cases) | Outage of Google's certificates, oversized and malformed requests, the limit of the preview, and the first requests after a start |
| `test_a_file_that_is_no_service_account_key_is_an_error_and_its_content_is_never_shown` (12 cases) | A wrong key file stops the start |
| `test_each_production_misconfiguration_is_an_error`, `test_production_does_not_start_with_a_missing_or_invalid_configuration` (one new case each) | Production does not start with a storage emulator |
| `Backend/tests/test_gmp_firestore_rules.py` (19 cases) | No client reads or changes a GMP collection. With open rules as a control, 9 of the 19 failed, as they should |

### Task 11: ready for a real Firestore project

| Test | What it proves |
|---|---|
| `Backend/tests/test_gmp_firestore_real_project.py` (15 cases, 2 of them from Task 12) | For a real, non-production project: every query has its index; plans of 7 and 90 days; repeated and simultaneous requests; a hold; a restore; nobody can read the data without the service account. Its guards refuse a wrong project and any database with other data |
| `test_the_log_names_the_cause_of_a_firestore_failure_without_ids` | Five kinds of failure, six operations each. Before, the log showed only status 503 |
| `test_days_are_written_together_but_always_before_the_header_and_the_commit` | Up to 8 days are written at the same time, and a plan still becomes visible only when it is complete |
| `test_one_failed_day_stops_the_attempt_and_a_repeat_completes_it` | A failed write shows no plan; repeating the request gives a complete one |

**The rehearsal on the emulator is not evidence for a real project.** It showed that the tests work, that a database with other data is refused and stays unchanged, and that a missing index (put into a temporary copy) is named.

### Task 10: approved values are read and used exactly

All values are invented. The new tests are in `ML/tests/test_target_protocol.py` unless another file is named.

| Test | What it proves |
|---|---|
| `test_every_kind_of_rule_gives_exactly_the_written_amount` | 36 combinations: protein or fat, three ways to state the amount, range / minimum / maximum, for the day or also for each meal. The expected values are calculated separately in the test |
| `test_a_bmi_band_includes_its_start_and_excludes_its_end`, `test_the_age_limits_are_inclusive_and_counted_on_the_first_day_of_the_plan`, `test_every_limit_of_a_protocol_value` | The exact limits, one step on each side |
| `test_a_setting_that_could_not_work_later_is_refused_by_the_tool`, `test_a_policy_value_of_the_wrong_kind_is_refused_and_never_converted` | Wrong values are named and refused, not converted |
| `test_an_amount_that_rounds_to_zero_is_refused_and_raises_nothing`, `test_a_measurement_from_the_future_is_not_used` | A clear refusal instead of an error or a wrong target |
| `test_the_independent_validator_checks_the_protocol_content_too`, `test_a_test_protocol_can_never_be_released` | Only the exact registered content counts as approved |
| `test_the_release_tool_names_every_wrong_setting_and_writes_nothing` (`ML/tests/test_release.py`) | 11 kinds of mistakes in the release settings |
| `test_a_protocol_that_gives_no_usable_targets_is_a_counted_refusal_and_not_an_error` (`Backend/tests/test_gmp_calculated_targets.py`) | The service answers with a refusal and counts it |

To confirm that the tests for exact values and limits detect mistakes, five errors were put into a temporary copy of the code. Each one made at least one test fail.

### Task 9: protein and fat, and the form for approved values

All values are invented for the tests.

| Test in `ML/tests/test_target_protocol.py` | What it proves |
|---|---|
| `test_protein_and_fat_are_calculated_from_energy_body_weight_or_fixed_grams` | Each way of calculating gives the expected grams, for the day and for each meal |
| `test_an_incomplete_or_ambiguous_protein_rule_is_rejected` | Nothing is filled in |
| `test_amounts_that_cannot_add_up_to_the_energy_are_refused` | A contradictory protocol gives no targets |
| `test_protein_and_fat_rules_change_the_plan_and_hold_on_every_day` | The plan without the rules breaks them; the plan with them keeps them every day. An impossible rule gives a refusal |
| `test_a_food_without_a_protein_value_is_not_used_when_protein_is_targeted` | An unknown value is never counted as zero |
| `test_the_projects_settings_file_contains_no_value_and_is_refused` | The form in the repository is blank, and the tool lists all 13 missing values |
| `test_a_missing_or_wrong_setting_is_named_and_refused` | Seven kinds of mistakes |
| `test_approved_settings_become_a_file_that_is_used_only_after_its_registration` | The file alone changes nothing; it is never overwritten |

`test_h6_approved_protein_and_fat_rules_reach_the_plan_through_the_protocol_file` runs the whole path with the System Backend: form, tool, file, plan and replacement. The protein minimum follows the weight that the patient entered in DMS.

### Task 8: the patient's own data decide

`Backend/tests/test_gmp_cross_backend_scenarios.py`, tests `h1` to `h5`. The patient enters everything through the System Backend, and GMP plans with it. The protocol, the restriction data and the release are invented and exist only in the test process.

| Test | What it proves | Requirement |
|---|---|---|
| `test_h1_age_sex_height_weight_and_bmi_decide_the_targets_without_a_doctor` | The energy range equals a separate calculation in the test. It changes with sex, weight and BMI. Targets entered by a doctor come first | R08, R11 |
| `test_h2_missing_or_declined_information_gives_no_targets_and_no_plan` | Without sex, height or weight, or with an unregistered protocol, the plan is refused | R08, R11 |
| `test_h3_a_replacement_keeps_the_calculated_targets_and_new_weight_counts_from_then_on` | A replacement keeps the targets. A new weight counts from the next plan, and the current plan does not change | R08, R11, R25 |
| `test_h4_every_longer_plan_is_complete_validated_and_read_back` | 14, 30 and 90 days: every day and meal is there, the variety limit holds in every 7 days, and the stored plan reads back the same | R01, R05 |
| `test_h5_a_restricted_patient_receives_a_plan_of_foods_confirmed_for_the_restriction` | A vegetarian patient gets a plan and a replacement with confirmed foods only. Without data, or for a vegan patient, the plan is refused | R22 |

**No defect was found in GMP.** Two tests failed in the first run because the invented protocol's tolerance (25%) left no suitable meal among the few test meals. GMP refused correctly. The invented tolerance is now 40%.

These tests alone:

```
cd Backend
PYTEST_ADDOPTS="-k test_h" python integration/run_dms_integration.py --dms-dir <DMS copy>/backend --ml-dir ../ML --out <folder>
```

### Task 7: the app on Android, and operating drills

**The whole app on Android** (`Backend/integration/gmp_device_test.dart`). The app is built, installed and used on a virtual Pixel 7 with Android 15, against the two live backends. It ran four times; the first run failed because of mistakes in the new test itself (it did not scroll, and Firebase was not started). The corrected test passed 4 of 4 in all three later runs:

1. Sign in (after one wrong password), open the plans from the menu, get a 7-day plan, replace one lunch, restart the app: the changed plan is still there.
2. Enter "no known allergies" on the phone. It waits for the doctor's review, and the plan is refused until then.
3. Change the language in the app: the same plan appears in Arabic, from right to left ([picture](android_virtual_device_plan_ar.png), with invented names).
4. A storage failure is shown, and repeating the request gives exactly one plan. Two critical readings start a hold; after the doctor clears it, planning works again.

Not real: the sign-in (test tokens), Firebase (made-up settings, network off), the app's data outside GMP (its own demo data), and the phone itself.

**Alert drill** (`test_g1_...`). The monitor runs as its own process. The connection to the System Backend is cut, patient requests get 503, and the alerts arrive at a local receiver, without a patient id or a secret. Stopping GMP itself is reported too. Normal use sends nothing.

**Recovery drill** (`test_g2_...`). A scheduled backup, then an empty new database. The plans, history and hold come back exactly. The patient with the hold still cannot get a plan, only the linked doctor can clear it, and version numbers continue. A plan made after the backup is lost, as expected.

**Unreviewed allergies** (`test_c1b_...`). A second System Backend runs with its two switches on. "No allergies" gives a plan; an unreviewed nut allergy still keeps nuts and unverified foods out; an allergy outside the supported groups still blocks the plan. The default stays off (decision D3).

**Bahrain format** (`ML/tests/test_food_catalogue.py`). Invented records in the database's format pass review and publication and become a validated 7-day plan. A food nobody approved, or one with the patient's allergen, is never used.

**The prepared "too many requests" patch** was applied to a temporary copy of the app at the fixed DMS commit: it applies cleanly, and all GMP widget tests, including its own, pass. The DMS app itself was not changed.

## 3. Defects fixed in Task 6

Each was reproduced before the fix. To confirm that the new tests detect the defects, they were also run against the old code: 22 of them failed there.

| # | Requirement | Before | After | Test |
|---|---|---|---|---|
| 1 | R32 | A note with a special line separator (U+2028 or U+0085) made an intact backup fail as "truncated or modified" | Verified and restored, text unchanged | `test_unusual_line_separators_in_a_text_do_not_make_a_backup_unusable` |
| 2 | R32 | A restore that stopped at 4 of 5 tested points showed the patient **without the critical-glucose hold** | The newest state is restored first; the hold is there at every point | `test_an_interrupted_restore_never_shows_a_patient_without_the_later_hold` |
| 3 | R32, R24 | A file with one patient's day inside another patient's plan was accepted | Refused, nothing written | `test_a_backup_that_mixes_patients_or_plans_is_refused_and_writes_nothing` |
| 4 | R32 | A document contained twice was noticed only after 10 documents had been written | Refused before the first write. A missing state revision is refused too | `test_a_backup_with_a_missing_state_revision_or_a_repeated_document_is_refused` |
| 5 | R32 | A file that is not a backup caused a program error | One clear message, exit status 1 | `test_a_file_that_is_no_backup_is_refused_with_one_line_and_no_traceback` |
| 6 | R28 | Repeating a request while the storage failed: error 500 | 503, "repeat the same request" | `test_a_change_survives_the_failure_of_any_storage_operation` |
| 7 | R28 | After an unconfirmed write, the answer said "the current plan is unchanged", which could be false | The answer no longer claims this | `test_the_503_answer_and_its_log_line_are_true_and_contain_no_ids` |
| 8 | R33, R35 | The container started with an empty or invalid production configuration (every plan was still refused) | It does not start, and names the wrong settings without their values | `test_production_does_not_start_with_a_missing_or_invalid_configuration` |

Also new: `backup verify` reads every plan as the service does and names those that cannot be read. An export checks its own file at once.

Tests 1 to 5 are in `Backend/tests/test_gmp_backup.py`, 6 and 7 in `test_gmp_storage_failures.py`, and 8 in `test_gmp_serve.py`.

## 4. Failure and concurrency tests (Task 6)

- **Every storage operation fails once.** For each request that changes something, each storage operation was made to fail in turn, both before it ran and after it was applied. GMP answered 503 or succeeded, the stored data stayed consistent, and repeating the request gave the correct final result. The other requests were tested the same way; all answered 503.
- **Everything at once.** Eleven workers send plan requests, a meal replacement, critical readings and doctor clearances together, some of them twice. On the emulator every worker has its own client. After each run there was at most one active plan, one regeneration per critical episode, and no lost hold.
- **Repeated runs:** this concurrency test ran 8 times in total on two separate emulators, each time with 4 random orders. All passed.
- **Lost answers:** a client disconnected before the answer over a real local connection. GMP finished the request, and repeating it returned the same plan. Three impatient repeats during a slow request still produced one plan.

## 5. How to repeat the tests

`Backend/TESTING.md` has the full instructions, including Windows. In short:

```
cd Backend
python -m pytest tests                                              # PYTHONPATH=../ML
python -m pytest tests/test_gmp_meal_plans_firestore.py tests/test_gmp_firestore_timeouts.py \
    tests/test_gmp_production_engineering_firestore.py              # with a local emulator
python integration/run_dms_integration.py --dms-dir <DMS copy>/backend --ml-dir ../ML --out <folder>
#   add --skip-scenarios and one of:  --patient-app <DMS copy>/patient_interface   --dashboard <DMS copy>/doctor_dashboard
#   the whole app on Android:         --patient-app <DMS copy>/patient_interface --device <name shown by "adb devices">
cd ../ML && python -m pytest tests
```

The suites above were split into parts that ran at the same time. DMS was a separate clone at commit `8dfa3099008bc999409c3e388534318bff882bbc`.

## 6. Limits of this evidence

- The same assistant wrote the recent code and its tests. **Nobody independent has reviewed them.**
- A virtual device does not show the behaviour of a physical phone, its battery saving, or a mobile network.
- The receiver of the alerts was a local stand-in. No real service or person received one.
- The Firestore emulator does not show the delays, limits or access rules of real Firestore.
- Glucose events were sent by the tests. DMS has no code that sends them.
- One emulator test failed once in Task 4 on an overloaded computer and has passed since. The likely cause is the 10-second storage limit; this is not proven.

## 7. Repository integrity

- Branch `main`, HEAD `bc35533b76ec4aa323e3814d39425c32f7e15c18`, the same as on GitHub. **Nothing was staged, committed, pushed or deployed.**
- All 373 files from the start of the latest task still exist. Only the files marked "Task 14" differ. `git diff --check` is clean.
- No production registry contains an entry, and no real patient data was used.
- **DMS-Backend is unchanged:** HEAD `8dfa3099008bc999409c3e388534318bff882bbc`; all 735 tracked files have the same SHA-256, and its Git status is the same.

**Modified files (66)**, from all tasks:

- `.gitignore`
- `Backend/DEPLOYMENT.md` (Task 14)
- `Backend/Dockerfile` (Task 14)
- `Backend/README.md`
- `Backend/RUNBOOK.md`
- `Backend/app/gmp/meal_plans/FIRESTORE.md`
- `Backend/app/gmp/meal_plans/backup.py`
- `Backend/app/gmp/meal_plans/identity.py`
- `Backend/app/gmp/meal_plans/library.py`
- `Backend/app/gmp/meal_plans/lifecycle.py`
- `Backend/app/gmp/meal_plans/orchestrator.py`
- `Backend/app/gmp/meal_plans/plan_store.py`
- `Backend/app/gmp/meal_plans/preflight.py` (Task 14)
- `Backend/app/gmp/meal_plans/rate_limit.py`
- `Backend/app/gmp/meal_plans/replacements.py`
- `Backend/app/main.py`
- `Backend/app/routers/gmp_meal_plans.py`
- `Backend/app/store.py`
- `Backend/demo/gmp_demo.py`
- `Backend/integration/dms_test_server.py`
- `Backend/integration/run_dms_integration.py`
- `Backend/requirements.txt` (Task 14)
- `Backend/tests/conftest.py`
- `Backend/tests/test_gmp_assessment.py`
- `Backend/tests/test_gmp_backup.py`
- `Backend/tests/test_gmp_calculated_targets.py`
- `Backend/tests/test_gmp_firestore_indexes.py` (Task 14)
- `Backend/tests/test_gmp_firestore_timeouts.py`
- `Backend/tests/test_gmp_m21_plan_requests.py`
- `Backend/tests/test_gmp_meal_plans.py`
- `Backend/tests/test_gmp_meal_plans_firestore.py`
- `Backend/tests/test_gmp_meal_replacement.py`
- `Backend/tests/test_gmp_preflight.py` (Task 14)
- `Backend/tests/test_gmp_production_engineering.py`
- `Backend/tests/test_gmp_production_engineering_firestore.py`
- `Backend/tests/test_gmp_released_configuration.py` (Task 14)
- `Backend/tests/test_gmp_security_contract.py`
- `Doctor_Hold_Dashboard/README.md`
- `Doctor_Hold_Dashboard/doctor_dashboard/js/data/gmp-clinician.js`
- `Doctor_Hold_Dashboard/doctor_dashboard/js/pages/gmp-hold.js`
- `Doctor_Hold_Dashboard/doctor_dashboard/js/ui/gmp-hold-ui.js`
- `Doctor_Hold_Dashboard/doctor_dashboard/tests/fixtures/gmp_clinician_contract.json`
- `Doctor_Hold_Dashboard/doctor_dashboard/tests/gmp-hold-contract.test.js`
- `Doctor_Hold_Dashboard/doctor_dashboard/tests/gmp-hold.test.js`
- `Doctor_Hold_Dashboard/patches/gmp_hold_dashboard_integration.patch`
- `Documentation/GMP_REMAINING_BLOCKERS.md`
- `Documentation/GMP_SCOPE_RECONCILIATION_AUDIT.md`
- `ML/README.md` (Task 14)
- `ML/data/release/gmp_release_settings_v1.json` (Task 14)
- `ML/dms_ml/meal_plan/assessment.py` (Task 14)
- `ML/dms_ml/meal_plan/catalogue.py`
- `ML/dms_ml/meal_plan/contracts.py`
- `ML/dms_ml/meal_plan/policy.py`
- `ML/dms_ml/meal_plan/release.py` (Task 14)
- `ML/dms_ml/meal_plan/target_protocol.py` (Task 14)
- `ML/dms_ml/meal_plan/targets.py` (Task 14)
- `ML/dms_ml/meal_plan/validator.py`
- `ML/pyproject.toml`
- `ML/scripts/build_release.py`
- `ML/tests/test_food_catalogue.py`
- `ML/tests/test_meal_plan.py`
- `ML/tests/test_meal_plan_generation.py` (Task 14)
- `ML/tests/test_release.py` (Task 14)
- `ML/tests/test_target_protocol.py`
- `Patient_App/README.md`
- `README.md`

**New files, not yet in Git (63):**

- `.github/workflows/ci.yml`
- `.vscode/settings.json`
- `Audits_And_Reports/GMP_COMPLETE_PROGRESS_AUDIT_AND_ROADMAP_2026-12-29.md`
- `Audits_And_Reports/GMP_CROSS_BACKEND_INTEGRATION_SCENARIOS_2026-12-29.md`
- `Audits_And_Reports/GMP_TASK10_ENGINEERING_PUSH_TO_75_2026-12-29.md`
- `Audits_And_Reports/GMP_TASK11_ENGINEERING_PUSH_TO_75_2026-12-29.md`
- `Audits_And_Reports/GMP_TASK12_CRITICAL_PATH_PREPARATION_2026-12-30.md`
- `Audits_And_Reports/GMP_TASK13_MAXIMUM_VERIFIED_PROGRESS_2026-12-30.md`
- `Audits_And_Reports/GMP_TASK14_MAJOR_BLOCKERS_80_PERCENT_EXECUTION_2026-12-30.md` (Task 14)
- `Audits_And_Reports/GMP_TASK3_INTEGRATION_VERIFICATION_2026-12-29.md`
- `Audits_And_Reports/GMP_TASK4_DART_WORKSPACE_AND_CI_2026-12-29.md`
- `Audits_And_Reports/GMP_TASK5_80_PERCENT_ENGINEERING_PUSH_2026-12-29.md`
- `Audits_And_Reports/GMP_TASK9_ENGINEERING_PUSH_TO_75_2026-12-29.md`
- `Audits_And_Reports/GMP_TEST_BASELINE_REPRODUCIBILITY_2026-12-29.md`
- `Audits_And_Reports/GMP_VERIFIED_ENGINEERING_RECONCILIATION_2026-12-29.md`
- `Audits_And_Reports/SUBMISSION_2026-12-29/GMP_80_TO_100_PERCENT_ROADMAP.md` (Task 14)
- `Audits_And_Reports/SUBMISSION_2026-12-29/GMP_DEPLOYMENT_AND_OPERATIONAL_GAPS.md` (Task 14)
- `Audits_And_Reports/SUBMISSION_2026-12-29/GMP_EXECUTIVE_SUMMARY.md` (Task 14)
- `Audits_And_Reports/SUBMISSION_2026-12-29/GMP_REMAINING_DECISIONS.md`
- `Audits_And_Reports/SUBMISSION_2026-12-29/GMP_REQUIREMENTS_TRACEABILITY.md` (Task 14)
- `Audits_And_Reports/SUBMISSION_2026-12-29/GMP_SECURITY_AND_SAFETY_REVIEW.md` (Task 14)
- `Audits_And_Reports/SUBMISSION_2026-12-29/GMP_TEST_EVIDENCE.md` (Task 14)
- `Audits_And_Reports/SUBMISSION_2026-12-29/GMP_VERIFIED_ENGINEERING_MATRIX.md` (Task 14)
- `Audits_And_Reports/SUBMISSION_2026-12-29/android_virtual_device_plan_ar.png`
- `Backend/.dockerignore` (Task 14)
- `Backend/TESTING.md` (Task 14)
- `Backend/app/body_limit.py`
- `Backend/app/gmp/meal_plans/metrics.py`
- `Backend/app/gmp/meal_plans/monitor.py`
- `Backend/app/gmp/meal_plans/release_inputs.py`
- `Backend/app/gmp/meal_plans/serve.py`
- `Backend/constraints.txt` (Task 14)
- `Backend/firebase.gmp-test.json` (Task 14)
- `Backend/firestore.gmp-test.rules` (Task 14)
- `Backend/integration/DMS_INTERFACES.md` (Task 14)
- `Backend/integration/dms_constraints.txt`
- `Backend/integration/dms_patches/measurement_local_date.patch` (Task 14)
- `Backend/integration/gmp_device_test.dart`
- `Backend/integration/gmp_live_screens_test.dart`
- `Backend/integration/gmp_test_server.py`
- `Backend/integration/lock_requirements.py` (Task 14)
- `Backend/integration/refuse_production_project.js` (Task 14)
- `Backend/integration/scenario_data.py`
- `Backend/integration/staging_check.py` (Task 14)
- `Backend/integration/synthetic_release.py` (Task 14)
- `Backend/requirements.lock.txt` (Task 14)
- `Backend/tests/test_gmp_commit_contention.py`
- `Backend/tests/test_gmp_container.py` (Task 14)
- `Backend/tests/test_gmp_cross_backend_scenarios.py` (Task 14)
- `Backend/tests/test_gmp_firestore_real_project.py`
- `Backend/tests/test_gmp_firestore_rules.py`
- `Backend/tests/test_gmp_monitoring.py`
- `Backend/tests/test_gmp_release_integrity.py`
- `Backend/tests/test_gmp_release_strict_json.py`
- `Backend/tests/test_gmp_serve.py`
- `Backend/tests/test_gmp_service_protection.py`
- `Backend/tests/test_gmp_staging_check.py` (Task 14)
- `Backend/tests/test_gmp_storage_failures.py`
- `Doctor_Hold_Dashboard/browser_tests/browser.mjs`
- `Doctor_Hold_Dashboard/browser_tests/hold-page.browser.mjs`
- `ML/data/release/gmp_target_protocol_settings_v1.json`
- `ML/scripts/build_target_protocol.py`
- `Patient_App/check_integration.py`
