# GMP Task 13: maximum verified progress

30 December 2026. For the project lead.

## 1. Executive summary

**The score did not change.** Ten real defects were found and fixed, but they belong to requirements that already had 100%.

- **The most important fix:** when Google's sign-in certificates could not be fetched, GMP answered 401. The app then told patients that their session had expired, and the monitor noticed nothing. GMP now answers 503 "try again" and recovers by itself.
- **Production is harder to misconfigure:** it no longer starts when storage points to a test emulator, or with a wrong key file.
- **A gap in the evidence is closed:** the access rules of Firestore were tested for the first time, on the emulator. No client can reach GMP's data directly.
- **No requirement can rise through work in GMP alone.** All 22 open requirements were checked again. Section 3 also explains five possible increases that were rejected.

## 2. Baseline and final scores

| Score (of 94.5 points) | Before | After | Missing to 75% | Missing to 80% |
|---|---|---|---|---|
| Declared | 67.65 = 71.6% | 67.65 = **71.6%** | 3.225 points | 7.95 points |
| Conservative (R11 at 30%, R32 and R34 at 60%) | 65.95 = 69.8% | 65.95 = **69.8%** | 4.925 points | 9.65 points |

## 3. Requirements investigated

**How:** the matrix, the traceability document and the test evidence were read for all 45. For the service (sign-in, API, plan requests, replacement, storage, configuration, monitoring), the code was read again and attacked with about 1,800 malformed requests. The engine's code was not read again in full; its evidence was checked and its suite was run again.

### Complete, still 100% (23)

| Requirements | Result of the check |
|---|---|
| R24 sign-in, R28 API, R34 monitoring, R35 configuration checks, R36 rate limits | **Defects found and fixed**, section 4. The existing tests had not covered these cases |
| R07, R25, R26, R27, R29, R32, R39, R42, R43, R45 | No new defect. Verified again with both backends or the app |
| R02, R03, R12, R13, R14, R19, R20, R44 | No new defect. Verified again by the engine and backend suites |

### Open (22)

| ID | Requirement | Score | What is missing | Can GMP alone close it? |
|---|---|---|---|---|
| R01 | Plans of 7 to 90 days for real patients | 60% | Approved release, more meals | No |
| R04 | Personal portions | 60% | 6 approved values | No |
| R05 | Variety | 60% | 2 approved values, more meals | No |
| R06 | No approval step per patient | 60% | 21 release settings, a reviewer | No |
| R08 | Age, sex, height, weight, BMI | 60% | Approved protocol (D4) | No |
| R09 | Medications | 30% | Rule (D6); "none" cannot be stated in DMS | No |
| R10 | Glucose readings | 30% | Rule (D7); DMS sends no events | No |
| R11 | Targets without a doctor | 60% | Approved protocol (D4) | No |
| R15 | Food database | 30% | Approved foods (D5) | No |
| R16 | Enough meals | 30% | Reviewed meals | No |
| R17 | Arabic and English names | 30% | Real Arabic names (D5) | No |
| R18 | Bahrain food database | 30% | Licence and data | No |
| R21 | Plans for allergic patients | 30% | Allergen evidence | No |
| R22 | Plans for restricted patients | 30% | Restriction evidence | No |
| R23 | Patient-entered allergies | 60% | Decision D3 | No |
| R30 | "Too many requests" in the app | 30% | Patch in the DMS app | No |
| R31 | Firestore | 60% | A real test project | No |
| R33 | Deployment | 0% | Hosting, address, secrets | No |
| R37 | Automated tests | 60% | A green run on GitHub | No, needs a push |
| R38 | Real services, end to end | 30% | R33, real sign-in, a phone | No |
| R40 | Unsafe ingredients | 30% | A policy decision and approved rules | No |
| R41 | Food preferences | 0% | Decision D8 | No |

### Possible increases that were rejected

| ID | Argument for more points | Why it was rejected |
|---|---|---|
| R33 | Container file and start check exist, so 30% instead of 0% (+0.6) | The first audit already knew the container file and gave 0%, because the requirement is the deployment itself. Nothing is deployed |
| R30 | The patch exists and its tests pass, so 60% (+0.15) | The patients' app does not contain it |
| R23 | Both settings work across both backends, so 100% (+1.2) | D3 is open, and the function is off by default |
| R41 | An engine part could be built now, so 30% (+0.3) | It would treat D8 as decided. No patient data for it exist |
| R09 | Both existing settings are tested, so 60% (+0.3) | Which rule applies is the open decision D6 |

## 4. Improvements implemented

Every defect was reproduced before it was fixed.

| # | Requirement | Before | Now | Code |
|---|---|---|---|---|
| 1 | R24, R34 | Google's certificates unavailable: 401 "sign in again", not counted as an outage, and a new attempt of up to 5 seconds for every request, one after another | 503 with a waiting time, counted by the monitor. One attempt at a time, at most every 5 seconds. Patients whose certificate is still valid are not affected | `Backend/app/gmp/meal_plans/identity.py` |
| 2 | R24, R28 | Damaged certificate: internal error 500 | 503 | The same |
| 3 | R35 | Production started with `FIRESTORE_EMULATOR_HOST` set: patient data would go to an emulator | The start is refused | `Backend/app/gmp/meal_plans/preflight.py` |
| 4 | R35 | Any file was accepted as the key file | A file that is no service-account key is refused. Its content is never shown | The same |
| 5 | R36 | The preview had no rate limit, although each call asks the System Backend | 30 per minute and patient | `Backend/app/gmp/meal_plans/rate_limit.py`, `Backend/app/routers/gmp_meal_plans.py` |
| 6 | R28 | A request without sign-in could be of any size and was read completely | More than 5 MB is refused with 413 before it is in memory | `Backend/app/body_limit.py` |
| 7 | R28, R31 | Several first requests at the same moment after a start: 3 of 4 failed | They share one storage client | `Backend/app/store.py` |
| 8 | R28 | Numbers like `1e99999` or broken characters: internal error 500, which also raises an alert | 422 | `Backend/app/main.py` |
| 9 | R28 | A preview at the end of the calendar (year 9999), with a target protocol: 500 | 422 | `Backend/app/gmp/meal_plans/orchestrator.py` |
| 10 | Repository | `.jwt_secret`, a random secret that local runs create, was not ignored by Git, although the code said so | Ignored | `.gitignore` |

- **For the project lead to confirm:** 30 previews per minute, 5 MB and 5 seconds are engineering values, like the existing limits.
- **Not changed:** clinical rules, thresholds, targets, allergy and medication rules, doctor permissions, D1 to D12, the app and the doctor's page.
- **New test for the access rules:** `Backend/tests/test_gmp_firestore_rules.py`, with instructions in `Backend/TESTING.md`, section 4b.
- **Documents updated:** `Backend/DEPLOYMENT.md`, `Backend/RUNBOOK.md`, `Backend/TESTING.md` and five files in `SUBMISSION_2026-12-29`.

## 5. Tests run

**All results are from Task 13, on the final code, unless marked.** The rows overlap and must not be added up. Skipped is not passed.

Environment: Windows 11; Python 3.13 and 3.12; Flutter 3.44.1; Firestore emulator 1.22.0; Microsoft Edge. The tests ran in a clean copy with Linux line endings. The System Backend and the app came from an earlier copy of DMS at commit `8dfa3099008bc999409c3e388534318bff882bbc`.

| Suite | Command | Passed | Failed | Skipped |
|---|---|---|---|---|
| Backend, 3.13 and 3.12 (each) | `python -m pytest tests` in `Backend` | 2,132 | 0 | 278 |
| Engine, 3.13 and 3.12 (each) | `python -m pytest tests` in `ML` | 517 | 0 | 7 |
| Storage on the emulator | `python -m pytest tests/test_gmp_meal_plans_firestore.py tests/test_gmp_firestore_timeouts.py tests/test_gmp_production_engineering_firestore.py` | 199 | 0 | 0 |
| Access rules: DMS's rules, and the rules for a test project (each) | `python -m pytest tests/test_gmp_firestore_rules.py` | 19 | 0 | 0 |
| Rehearsal of the tests for a real project | `python -m pytest tests/test_gmp_firestore_real_project.py` | 14 | 0 | 1 |
| Cross-backend, SQLite | `python integration/run_dms_integration.py --dms-dir <copy> --ml-dir ../ML --out <folder>` | 72 | 0 | 0 |
| Cross-backend, emulator | The same, with `FIRESTORE_EMULATOR_HOST` | 72 | 0 | 0 |
| App screens, live servers | The same, with `--skip-scenarios --patient-app <copy>` | 82 | 0 | 0 |
| Doctor's page in Edge | The same, with `--skip-scenarios --dashboard <copy>` | 13 | 0 | 0 |
| App with the prepared R30 patch | `flutter test` for the GMP tests, in a patched copy | 65 | 0 | 0 |
| Dart analyzer | `python Patient_App/check_integration.py --app <copy> --analyze` | No issues | | |
| CI file | `actionlint .github/workflows/ci.yml` | No errors | | |
| Whole app on an Android virtual device | **Carried forward from 29 December** | 4 | 0 | 0 |

- **New: 55 test cases.** 36 run in the Backend suite. 19 need an emulator with access rules and are skipped there.
- **The long suites ran in parallel parts;** the parts together are the whole suite.
- **Control for the access rules:** with rules that let every signed-in user in, 9 of the 19 tests failed, as they should.
- **Search for internal errors:** 1,224 malformed requests to every GMP route, then about 600 with damaged patient data and extreme dates. After the fixes, the second set gave none. These were one-time scripts; the cases that failed are now permanent tests.
- **App with the R30 patch:** the first run had 1 failure, because the copy lacked a DMS folder that one test reads. With the folder, all passed.
- **Not performed:** GitHub Actions, Linux, the container build, real Firebase, real sign-in, hosting, a physical phone.

## 6. Requirements promoted

**None.** The rubric gives 100% for proof across the actual components, 60% for work that is built and tested with synthetic data only, and 30% when an essential part is missing. The five requirements improved here already had 100%. For the 22 open ones, the missing part is outside GMP.

The access rules are new evidence for R31, but it stays at 60%: they were tested on an emulator, not on a real project.

## 7. Remaining work in GMP alone

**Nothing that would raise a score.** Small useful items remain:

| Item | Benefit | Why it was not done now |
|---|---|---|
| Access rules and the doctor's page as CI jobs | Wider automatic checks | CI has never run. Adding untried jobs before the first run makes a green result less likely |
| A shared rate limit for several server instances | A strict limit | Depends on the hosting choice |
| Stopping an instance in the middle of a request | Proof on the real platform | Failures of every single storage operation are already tested |

## 8. External blockers and approvals

| Blocker | Requirements | Who |
|---|---|---|
| Permission to commit and push, and a pull request | R37 | Project lead |
| Patch in the DMS app | R30 | DMS team |
| D3 | R23 | Doctor, project lead |
| A non-production Firebase project | R31 | Project lead |
| Hosting, real sign-in, a phone | R33, R38 | Project lead |
| Release values, a reviewer, D4 | R01, R04, R05, R06, R08, R11 | Doctor, nutrition specialist, project lead |
| D5, food data, allergen and restriction evidence | R15 to R18, R21, R22 | Data owner, nutrition specialist |
| D6, D7, and changes in DMS | R09, R10 | Doctor, DMS team |
| D8; policy for unsafe ingredients | R41; R40 | Project lead, nutrition specialist |

The full decision register is in `GMP_TASK12_CRITICAL_PATH_PREPARATION_2026-12-30.md`, section 3. D3 to D12 are all open.

## 9. Next actions, ranked

Totals assume that every step above is also done: declared / conservative.

| # | Action | Requirement | Points | Outside effort | Total after |
|---|---|---|---|---|---|
| 1 | Allow commit and push, open a pull request, get all jobs green | R37 | +0.8 | Small | 72.4 / 70.6 |
| 2 | Decide D3 and set it in DMS | R23 | +1.2 | Small | 73.7 / 71.9 |
| 3 | Create a Firebase test project and run the prepared test (guide: Task 12 report, section 5) | R31 | +1.2 | Medium | 74.97, just below 75 / 73.2 |
| 4 | Apply the patch in the DMS app | R30 | +0.35 | Small | **75.3** / 73.5 |
| 5 | Choose hosting; test with real sign-in and a phone | R33, R38 | +3.4 | Large | 78.9 / 77.1 |
| 6 | Approve the release values and the target protocol | R04, R05, R06, R08, R11 | +4.4 (conservative +5.3) | Large | **83.6 / 82.8** |

Action 1 comes first for another reason too: all work since the first commit exists only on this computer.

## 10. Repository integrity

| Check | Before | After |
|---|---|---|
| Branch and commit | `main`, `bc35533b76ec4aa323e3814d39425c32f7e15c18` | The same |
| Modified, new files | 61, 47 | 64, 51 |
| Staged files, stashes, local branches | 0, 0, only `main` | The same |
| `git diff --check` | Clean | Clean |

- **Nothing was discarded.** All 369 files from the start still exist. 19 of them were changed, all named in section 4 or listed here: `test_gmp_preflight.py`, `test_gmp_production_engineering.py` and `test_gmp_serve.py` in `Backend/tests`. `GMP_TEST_EVIDENCE.md` in `SUBMISSION_2026-12-29` marks every one.
- **4 new files:** `Backend/app/body_limit.py`, `Backend/tests/test_gmp_service_protection.py`, `Backend/tests/test_gmp_firestore_rules.py` and this report.
- **One file was created by mistake and removed:** a local check created `Backend/.jwt_secret`. This led to finding 10.
- **Tested copy:** the code, tests, app files and doctor's page are the same as in the repository.
- **Secrets:** a search for known key patterns in the changed and new files found none. **Release registries:** not touched, still empty.
- **DMS-Backend was not modified.** As instructed, its folder was not opened, so its checksums were not calculated again. No command of this task used it.
- **No commit, push, deployment, staging, stash or new branch.** No real Firebase project was contacted, and no credentials or real patient data were used.
- The emulators started for this task are stopped.
