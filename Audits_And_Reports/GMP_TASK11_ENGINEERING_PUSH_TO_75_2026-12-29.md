# GMP Task 11: engineering push toward 75% and 80%

29 and 30 December 2026. All patients, plans and foods in the tests are synthetic. This report measures engineering, not clinical readiness.

## 1. Executive summary

**75% was not reached. The score is unchanged: 71.6% declared, 69.8% conservative. 0 weighted points were gained.**

| Metric | Before Task 11 | After Task 11 |
|---|---:|---:|
| Declared engineering completion | 71.6% | 71.6% |
| Conservative engineering completion | 69.8% | 69.8% |
| Weighted points | 67.65 (conservative 65.95) | 67.65 (conservative 65.95) |
| Integration verified | 50.8% (23 of 45) | 50.8% (23 of 45) |
| Deployment verified | 0% | 0% |
| Requirements with passing tests | 74.1% (32 of 45) | 74.1% (32 of 45) |

- **A hidden obstacle was removed.** The way to 75% needs storage tests on a real Firebase project (R31), but every storage test refused to run anywhere except on the local emulator. A test file for a real project now exists.
- **Two weaknesses on a real network were fixed:** slow storing of long plans, and storage errors whose cause was not logged.
- **An error in Task 10 was corrected:** its fix for the clock of the app tests did not work on Windows.
- **A defect was found in DMS** (section 6). DMS was not changed.

## 2. Starting repository state

- Branch `main`, HEAD `bc35533b76ec4aa323e3814d39425c32f7e15c18`, nothing staged.
- 61 modified and 44 new files, all from Tasks 1 to 10. The SHA-256 of all 366 files was recorded before the first change.
- DMS-Backend: HEAD `8dfa3099008bc999409c3e388534318bff882bbc`.

## 3. Task 10 findings confirmed or corrected

| Statement in Task 10 | Result |
|---|---|
| Declared 67.65 and conservative 65.95 points | Confirmed; the 22 open requirements add up to the missing 26.85 |
| No open requirement can advance inside GMP alone | Confirmed |
| Backend 2,081 and engine 517 tests pass | Confirmed; the backend now has more tests |
| The app tests are corrected for the time zone | **Wrong.** 15 of 82 failed again after midnight. Corrected now |
| R31 needs only a Firebase project | **Incomplete.** No test could run there. Corrected now |

Older reports say that the R30 patch applies cleanly. That depends on line endings: in this Windows folder it is refused by a copy of DMS with Linux line endings. With `git apply --ignore-whitespace` it applies in both cases. `Patient_App/README.md` now says so.

## 4. Requirements audited

All 45 were checked. 23 are at 100%. The other 22:

| ID | Declared | Conservative | Points missing | Missing criterion | Needs | Can its rating rise in GMP alone? |
|---|---|---|---|---|---|---|
| R01 | 60% | 60% | 1.2 | Approved release, many more meals | Clinical approval, data | No |
| R04 | 60% | 60% | 0.8 | 6 portion values | Clinical approval | No |
| R05 | 60% | 60% | 0.4 | 2 variety values | Clinical approval | No |
| R06 | 60% | 60% | 1.2 | 21 release settings, a reviewer | Clinical approval | No |
| R08 | 60% | 60% | 0.8 | Approved protocol (D4) | Clinical approval, perhaps DMS | No |
| R09 | 30% | 30% | 0.7 | Medication rule (D6) | Clinical decision, DMS | No |
| R10 | 30% | 30% | 1.4 | Glucose rules (D7), events from DMS | Clinical decision, DMS | No |
| R11 | 60% | 30% | 1.2 | Approved protocol (D4) | Clinical approval, perhaps DMS | No |
| R15 | 30% | 30% | 2.1 | Approved foods | Data, clinical approval | No |
| R16 | 30% | 30% | 2.1 | Approved meals | Data, clinical approval | No |
| R17 | 30% | 30% | 1.4 | Arabic names | Approved source | No |
| R18 | 30% | 30% | 0.7 | Bahrain food database | Licence | No |
| R21 | 30% | 30% | 2.1 | Allergen evidence | Data | No |
| R22 | 30% | 30% | 1.4 | Restriction data | Data | No |
| R23 | 60% | 60% | 1.2 | Decision D3 | Decision | No |
| R30 | 30% | 30% | 0.35 | Patch applied in the app | DMS | No |
| R31 | 60% | 60% | 1.2 | Tests on a real project | Firebase project | No |
| R33 | 0% | 0% | 2.0 | Hosting, address, secrets | Platform | No |
| R37 | 60% | 60% | 0.8 | Green run on GitHub | Permission to push | No |
| R38 | 30% | 30% | 1.4 | Real sign-in and a phone | Platform, phone | No |
| R40 | 30% | 30% | 1.4 | Rule for unsafe ingredients | Decision, clinical approval | No |
| R41 | 0% | 0% | 1.0 | Decision D8 | Decision | No |

R32 and R34 are at 100% declared and 60% conservative (0.4 points each).

**Priority chosen:** the external steps that lead to 75% (R31, R37, R30, R33), because a hidden problem there would cost the most time later.

## 5. Work completed

| ID | Work | Effect on the score |
|---|---|---|
| **R31** | **Tests for a real project:** `Backend/tests/test_gmp_firestore_real_project.py`. They check every query and its index, plans of 7 and 90 days, repeated and simultaneous requests, a hold, a restore, and that nobody can read the data without the service account | None until they pass on a real project |
| **R31, R28, R01** | **Faster storing over a network:** up to 8 days of a plan are written at the same time. The plan still becomes visible only after everything is stored | None |
| **R34, R31** | **The log names the cause** of each Firestore failure, without ids | None; already 100% declared |
| **R37** | Every package in the fixed list exists for Linux on Python 3.12 and 3.13. The fixed versions of the GitHub actions, Flutter and DMS match their names. The app tests now use the clock of Bahrain, so they should not depend on the hour any more | None until CI runs |
| **R33** | The service was started with only the folders that the container contains: it refuses an empty production configuration, and starts and answers its health check in development mode | None; the image was not built |
| **R30** | The patch and the server's `Retry-After` answer were checked, and the instructions corrected | None until DMS applies it |
| **R23** | Decision needed: may allergies and restrictions entered by patients be used without a doctor's review? Until then GMP refuses the plan. Both answers work and are tested | None until D3 is decided |

**Safety of the tests for a real project:**

- The project id must match the service-account file.
- A database with any GMP document that the tests did not write is refused before the first write.
- They delete only GMP collections, and only their own synthetic data.

## 6. Defects discovered and fixed

| # | ID | Before | After |
|---|---|---|---|
| 1 | R31 | The storage tests could not run on a real project | A separate, protected test file |
| 2 | R34 | A missing index or permission made every request answer 503, and the log showed only the status. Reproduced with injected errors | An error line with operation, collection and cause |
| 3 | R31 | With a simulated delay of 0.1 seconds per operation, a 90-day plan took 11.3 seconds to create. Replacing one meal stores all days again | 2.4 seconds |
| 4 | R37 | App tests: Windows read the time zone name `Asia/Bahrain` as UTC, so the tests sent yesterday's date (mistake from Task 10) | `TZ=AST-3`, which is Bahrain's time on Windows and Linux |
| 5 | R37 | A test helper that loses one storage answer lost several when days are written at the same time | It loses exactly one, as intended |

Regression tests exist for 2 and 3. For 4, the app suite itself is the proof.

**Defect found in DMS, not changed:** between 00:00 and 03:00 in Bahrain, a patient cannot save a height or weight dated today. The System Backend compares the date with the UTC date and answers "a measurement cannot be dated in the future" (`backend/app/services/patient_info.py`, `measurement_record`). The DMS team should decide how to correct it. GMP's test now uses the UTC date there.

## 7. Files changed in Task 11

- **New:** `Backend/tests/test_gmp_firestore_real_project.py` and this report
- **Code:** `Backend/app/store.py`, `Backend/app/gmp/meal_plans/plan_store.py`
- **Tests and test tools:** `Backend/tests/test_gmp_firestore_timeouts.py`, `Backend/tests/test_gmp_commit_contention.py`, `Backend/integration/gmp_live_screens_test.dart`, `Patient_App/check_integration.py`
- **Guides:** `Backend/TESTING.md`, `Backend/RUNBOOK.md`, `Backend/DEPLOYMENT.md`, `Backend/app/gmp/meal_plans/FIRESTORE.md`, `Patient_App/README.md`
- **Reports:** the Task 10 report (results and corrections), and in `SUBMISSION_2026-12-29/` the summary, matrix, roadmap, test evidence, security review and deployment gaps

`app/store.py` is shared with older DMS routes in this repository. Only its logging changed.

## 8. Tests and results

Windows 11; a copy of the final code with Linux line endings. The rows overlap. Do not add them up. A skipped test is not a passed test.

| Suite | Environment | Passed | Failed | Skipped | Command |
|---|---|---|---|---|---|
| Backend | Python 3.12 and 3.13 (each) | 2,094 | 0 | 259 | 1 |
| Engine | Python 3.12 and 3.13 (each) | 517 | 0 | 7 | 2 |
| Firestore emulator | Emulator 1.22.0, Python 3.13 | 199 | 0 | 0 | 3 |
| Tests for a real project, **rehearsal on the emulator** | The same | 12 | 0 | 1 | 4 |
| Cross-backend | SQLite | 72 | 0 | 0 | 5 |
| Cross-backend | Firestore emulator | 72 | 0 | 0 | 5, with the emulator |
| Patient app | Flutter 3.44.1 | 82 | 0 | 0 | 6 |
| Doctor's hold page | Microsoft Edge 159 | 13 | 0 | 0 | 7 |
| Dart analyzer | Flutter 3.44.1 | no issues | | | 8 |
| Workflow check | actionlint | no errors | | | 9 |

```
cd Backend                                                             # PYTHONPATH=../ML for 1, 3 and 4
1  python -m pytest tests
2  cd ../ML && python -m pytest tests
3  python -m pytest tests/test_gmp_meal_plans_firestore.py tests/test_gmp_firestore_timeouts.py \
       tests/test_gmp_production_engineering_firestore.py              # FIRESTORE_EMULATOR_HOST=127.0.0.1:<port>
4  python -m pytest -rs tests/test_gmp_firestore_real_project.py       # the same, and GMP_FIRESTORE_REAL_PROJECT=demo-gmp-real
5  python integration/run_dms_integration.py --dms-dir <DMS copy>/backend --ml-dir ../ML --out <folder>
6  the same with --skip-scenarios --patient-app <DMS copy>/patient_interface
7  the same with --skip-scenarios --dashboard <DMS copy>/doctor_dashboard
8  cd .. && python Patient_App/check_integration.py --app <DMS copy>/patient_interface --analyze
9  actionlint .github/workflows/ci.yml
```

**When they ran:** all code changes to GMP itself came before these runs. Afterwards only test files changed, and the suites that contain them were run again. The complete Backend suite ran before the last change to one test helper; the group with that file (71 tests) then passed again on both Python versions. The suites were split into parts that ran at the same time.

**Failures during the task:**

- 15 app tests: defect 4. After its correction one still failed, because of the DMS date rule in section 6.
- 2 emulator tests: defect 5. They passed in the complete run and in three more runs.
- Some new tests failed on their first run because of mistakes in the tests, for example an expected status of 200 instead of 201.

**The new tests were tested:** a missing index, put into a temporary copy, is reported by name. A database with another person's document is refused, and the document stays.

## 9. Declared and conservative scores

| | Before | After |
|---|---|---|
| Declared | 67.65 of 94.5 = 71.6% | **67.65 of 94.5 = 71.6%** |
| Conservative | 65.95 of 94.5 = 69.8% | **65.95 of 94.5 = 69.8%** |

**No requirement qualifies for a promotion.** The work is preparation, logging and speed. R31 needs a real project, R37 a run on GitHub, R33 a hosted system, and R30 a change in DMS.

## 10. Calculation

Weights and rules are unchanged: 45 requirements, 94.5 points.

- Declared: 94.5 - 26.85 (sum of the missing points in section 4) = **67.65**.
- Conservative: 67.65 - 0.9 (R11 at 30%) - 0.4 (R32 at 60%) - 0.4 (R34 at 60%) = **65.95**.

## 11. Remaining blockers to 75% (70.875 points)

Missing: 3.225 points declared, 4.925 conservative. The shortest route:

| Step | ID | Points | Declared | Conservative |
|---|---|---|---|---|
| 1. Push and open a pull request; all CI jobs green | R37 | 0.8 | 72.4% | 70.6% |
| 2. Apply the patch in the DMS app | R30 | 0.35 | 72.8% | 71.0% |
| 3. Decide D3 | R23 | 1.2 | 74.1% | 72.3% |
| 4. Run the new tests on a non-production Firebase project | R31 | 1.2 | **75.3%** | 73.5% |

## 12. Remaining blockers to 80% (75.6 points)

Missing: 7.95 points declared, 9.65 conservative.

| Step | ID | Points | Declared | Conservative |
|---|---|---|---|---|
| 5. Hosting, real sign-in and a phone | R33, R38 | 3.4 | 78.9% | 77.1% |
| 6. Approved release values and target protocol | R04, R05, R06, R08, R11 | 4.4 (conservative 5.3) | **83.6%** | **82.8%** |

80% needs step 6. None of these points is earned yet.

## 13. External decisions and approvals

| Action | Who | ID |
|---|---|---|
| Allow a commit on a new branch, a push to the **public** repository and a pull request | Project lead | R37 |
| Apply `Patient_App/patches/optional_rate_limit_429.patch` in DMS | Project lead, DMS team | R30 |
| Decide D3 | Doctor, project lead | R23 |
| Create a non-production Firebase project, deploy the indexes and provide a service account (`Backend/TESTING.md`, section 4a) | Project lead | R31 |
| Choose the hosting and provide a phone | Project lead | R33, R38 |
| Approve the release settings and the target protocol (D4) | Doctor, nutrition specialist | R04, R05, R06, R08, R11 |
| Correct the date rule for measurements | DMS team | - |

D1 and D2 are approved. D3 to D12 stay open.

## 14. Not tested or not verified

- **GitHub Actions** has never run.
- **The container image** was not built; Docker is not installed here.
- **Real Firebase or Firestore:** not used. Indexes, access rules, real delays and real sign-in are not verified. The delay in section 6 was simulated.
- **A physical phone:** not used. The Android virtual device test was not repeated; it passed 4 of 4 earlier on 29 December, and the app has not changed since.
- **Linux:** no test ran on a Linux system.
- **The dashboard's own unit tests** were not run again; no dashboard file changed in this task.
- Nobody independent has reviewed the code.

## 15. Git and repository integrity

- **NO COMMIT, NO PUSH, NO DEPLOY.** Branch `main`, HEAD `bc35533b76ec4aa323e3814d39425c32f7e15c18`, as at the start. No new branch, nothing staged, no stash.
- **The working tree is not clean, as intended:** 61 modified and 46 new files from all tasks. At the start there were 61 and 44; the two additional files are the new test file and this report.
- All 366 files from the start still exist. Only the files in section 7 differ.
- `git diff --check` is clean. The production registries are empty. A search for secrets in the changed files found nothing.
- **DMS-Backend is unchanged:** HEAD `8dfa3099008bc999409c3e388534318bff882bbc`, the same Git status as before, and the same SHA-256 for all 735 tracked files. The tests used a separate copy.
- The servers and emulators that this task started were stopped.
