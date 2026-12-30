# GMP: 80% completion sprint report

30 December 2026. For the project lead and the supervisor. All evidence uses synthetic data. **An engineering score is not clinical readiness.**

## 1. Result

**80% was not reached. It stays conditional on work outside GMP.**

| | Start | End | Points gained |
|---|---|---|---|
| **Declared** | 68.55 of 94.5 = 72.5% | **68.55 = 72.5%** | **0** |
| **Conservative** | 65.95 of 94.5 = 69.8% | **65.95 = 69.8%** | **0** |

All 45 requirements were compared with the original rubric again. No open one can be completed inside GMP. The sprint therefore looked for defects that could stop the next steps, and found five. **All five are fixed.**

## 2. Defects found and fixed

| Requirement | Defect | Effect | Now |
|---|---|---|---|
| R37 | The first CI job refuses spaces at the end of a line, but patch files need them | **Your first push would have failed** | A new `.gitattributes` exempts patch files. A simulated push of all your work passes this job |
| R25, R26 | The same meal replacement sent twice: the slower copy answered "refused", although the meal had been replaced | The patient sees a refusal for a change that happened | Both copies answer "replaced" |
| R26, R28 | The same case for a plan request, when patient data changed in between | The same | Both copies return the plan |
| R27, R31 | A patient's record is one Firestore document of at most 1 MiB, and it grew without limit | After about 1,900 plans, nothing more could be stored for this patient, **not even a critical reading, a hold or its clearance** | New plans stop at about 1,600, with a clear answer. The critical path keeps working |
| R36 | The request limiter kept every user in memory until a restart | Memory grew slowly | Inactive users are removed |

The replacement defect appeared only when the tests ran on Linux.

## 3. All open requirements

| Class | Requirements | Points left |
|---|---|---|
| A. Fully achievable locally today | None | 0 |
| B. Achievable after a small change in GMP | None | 0 |
| C. Built, needs approval | R01, R04, R05, R06, R08, R09, R11, R23, R40 | 8.3 |
| D. Needs GitHub, Firebase, hosting, DMS or a phone | R10, R30, R31, R33, R37, R38, R41 | 7.85 |
| E. Needs licensed or approved data | R15, R16, R17, R18, R21, R22 | 9.8 |
| **Total** | **22** | **25.95** |

- R09 and R41 also need work in DMS or the app after the decision.
- R01 also needs more approved meals.
- The missing evidence for each requirement is in `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 2.

## 4. The requirements you named

| ID | Done in this sprint | Score |
|---|---|---|
| R23 | Both settings tested again across the backends. Decision text for the doctor written. **Correction:** answer (b), "only 'I have none'", is not built and needs a small change in DMS | 60% |
| R30 | The patch was checked on a copy of the public DMS commit: it applies, can be removed, and 68 app tests pass with it | 30% |
| R31 | Record size limited; long random histories and the emulator cases of the timeouts now pass on the emulator | 60% |
| R33 | GMP's tests ran on Linux with the files of the official Python image. **No container was built**, because Docker is not installed | 0% |
| R37 | One blocker for the first run removed; the emulator job now also runs the test-project check; workflow syntax checked | 60% |
| R38 | Repeated with local servers: app, doctor's page and both backends | 30% |
| R04, R05, R08, R11 | Checked: the forms, checks and gates exist, and the values are blank. No change was needed | Unchanged |
| R15, R16, R17, R18, R21, R22 | Checked: the evidence tools and worksheets exist. Only real data is missing; none was invented | Unchanged |

## 5. Tests

**No test failed on Windows. One engine test failed on Linux, because of the test system** (section 3 of the test report). Rows overlap; do not add them up.

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| Backend, Python 3.13 and 3.12, each | 2,224 | 0 | 298 |
| Engine, Python 3.13 and 3.12, each | 615 | 0 | 22 |
| Backend on Linux, Python 3.12 | 2,220 | 0 | 302 |
| Engine on Linux, Python 3.12 | 614 | 1 | 22 |
| GMP with the DMS code, SQLite and emulator, each | 76 | 0 | 0 |

All suites and commands: `GMP_LOCAL_REGRESSION_TEST_REPORT.md`.

## 6. Files

| Files | Change |
|---|---|
| `.gitattributes` | New |
| `.github/workflows/ci.yml` | One more test file in the emulator job |
| `Backend/app/gmp/meal_plans/orchestrator.py`, `replacements.py`, `plan_store.py`, `rate_limit.py` | The fixes of section 2 |
| `Backend/app/gmp/meal_plans/FIRESTORE.md` | Size of a patient's record |
| `Backend/tests/test_gmp_record_size.py` | New, 2 tests |
| `Backend/tests/test_gmp_meal_replacement.py`, `test_gmp_production_engineering.py`, `test_gmp_meal_plans_firestore.py` | 3 new tests; the random histories and the record size also run on the emulator |
| This report, `GMP_EXTERNAL_INTEGRATION_HANDOFF.md`, `GMP_FINAL_BLOCKERS_AND_OWNER_ACTIONS.md` | New |
| Four reports of the last task and three files in `SUBMISSION_2026-12-29/` | Dated additions; earlier results kept |

No file in GMP was deleted.

## 7. Unresolved

- **Old plans cannot be archived yet.** A patient who reaches the new limit gets no new plan until this is built. It needs decision D9 (how long plans are kept).
- **Every change stores the whole patient record again**, and old copies are never deleted. This costs storage. It also belongs to D9.
- **A glucose reading with a future measurement time is accepted.** This belongs to D7.
- **15 spreadsheet tests are skipped in CI**, because the engine job does not install openpyxl. They pass locally.
- **The container image has never been built.** The CI job for it is the most likely one to fail.

## 8. Route to 80%

75.6 points are needed. The full list of actions is in `GMP_FINAL_BLOCKERS_AND_OWNER_ACTIONS.md`.

| Step | Points | Declared total |
|---|---|---|
| 1. Green CI run (R37) | 0.8 | 69.35 (73.4%) |
| 2. App patch in DMS (R30) | 0.35 | 69.70 (73.8%) |
| 3. Decision D3, then the repeated tests (R23) | 1.2 | 70.90 (75.0%) |
| 4. Firebase test project (R31) | 1.2 | 72.10 (76.3%) |
| 5. Hosting for a test version (R33) | 2.0 | 74.10 (78.4%) |
| 6. Synthetic patient on a phone (R38) | 1.4 | 75.50 (79.9%) |
| 7. Approved variety values (R05) or portion values (R04) | 0.4 or 0.8 | **75.90 (80.3%) or more** |

All seven are needed. The points are estimates until each step is verified.

## 9. Safety check

| Rule | Result |
|---|---|
| DMS working folder | Not opened. Tests used a separate copy of the public repository |
| Firebase | Not contacted, nothing deployed; only the local emulator |
| Git | HEAD is still `64932e0`; nothing staged, committed or pushed. The simulated push used a separate temporary repository |
| Clinical values and food approvals | None invented or changed; D3 to D12 remain open |
| Existing tests | None removed or weakened |
