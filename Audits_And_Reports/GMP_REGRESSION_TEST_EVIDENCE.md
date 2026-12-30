# GMP: regression test evidence

30 December 2026. Windows 11, Python 3.13.8 and 3.12.16, Node 22.17.1, Flutter 3.44.1, Firestore emulator 1.22.0, Microsoft Edge. All patients, foods and sign-ins are synthetic.

## 1. Results on the final code

**No test failed. A skipped test is not a passed test. The rows overlap, so do not add them up.**

| Suite | Passed | Failed | Skipped | At the start |
|---|---|---|---|---|
| Backend, Python 3.13 | 2,208 | 0 | 285 | 2,207 / 0 / 285 |
| Backend, Python 3.12 | 2,208 | 0 | 285 | Not run again at the start |
| Engine, Python 3.13 | 610 | 0 | 22 | 603 / 0 / 22 |
| Engine, Python 3.12 | 610 | 0 | 22 | Not run again at the start |
| GMP with the DMS code, SQLite | 76 | 0 | 0 | - |
| GMP with the DMS code, Firestore emulator | 76 | 0 | 0 | - |
| Access rules (security), emulator with the rules of DMS | 21 | 0 | 0 | - |
| Plan storage, emulator | 89 | 0 | 0 | - |
| Production engineering, emulator | 73 | 0 | 0 | - |
| Storage failures, emulator | 21 | 0 | 0 | - |
| Database indexes, emulator | 7 | 0 | 0 | - |
| Backup, emulator | 41 | 0 | 0 | - |
| Food preferences (R41), Backend, emulator | 23 | 0 | 0 | - |
| Food preferences (R41), engine | 19 | 0 | 0 | 16 |
| Exchange of unsafe foods (R40), engine | 30 | 0 | 0 | 30 |
| Second calculation for R40 (new) | 4 | 0 | 0 | - |
| Spreadsheet tests, with openpyxl | 33 | 0 | 0 | - |
| Doctor's hold page in Edge | 13 | 0 | 0 | - |
| Dashboard unit tests | 408 | 0 | 1 | - |
| Patient app, live local servers | 82 (60 + 22) | 0 | 0 | - |

**What the skipped tests need:** an emulator, the DMS code, openpyxl, food source files that are not in the repository, or a real Firebase project. Most of them ran in the other rows. **The tests for a real Firebase project and those for the missing food files did not run.** The skipped dashboard test needs the patient app's folder beside the dashboard.

## 2. Reproducible?

- **Backend and engine:** same result on both Python versions. The start and the end differ only by the 8 new tests.
- **GMP with DMS:** same result on both databases.
- **The random tests use fixed seeds**, so they repeat exactly.
- **The browser, app and emulator suites ran once on the final code.**

## 3. Failures during the work

| What failed | Cause | Result |
|---|---|---|
| New tests for the two preference defects, on the old code | Intended: they show the defects | Pass after the fix |
| 21 access-rule tests, first run | My mistake: the emulator was started without a rules file | 21 of 21 passed when started as `Backend/TESTING.md` describes |
| 35 dashboard unit tests, first run | My mistake: the copy had no `js/config.js`, which is not in the public DMS repository | 408 passed with the example configuration |

## 4. Do the tests detect mistakes?

11 deliberate errors were put into temporary copies, one at a time, in the exchange, the preferences and the portion order. **All 11 were detected.**

## 5. Commands

They ran on a clean copy of the repository. Test files were divided into groups that ran at the same time. The DMS code came from a copy of its public repository (commit `8dfa309`), not from the DMS working folder.

| Suite | Folder | Command |
|---|---|---|
| Backend | `Backend` | `PYTHONPATH=../ML python -m pytest -q tests` |
| Engine | `ML` | `python -m pytest -q tests` |
| GMP with DMS | `Backend` | `python integration/run_dms_integration.py --dms-dir <copy>/backend --ml-dir ../ML --out <folder>`; for the emulator, set `FIRESTORE_EMULATOR_HOST` |
| Hold page | `Backend` | The same command with `--skip-scenarios --dashboard <copy>/doctor_dashboard` |
| Patient app | `Backend` | The same command with `--skip-scenarios --patient-app <copy>/patient_interface` |
| Emulator suites | `Backend` | `FIRESTORE_EMULATOR_HOST=127.0.0.1:<port> python -m pytest -q <test file>` |
| Access rules | `Backend` | Start the emulator with `--rules <file>`, then `GMP_FIRESTORE_RULES_EMULATOR=127.0.0.1:<port> python -m pytest -q tests/test_gmp_firestore_rules.py` |
| Dashboard unit tests | Copy of the dashboard with GMP's files and patch, and `js/config.example.js` copied to `js/config.js` | `npm test` |

## 6. Not run in this task

- CI on GitHub: it has never run.
- A built container, a hosted service, a real Firebase project, real sign-in, a physical phone.
- The Android virtual device and the Linux run. Their last results are from Task 14 and were not repeated.
