# GMP Task 5: push towards 80% verified engineering completion

Date: 2026-12-29. Synthetic data only. This is engineering verification. It says nothing about clinical approval, use with real patients, or production readiness.

## Verdict: SUBSTANTIAL PROGRESS — BELOW 80%

| Measurement | Task 4 | Now |
|---|---|---|
| **Verified engineering completion** | 67.2% (63.55 of 94.5) | **68.2% (64.45 of 94.5)** |
| Requirements with passing tests | 69.8% (66), 30 of 45 | 70.9% (67), 31 of 45 |
| Integration verified | 45.5% (43), 20 of 45 | 45.5% (43), 20 of 45 |
| Deployment verified | 0% | 0% |

- **80% needs 75.6 points. 11.15 are missing.** They cannot be earned by more work inside GMP. They need clinical decisions, food data, real services, or changes in DMS-Backend.
- **Two requirements moved:** R17 (Arabic names) and R34 (monitoring), 0.9 points together.
- **Two defects were found and fixed.** Arabic names of released meals never reached the patient. Requests on a connection that had been idle for more than 5 seconds failed.
- **All suites pass**, with 27 new Python tests and 1 new app test.
- **The next 0.8 points need only your permission to push,** so that CI can run (R37).

## 1. Baseline and repository integrity

| Item | At the start | At the end |
|---|---|---|
| Branch, HEAD | `main`, `bc35533b76ec4aa323e3814d39425c32f7e15c18` = `origin/main` | The same |
| Staged | 0 | 0 |
| Modified | 39 | 49 |
| Untracked files | 23 | 27 (three new files and this report) |
| `git diff --check` | clean | clean |
| DMS tracked files | 735, identical to Task 4 | 735, identical |

- All 345 GMP files were hashed first. The work of Tasks 1 to 4 is present; only the files in section 5 differ, and none was removed.
- **Secrets:** no private key, service account, token, credentials file or local database was found among the tracked and untracked files. This was a search by file name and known key patterns, not a full security audit.
- **Generated and ignored:** only `Backend/integration/.dart_tool/`, the editor file from Task 4.
- **Synthetic data:** test fixtures, `ML/data/gmp_demo`, and the test release in `Backend/integration/synthetic_release.py`. All are labelled synthetic. The production registries are still empty.

## 2. Audit of the 45 requirements

**Scoring rule** (unchanged, from `GMP_VERIFIED_ENGINEERING_RECONCILIATION_2026-12-29.md`, section 2): integration or deployment verified 100%, locally verified 60%, an essential part missing 30%, absent 0%. "Integration verified" means proven locally across the real components, with test sign-in and synthetic patients. No requirement is deployment verified.

**Evidence per requirement.** Section 3.2 of that report lists the source files and tests of each requirement, and section 11 of the Task 3 report adds the later ones. All 64 files and 59 tests named in section 3.2 were checked again and exist, and their suites passed today. New evidence is in section 4 below.

| ID | Requirement | Weight | Before | Now | Points now | Highest proof | Still missing | Needs |
|---|---|---|---|---|---|---|---|---|
| R01 | Complete plans for 7, 14, 30 and 90 days for a real patient | 3 | 60% | 60% | 1.8 | Integration, synthetic settings | A release with approved values; many more meals | Clinical, data |
| R02 | Refuse other durations | 0.5 | 100% | 100% | 0.5 | Integration | - | - |
| R03 | Independent validation of every plan | 3 | 100% | 100% | 3 | Integration | - | - |
| R04 | Personal portion sizes within limits | 2 | 60% | 60% | 1.2 | Integration, synthetic limits | 6 approved portion values | Clinical |
| R05 | Meal variety | 1 | 60% | 60% | 0.6 | Integration, loosened limits | 2 variety values; more meals | Decision, data |
| R06 | Real patients without an approval step | 3 | 60% | 60% | 1.8 | Integration, synthetic settings | 21 blank release settings; no release registered | Clinical |
| R07 | Patient data from the System Backend | 3 | 100% | 100% | 3 | Integration | A deployed System Backend | - |
| R08 | Use age, sex, height, weight, BMI | 2 | 60% | 60% | 1.2 | Backend and engine | A released protocol; activity level is not collected | Clinical, DMS |
| R09 | Use medications | 1 | 30% | 30% | 0.3 | Unit | Medication rule (D6); a way to state "none" | Clinical, DMS |
| R10 | Use glucose readings and patterns | 2 | 30% | 30% | 0.6 | Integration, injected events | Classification and pattern rule (D7); the sender | Clinical, DMS |
| R11 | Nutrition targets without a doctor | 3 | 30% | 30% | 0.9 | Backend and engine | Protocol (D4); activity level; protein and fat | Clinical, DMS |
| R12 | Plans respect the targets | 3 | 100% | 100% | 3 | Integration | - | - |
| R13 | Missing values never become zero | 3 | 100% | 100% | 3 | Integration | - | - |
| R14 | Measured, calculated or estimated values stay labelled | 1 | 100% | 100% | 1 | Integration | - | - |
| R15 | A food database adequate for real patients | 3 | 30% | 30% | 0.9 | Candidate data checked | More foods, local foods, approval (D5) | Data, clinical |
| R16 | Enough meals for 90 days and for restricted patients | 3 | 30% | 30% | 0.9 | Candidate data checked | Many more meals; confirmed amounts | Data, clinical |
| R17 | Meal and food names in Arabic and English | 2 | 0% | **30%** | 0.6 | Integration, app screen, synthetic names | The real Arabic names: 0 of 39 foods, 0 of 19 meals (D5) | Decision, data |
| R18 | Bahrain Food Composition Database | 1 | 0% | 0% | 0 | None | Licence (D5) | External |
| R19 | A known allergen is never offered | 3 | 100% | 100% | 3 | Integration | - | - |
| R20 | Unknown allergen information is never "safe" | 3 | 100% | 100% | 3 | Integration | - | - |
| R21 | Allergic patients receive plans | 3 | 30% | 30% | 0.9 | Unit, synthetic data | Allergen evidence; more meals | Data |
| R22 | Restrictions honoured; restricted patients receive plans | 2 | 30% | 30% | 0.6 | Unit, synthetic data | Restriction data per food | Data |
| R23 | Patient-entered allergies usable without review | 3 | 60% | 60% | 1.8 | Integration, both settings | Decision D3 | Decision |
| R24 | Patient isolation and sign-in | 3 | 100% | 100% | 3 | Integration, test tokens | Real Firebase sign-in | - |
| R25 | Replace exactly one meal, re-validated | 3 | 100% | 100% | 3 | Integration | - | - |
| R26 | Concurrent requests: one winner | 2 | 100% | 100% | 2 | Emulator | - | - |
| R27 | Plan history kept | 2 | 100% | 100% | 2 | Integration | - | - |
| R28 | GMP API | 3 | 100% | 100% | 3 | Integration | - (cause of dropped connections found, section 4) | - |
| R29 | App shows plans and replacement | 3 | 60% | 60% | 1.8 | App widgets against live local servers | Real sign-in and a device | External |
| R30 | App handles "too many requests" | 0.5 | 30% | 30% | 0.15 | Patch prepared | Apply the patch in the DMS app | DMS |
| R31 | Firestore storage | 3 | 60% | 60% | 1.8 | Emulator | A real non-production project | External |
| R32 | Backup and restore | 1 | 60% | 60% | 0.6 | SQLite and emulator | Platform backups and a drill there | External |
| R33 | Deployment (hosting, address, secrets) | 2 | 0% | 0% | 0 | None | Hosting decision | External |
| R34 | Logging and monitoring | 1 | 30% | **60%** | 0.6 | Unit, and the monitor against a running server | A platform that sends the alerts | External |
| R35 | Configuration checks | 0.5 | 100% | 100% | 0.5 | Integration | - | - |
| R36 | Rate limiting | 1 | 100% | 100% | 1 | Integration | Shared limit across instances | - |
| R37 | Automated tests | 2 | 60% | 60% | 1.2 | All suites pass locally | A green CI run on GitHub | **Your permission to push** |
| R38 | End-to-end with real services | 2 | 30% | 30% | 0.6 | Local only | Staging, real Firebase, a device | External |
| R39 | Keep the patient's own meals | 2 | 100% | 100% | 2 | Integration | - | - |
| R40 | Substitute an unsafe or unsuitable ingredient | 2 | 30% | 30% | 0.6 | Integration for unsuitable, synthetic rule | The unsafe case (section 8); approved rules | **Your decision**, clinical |
| R41 | Food preferences | 1 | 0% | 0% | 0 | None | Decision D8 | Decision |
| R42 | Meal slots per patient | 1 | 100% | 100% | 1 | Integration | Optional main meals (D12) is a gate | - |
| R43 | Visible only after validation | 3 | 100% | 100% | 3 | Integration, emulator | - | - |
| R44 | Real food references only | 1 | 100% | 100% | 1 | Integration | - | - |
| R45 | Patient information entry | 2 | 100% | 100% | 2 | Integration, app | - | - |

Total weight 94.5. "Needs" says who or what can close the gap.

## 3. Ranked opportunities

| Rank | Work | Most it can earn | Result |
|---|---|---|---|
| 1 | R37: CI green on GitHub | 0.8 | Workflow ready. **Needs a push** |
| 2 | R17: Arabic names from the release to the patient | 0.6 | **Done, earned** |
| 3 | R40: publish substitution rules in a release | 0.6 only together with the unsafe case | Rules done. **Not earned** (section 8) |
| 4 | R34: counters, a monitor and its alerts | 0.3 | **Done, earned** |
| 5 | Cause of the dropped connections (open since the first audit) | 0 | **Found and fixed** |
| 6 | Container instructions and fixed versions | 0 | **Done**; it prepares R33 |

**Looked at and not possible in GMP alone:**
- **R08 and R11:** the calculator needs an activity level, which the System Backend does not collect.
- **R30:** the patch belongs in the DMS app.
- **R29, R31, R32 and R38:** need a real Firebase project, a platform or a device. The emulator and widget evidence already counts.

## 4. Work completed

### R17: Arabic names (0% to 30%)
- **Defect:** the API passed on an Arabic meal name only if its template was marked "reviewed". A released template is marked "released", so its name was always dropped.
- **Now:** a release can state Arabic names for foods and meals. They reach the plan, the meal choices for a replacement, and the app. Names from drafts are never released on their own, and a wrong, non-Arabic or medication-related name refuses the release. The release report counts what has no Arabic name.
- **Proof:** engine tests, an API test through the real production loader, and the app's real screen against the live local servers, in Arabic (right to left) and English.
- **Why 30% and not more:** no real Arabic name exists. The names in the tests are placeholders. This is the same rating as R22, where the logic works and the data is missing.

### R34: monitoring (30% to 60%)
- **Before:** log lines only. A failed background regeneration after a critical glucose reading was visible nowhere else.
- **Now:** `GET /gmp/internal/metrics`, protected by its own token, counts requests, answer times, plan outcomes, glucose events, regenerations and clean-up runs. It contains no ids or patient data. A new command, `python -m app.gmp.meal_plans.monitor`, watches a running service and reports the alerts already listed in `DEPLOYMENT.md`. The start-up check covers its settings.
- **Proof:** 11 tests. The main one runs the real service on a local port, causes a storage failure, and gets the right alerts, once.
- **Why not 100%:** no platform sends the alerts to anybody. The alert limits are engineering values that the project lead should confirm.

### R40: substitution rules in a release (stays 30%)
The release builder can now publish ingredient substitution rules. Each rule needs a source and a registered reviewer; no reviewer is registered, so none can be released today. The cross-backend test now uses the official builder instead of adding the rule by hand.

### Dropped connections (R28, no points)
The first audit reported "connection reset" errors without a known cause. Reproduced today: the server closed idle connections after 5 seconds, and a request sent on such a connection failed every time. Plan length made no difference (24 of 24 long plans on new connections succeeded). The documented start command and the container now use 75 seconds. A comparison after 6, 20 and 45 idle seconds: the old command failed all three, the new one answered all three. This very likely explains the earlier errors, but their logs cannot prove it.

### Container and CI
- The image installed whatever versions were newest that day. It now installs the tested ones.
- The build command named a folder that does not exist on Linux (`backend` instead of `Backend`). Corrected.
- CI has a new job that builds the image, starts it, and checks that an unconfigured service stays closed.

## 5. Files changed

| Files | Why |
|---|---|
| `ML/dms_ml/meal_plan/release.py`, `ML/data/release/gmp_release_settings_v1.json`, `ML/README.md` | Optional Arabic names and substitution rules, both empty |
| `Backend/app/gmp/meal_plans/library.py`, `replacements.py`, `Backend/app/routers/gmp_meal_plans.py` | Show released Arabic names; metrics endpoint and counters |
| `Backend/app/gmp/meal_plans/metrics.py`, `monitor.py` (new), `preflight.py`, `Backend/app/main.py` | Monitoring |
| `Backend/Dockerfile`, `Backend/demo/gmp_demo.py`, `.github/workflows/ci.yml` | Fixed versions, idle limit, container job |
| `Backend/integration/synthetic_release.py`, `gmp_test_server.py`, `gmp_live_screens_test.dart` | Official builder for rules; synthetic Arabic names; Arabic screen test |
| `Backend/tests/test_gmp_monitoring.py` (new), `test_gmp_released_configuration.py`, `ML/tests/test_release.py` | New tests |
| `Backend/DEPLOYMENT.md`, `RUNBOOK.md`, `TESTING.md` | Documentation |

No test was removed, skipped or weakened. One existing test had its set-up moved into a shared helper; its checks are the same. No clinical rule, threshold, policy value or food was changed.

## 6. Test commands and results

Run on a clean copy with Linux line endings, with the environments of Task 4 and a fresh clone of DMS-Backend at the fixed commit. Suites were split into parts that ran at the same time. **The rows overlap and must not be added up.**

| Suite | Passed | Failed | Skipped | Task 4 | Difference |
|---|---|---|---|---|---|
| Backend, Python 3.13 and 3.12 (each) | 2,017 | 0 | 194 | 2,005 / 0 / 194 | 12 new tests |
| Engine, Python 3.13 and 3.12 (each) | 410 | 0 | 7 | 395 / 0 / 7 | 15 new tests |
| Firestore emulator | 147 | 0 | 0 | 147 | none |
| Cross-backend, SQLite | 61 | 0 | 0 | 61 | none |
| Cross-backend, emulator | 61 | 0 | 0 | 61 | none |
| Patient app live screens | 82 | 0 | 0 | 81 | 1 new test |
| Doctor page in a browser | 13 | 0 | 0 | 13 | none |
| Dart analyzer | no issues | | | no issues | none |

After the Backend and engine runs, only the start options of the demo and the container and some documentation changed; the demo tests were run again and passed. The skips are the same as in Task 4 and are not passes. The dashboard's own unit tests (407 in Task 2) were not run again, because no dashboard file changed.

```
python -m pytest tests                                                        # in Backend and in ML
python -m pytest tests/test_gmp_meal_plans_firestore.py tests/test_gmp_firestore_timeouts.py tests/test_gmp_production_engineering_firestore.py
python integration/run_dms_integration.py --dms-dir <dms>/backend --ml-dir ../ML --out <folder>     # add --skip-scenarios with:
    --patient-app <dms>/patient_interface      or      --dashboard <dms>/doctor_dashboard
```

`Backend/TESTING.md` has the full instructions.

## 7. CI verification and limits

| Check | Result |
|---|---|
| Structure and syntax | actionlint: no findings |
| Action versions | All pinned by commit |
| Python 3.12 and 3.13, constraints | Both suites pass on both versions with the pinned packages |
| Emulator | Fixed version with SHA-256; the exact command passes with 0 skipped |
| Cross-backend | DMS at a fixed public commit; read only |
| Flutter | Runs inside the DMS app's own package, with its locked packages |
| Secrets and uploads | None used, printed or uploaded; read-only permission |
| Hidden skips and failures | Integration jobs fail on any skip; a failing test fails its job |

- **CI has never run on GitHub,** because nothing was pushed. R37 therefore keeps its rating.
- **The container was never built:** Docker is not installed here. The same file layout, start-up check and start command were run directly with Python 3.12.
- CI does not cover the doctor page in a browser, a phone, real Firebase or Firestore, or a deployment.

## 8. Clinical and external blockers

- **Clinical (D4, D6, D7 and the release values):** R01, R04, R05, R06, R08, R09, R10, R11.
- **Food data and names (D5):** R15, R16, R17, R18, R21, R22.
- **Other decisions:** D3 (R23), D8 (R41).
- **Real services and hosting:** R29, R31, R32, R33, R34, R38.
- **Changes in DMS-Backend:** R30, activity level (R08, R11), the sender of glucose events (R10), "no medication" (R09).

**A gap in R40 that needs a decision.** The requirement covers an *unsafe* ingredient, for example one the patient is allergic to. Today the engine uses a substitution only when a meal misses its nutrition targets. If one ingredient is unsafe, it drops the whole meal and chooses another. That is safe, but it is not what R40 asks. Changing it alters how allergies are handled, so it was not touched.

## 9. Before and after

| ID | Before | Now | Weight × change | Evidence |
|---|---|---|---|---|
| R17 | Absent, 0% | Essential part missing, 30% | 2 × 0.3 = **0.6** | `release.py`, `library.py` shown_arabic_name; `test_release.py`, `test_gmp_released_configuration.py` test_released_arabic_names_reach_the_patient_with_the_plan_and_the_meal_choices; `gmp_live_screens_test.dart` |
| R34 | Essential part missing, 30% | Locally verified, 60% | 1 × 0.3 = **0.3** | `metrics.py`, `monitor.py`; `test_gmp_monitoring.py` |

63.55 + 0.6 + 0.3 = 64.45. The other 43 requirements are unchanged. The same calculation first reproduced the Task 4 figures exactly.

Both changes are judgements within the existing rubric. Without them the result is 67.2%.

## 10. Verified engineering completion

**64.45 of 94.5 = 68.2%.**

## 11. What remains to reach 80% (11.15 points)

| Step | Points | Total | Depends on |
|---|---|---|---|
| Now | | 64.45 (68.2%) | |
| CI green on GitHub (R37) | 0.8 | 65.25 (69.0%) | Your permission to commit and push |
| Rate-limit message in the DMS app (R30) | 0.35 | 65.60 (69.4%) | A DMS change |
| Staging: hosting, real Firebase and Firestore, backups, alerts, a device (R29, R31, R32, R33, R34, R38) | up to 6.6 | 72.20 (76.4%) | Hosting and project decisions |
| Approved release values and target protocol (R04, R05, R06, R08) | up to 3.2 | 75.40 (79.8%) | The doctor and project lead; activity level in DMS |
| Unreviewed patient allergies (R23) | up to 1.2 | 76.60 (81.1%) | Decision D3 |

These are upper limits, and each step still has to be proven. This is one possible route. Arabic names (up to 1.4 for R17) or more food data could replace part of it.

## 12. DMS-Backend was not changed

HEAD is still `8dfa3099008bc999409c3e388534318bff882bbc`. All 735 tracked files have the same SHA-256, and the Git status is the same, including the 7 generated files that were already modified. Tests used a separate clone.

## 13. No repository or release action

Nothing was staged, committed, pushed, merged, deployed, published or released. No production registry was changed and no real data was added.
