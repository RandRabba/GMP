# GMP: local regression test report

30 December 2026. Windows 11, Python 3.13.8 and 3.12.16, Node 22.17.1, Flutter 3.44.1, Firestore emulator 1.22.0, Microsoft Edge. All patients, foods and sign-ins are synthetic.

**This file covers two tasks:** the 80% sprint (section S, the latest results) and, below it, the earlier local score improvement task (sections 1 to 5, unchanged).

## S. The 80% sprint

### S1. Results on the final code

**A skipped test is not a passed test. The rows overlap, so do not add them up.**

| Suite | Passed | Failed | Skipped | Before the sprint |
|---|---|---|---|---|
| Backend, Python 3.13 | 2,224 | 0 | 298 | 2,219 / 0 / 291 |
| Backend, Python 3.12 | 2,224 | 0 | 298 | 2,219 / 0 / 291 |
| Engine, Python 3.13 | 615 | 0 | 22 | The same |
| Engine, Python 3.12 | 615 | 0 | 22 | The same |
| Backend on Linux, Python 3.12 | 2,220 | 0 | 302 | Older code only |
| Engine on Linux, Python 3.12 | 614 | **1** | 22 | Older code only |
| GMP with the DMS code, SQLite | 76 | 0 | 0 | 76 |
| GMP with the DMS code, Firestore emulator | 76 | 0 | 0 | 76 |
| Access rules, emulator with the rules of DMS | 21 | 0 | 0 | 21 |
| Plan storage, emulator | 101 | 0 | 0 | 95 |
| Production engineering, emulator | 74 | 0 | 0 | 73 |
| Storage failures, indexes, backup and preferences, emulator | 92 | 0 | 0 | 92 |
| Timeouts, test-project check, monitoring, simultaneous writes, emulator | 103 | 0 | 0 | 102 |
| Spreadsheet tests, with openpyxl | 33 | 0 | 0 | 33 |
| Doctor's hold page in Edge | 13 | 0 | 0 | 13 |
| Dashboard unit tests | 408 | 0 | 1 | 408 / 0 / 1 |
| Patient app, widget tests | 60 | 0 | 4 | 60 / 0 / 4 |
| Patient app with live local servers | 22 | 0 | 0 | 22 |
| Patient app with the "too many requests" patch, in a copy | 68 | 0 | 0 | Not run |

- **5 new passed Backend tests:** 2 for the record size, 2 for requests sent twice, 1 for the request limiter.
- **7 more skipped Backend tests** are repetitions for the emulator. They passed there.
- **Never run:** the 8 Backend tests for a real Firebase project and the 7 engine tests for missing food files.

### S2. How Linux was tested

Docker is not installed here. The files of the official Python image (fixed digest), the locked packages and GMP's files, as Git would deliver them, ran on the Linux system of an Android virtual device. **This is not a built container and not GitHub.**

### S3. Failures during the work

| What failed | Cause | Result |
|---|---|---|
| Linux: `test_plans_replacements_critical_readings_and_clearances_at_the_same_time` | **A real defect:** a stored replacement was reported as refused | Fixed; passes |
| Linux: `test_the_same_experiment_gives_the_same_result_with_one_or_two_processes` | The test system: Android has no shared semaphores, so Python cannot start worker processes | **Still fails there.** Passes on Windows; expected to pass on GitHub's Ubuntu, not proven |
| First Linux start | My mistake: a start file without execute permission; no test ran | Started again |
| One app test with the patch | My mistake: the copy had no backend schema to compare with | 68 passed with it |
| New tests on the old code | Intended | Pass after the fixes |

### S4. Commands

The commands are those of section 4. In addition:

| Check | Command |
|---|---|
| First CI job, before a push | `git diff --check origin/main HEAD` |
| Workflow syntax | `actionlint .github/workflows/ci.yml` |
| App patch, in a copy of DMS | `git apply <patch>`, then `flutter test --no-pub test/gmp_*_test.dart` without the end-to-end tests |
| Linux | `python -m pytest -q tests` in `Backend` (with `PYTHONPATH=../ML`) and in `ML` |

---

# Earlier task: local score improvement

## 1. Results on the final code

**No test failed. A skipped test is not a passed test. The rows overlap, so do not add them up.**

| Suite | Passed | Failed | Skipped | At the start |
|---|---|---|---|---|
| Backend, Python 3.13 | 2,219 | 0 | 291 | 2,208 / 0 / 285 |
| Backend, Python 3.12 | 2,219 | 0 | 291 | 2,208 / 0 / 285 |
| Engine, Python 3.13 | 615 | 0 | 22 | 610 / 0 / 22 |
| Engine, Python 3.12 | 615 | 0 | 22 | 610 / 0 / 22 |
| GMP with the DMS code, SQLite | 76 | 0 | 0 | 76 |
| GMP with the DMS code, Firestore emulator | 76 | 0 | 0 | 76 |
| Access rules (security), emulator with the rules of DMS | 21 | 0 | 0 | 21 |
| Plan storage, emulator | 95 | 0 | 0 | 89 |
| Production engineering, emulator | 73 | 0 | 0 | 73 |
| Storage failures, indexes, backup and preferences, emulator | 92 | 0 | 0 | 92 |
| Database timeouts, emulator | 37 | 0 | 0 | Not run |
| Test-project check, monitoring and simultaneous writes, emulator | 65 | 0 | 0 | Not run |
| Spreadsheet tests, with openpyxl | 33 | 0 | 0 | 33 |
| Doctor's hold page in Edge | 13 | 0 | 0 | 13 |
| Dashboard unit tests | 408 | 0 | 1 | 408 / 0 / 1 |
| Patient app, widget tests | 60 | 0 | 4 | 60 |
| Patient app with live local servers | 22 | 0 | 0 | 22 |

"At the start" is the result of the previous task on the same code.

- **New passed tests:** 11 in Backend (6 account id cases, 5 random history tests) and 5 in the engine.
- **6 more skipped tests:** the plan storage file repeats the 6 account id cases on the emulator. They passed there (89 to 95).
- **Corrected gap:** the emulator cases for timeouts and for the test-project check were not in the previous report's list. They ran now and passed.

## 2. What never ran

| Tests | Why |
|---|---|
| 8 Backend tests | They need a real Firebase project |
| 7 engine tests | They need food source files that are not in the repository |
| 4 app tests | They need the address of a running demo server |
| 1 dashboard test | It needs the patient app's folder beside the dashboard |

All other skipped tests ran in another row of section 1.

## 3. Failures during the work

| What failed | Cause | Result |
|---|---|---|
| New tests for the two defects, on the old code | Intended: they show the defects | Pass after the fix |
| 3 of 10 deliberate errors not detected, first round | The random histories did not reach those rules | Extended; all 10 detected |
| One group of emulator tests did not start | My list contained a test name with a line break | Started again correctly; all 73 passed |

## 4. Commands

They ran on a clean copy of the repository. Test files were divided into groups that ran at the same time. The DMS code came from a copy of its public repository (commit `8dfa309`), not from the DMS working folder.

| Suite | Folder | Command |
|---|---|---|
| Backend | `Backend` | `PYTHONPATH=../ML python -m pytest -q tests` |
| Engine | `ML` | `python -m pytest -q tests` |
| New tests only | `Backend` | `PYTHONPATH=../ML python -m pytest -q tests/test_gmp_random_histories.py tests/test_gmp_meal_plans.py` |
| New tests only | `ML` | `python -m pytest -q tests/test_plan_corruption.py` |
| GMP with DMS | `Backend` | `python integration/run_dms_integration.py --dms-dir <copy>/backend --ml-dir ../ML --out <folder>`; for the emulator, set `FIRESTORE_EMULATOR_HOST` |
| Hold page | `Backend` | The same command with `--skip-scenarios --dashboard <copy>/doctor_dashboard` |
| App with live servers | `Backend` | The same command with `--skip-scenarios --patient-app <copy>/patient_interface` |
| App widget tests | `Patient_App` | `python check_integration.py --app <copy>/patient_interface --test` |
| Emulator suites | `Backend` | `FIRESTORE_EMULATOR_HOST=127.0.0.1:<port> python -m pytest -q <test file>` |
| Access rules | `Backend` | Start the emulator with `--rules <file>`, then `GMP_FIRESTORE_RULES_EMULATOR=127.0.0.1:<port> python -m pytest -q tests/test_gmp_firestore_rules.py` |
| Dashboard unit tests | Copy of the dashboard with GMP's files and patch, and `js/config.example.js` copied to `js/config.js` | `npm test` |

## 5. Not verified in this task

- CI on GitHub: it has never run.
- A built container, a hosted service, a real Firebase project, real sign-in, a physical phone.
- The Android virtual device and the Linux run: their last results are from Task 14 and were not repeated.
