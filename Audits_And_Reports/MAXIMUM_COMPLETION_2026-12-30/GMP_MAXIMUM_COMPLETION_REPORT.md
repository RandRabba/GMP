# GMP: maximum completion report

30 December 2026.

## Result

| | Before | After | Gain |
|---|---|---|---|
| **Declared** | 67.65 of 94.5 = 71.6% | **68.55 of 94.5 = 72.5%** | **+0.9 points** |
| **Conservative** | 65.95 of 94.5 = 69.8% | **65.95 of 94.5 = 69.8%** | 0 |

**75% was not reached.** The missing 2.325 points need a push to GitHub, decisions, approved data, hosting or changes in DMS. More code in GMP cannot earn them.

The percentage measures engineering only. GMP is not clinically approved, and it refuses every real plan request, because nothing has been released.

## Requirements improved

| ID | Before | After | Points | Why, and why not more |
|---|---|---|---|---|
| R40: exchange an unsafe or unsuitable ingredient | 30% | 60% | +0.6 | The unsafe case was missing in GMP's code. It is now built and tested with invented rules. 100% needs a decision and approved rules |
| R41: food preferences | 0% | 30% | +0.3 | Storage, interface and ranking exist, switched off. The app has no screen, and D8 is open |

**The conservative result ignores both,** because nobody has decided yet that GMP should have these functions.

## Priority matrix

It was made before the work, ranked by the points that seemed possible.

| Rank | Candidate | Possible | Decision taken |
|---|---|---|---|
| 1 | R40, unsafe ingredient | 0.6 | Built |
| 2 | R10, glucose readings | 0.6 | **Not built.** DMS sends no events, so the requirement would stay incomplete. Which rule links readings to meals is itself the open clinical question (D7) |
| 3 | R41, preferences | 0.3 | Built, without an app screen |
| 4 | R09, medications | 0.3 | **Not built.** The allow-or-block rule exists. DMS cannot state "no medication", and rules per medicine need a clinician (D6) |
| - | All other open requirements | 0 | Blocked outside GMP |

## Other improvements without points

- **Two defects in the doctor's hold page were fixed:** a DMS outage was shown as a missing account id, and a failed clearance erased the doctor's text.
- **Older backups can still be restored,** although GMP now stores one more kind of record.

## Tests

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| Backend, Python 3.13 and 3.12 (each) | 2,207 | 0 | 285 |
| Engine, Python 3.13 and 3.12 (each) | 603 | 0 | 22 |
| GMP with the DMS System Backend, on SQLite and on the emulator (each) | 76 | 0 | 0 |
| Doctor's hold page in a browser | 13 | 0 | 0 |
| Patient app | 82 | 0 | 0 |

There are 74 new test cases: 47 engine, 22 backend, 2 across both backends, 2 for access rules and 1 for the dashboard. The other suites, the reasons for the skips and the comparison with before are in `GMP_IMPLEMENTATION_EVIDENCE.md`.

## Files changed

- **Engine (`ML/`):** in `dms_ml/meal_plan/`: `builder.py`, `contracts.py`, `portions.py`, `preservation.py`, `release.py`, `replacement.py`, `restrictions.py`, `templates.py`, `validator.py`; and `README.md`.
- **Backend:** new `app/gmp/meal_plans/preferences.py`; changed in the same folder: `backup.py`, `orchestrator.py`, `plan_store.py`, `preflight.py`, `replacements.py`, `FIRESTORE.md`; also `app/routers/gmp_meal_plans.py`, `DEPLOYMENT.md`, `TESTING.md`.
- **Hold page (`Doctor_Hold_Dashboard/`):** `js/pages/gmp-hold.js`, `js/data/gmp-hold-patient.js`, two texts in the patch, `README.md`.
- **Tests:** three new files (`ML/tests/test_unsuitable_food_exchange.py`, `ML/tests/test_food_preferences.py`, `Backend/tests/test_gmp_food_preferences.py`); additions in `ML/tests/test_release.py`, `Backend/tests/test_gmp_cross_backend_scenarios.py` and the two dashboard test files.
- **Documents:** the decision form, six files in `SUBMISSION_2026-12-29/`, and the four reports in this folder.

The earlier uncommitted changes were kept. The package hashes that had been added to `Backend/requirements.lock.txt` match the files published on PyPI; the file was not touched.

## Still open

`GMP_REMAINING_BLOCKERS.md` lists every blocker, the clinical approvals still required, and the Firebase and DMS work that was deferred on purpose. `GMP_REQUIREMENT_SCORE_LEDGER.md` has all 45 requirements.
