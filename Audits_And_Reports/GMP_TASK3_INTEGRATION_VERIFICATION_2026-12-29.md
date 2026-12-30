# GMP Task 3: integration verification (browser, patient app, cross-backend)

Date: 2026-12-29. Synthetic data only. This is engineering verification on one computer. It says nothing about clinical approval, use with real patients, or production readiness.

## 1. Executive verdict

**PASS for what Task 3 could test locally.** Verified engineering completion is **67.2%, not 80%**.

- **Doctor hold page:** ran in a real browser (Microsoft Edge 159) against the real code of both backends. 13 tests, 13 passed.
- **Patient app:** its real screens and clients ran over HTTP against live local servers. 81 tests, 81 passed, 0 skipped, including the three end-to-end files that were skipped before. These are Flutter widget tests, not a phone.
- **Cross-backend:** 61 tests, 61 passed on SQLite and again on a Firestore emulator. The 44 tests of Task 2 are unchanged and 2 were added.
- **Defects:** no GMP product defect was found, and no application code was changed.

**Not proven by this PASS:** real Firebase sign-in, a real Firestore project, a phone, a hosted server, and glucose events sent by the System Backend. The DMS dashboard does not contain the hold page yet, and the app's meals screen does not send meals to any backend (section 9).

## 2. Initial repository state

| Item | Value |
|---|---|
| Branch, HEAD | `main`, `bc35533b76ec4aa323e3814d39425c32f7e15c18` (same as `origin/main`) |
| Staged / modified / untracked | 0 / 36 / 14 (all from earlier tasks; preserved) |
| DMS HEAD | `8dfa3099008bc999409c3e388534318bff882bbc`, 735 tracked files hashed before starting, 7 already modified (generated Flutter files) |
| Test baseline (end of Task 2) | Backend 2,003 passed / 0 failed / 192 skipped; engine 392 / 0 / 7; emulator 147 / 0 / 0; integration 59 / 0 / 0; app 63 / 0 / 3; dashboard 407 / 0 / 1 |

## 3. Doctor Hold Dashboard in a real browser (Task A)

**Setup.** The page needs the DMS dashboard around it, and the DMS dashboard does not contain the page. The test therefore builds a temporary copy of the DMS dashboard, adds GMP's files, applies GMP's patch and generates its configuration. Edge runs without a window, with an empty temporary profile, and every address except this computer is blocked. Clicks and typing are real browser input.

| Part | What it was |
|---|---|
| Page, styles, scripts, sign-in code | Real |
| GMP Backend | Real app code over HTTP, SQLite |
| DMS System Backend | Real code from a temporary copy, with its own in-memory test database |
| Firebase sign-in | **Replaced:** the browser's requests to Google are answered with test tokens. Unproven: real Firebase |
| Doctor-patient link lookup | **Partly replaced:** one database query that the DMS test database does not support is answered directly |
| Glucose events that cause the hold | **Injected** by a route that exists only in the test server |

| Required scenario | Result |
|---|---|
| Linked, authorized doctor | Finds the page in the menu, sees the linked patients and opens a hold |
| Patient with an active hold | Hold, reason and episode are shown |
| Clearing | Needs the evaluation tick, a written reference and a confirmation. Without any one of them nothing is sent. After it, one request, the hold is gone, the reference is in the history, and the backend stores the same. The plan is unchanged |
| Patient with a cleared hold | Shown as history only, with nothing to clear |
| No active hold | "No active hold", no form |
| Unlinked doctor | Sees no patient. **Direct requests are refused by the backend (403)**, for viewing and for clearing |
| Unauthorized role (patient, caregiver) | Sign-in refused. A session forced into the browser is refused by the backend (403) |
| Expired or invalid sign-in | 401, nothing cleared, back to the login page. An expired token is renewed quietly; if renewal is refused, back to login |
| Backend failure | Storage down, System Backend down, and GMP unreachable each show an error, never "no hold" |
| Already cleared elsewhere | A conflict message; the history keeps one clearance |
| No assessment, plan or replacement | The page's only controls are the tick, the reference and the button. Over the whole run the pages called only the two hold routes |
| Removed routes | 7 removed doctor routes answer 404. A doctor using the patient routes gets 403, 404 or 409 without data, and a real plan id is answered exactly like an invented one |
| Arabic | Right to left, all texts translated |

**The DMS "Clinical review" page** remains in the dashboard menu. It belongs to DMS, was not changed, and is not part of GMP.

**The tests can fail.** In throwaway copies, removing the confirmation, showing errors as "no hold", and skipping the doctor-link check each made the matching tests fail. In the app, ignoring the hold made the live hold test fail.

## 4. Patient App (Task B)

**`Patient_App/` is not a complete app.** It holds GMP's 14 Dart files (screens, clients, tests). They run only inside the DMS app `patient_interface`. All 14 match the copies in DMS. The tests run in a temporary copy of that app.

| Required test | Evidence against live servers |
|---|---|
| Patient information: read, submit | Every section is saved and read back through the real System Backend code |
| Missing information | The plan screen says it is blocked, and nothing is generated. After the patient enters the data and the doctor's side reviews it, the same patient gets a plan |
| Confirmed meals and snacks | The patient's breakfast and snack appear in the plan screen as "Your meal". **Entered through the API, not through an app screen** |
| Plan retrieval | 7, 14, 30 and 90 days; shown day by day |
| Replacement | A lunch is replaced on the real screen; exactly one meal changes |
| Unauthorized access | Another patient, a doctor and a caregiver get no plan, meals or information |
| Expired or invalid session | "Your session has ended", no data |
| API failure and retry | Storage failure and System Backend failure: the screen offers a retry, and it creates exactly one plan. A plan that cannot be loaded shows an error, not "no plan" |
| Hold | New plans and replacements are blocked, the current plan stays visible, and planning works again after clearance |

**Routes the app needs:** every route its GMP screens call exists in GMP. Two gaps are outside GMP:

| Gap | Kind | Detail |
|---|---|---|
| Entering a meal or snack | **Genuinely missing in the DMS app** | The backend has `POST /meals/analyses`, then `PUT /meals/analyses/{id}/confirmation`. The app's meals screen never calls them: `analyzeMeal()` in `meal_analysis.dart` waits 1.6 seconds and returns built-in sample data. A meal entered in the app therefore cannot reach GMP today |
| Friendly "too many requests" message | Prepared, not installed | With the default limits, the app shows a general error. The patch is in `Patient_App/patches/` and needs a DMS change. These tests ran with the limits switched off |

## 5. Cross-backend verification (Task C)

Confirmed meals, snacks, allergy-safe refusal, patient information, D1 access, the receiving side of the hold, and failure handling: 61 tests, 61 passed on SQLite, and the same on the emulator.

**Added:**
- **`test_a8`:** a patient's own meal that no portion size can fix is changed by one approved ingredient substitution, and only when such a rule exists. The rule is synthetic; the project has no approved rule.
- **`test_b6`:** four snacks a day, the maximum, with two confirmed snacks used only as snacks.

| Kind | What |
|---|---|
| Real GMP code | App, routes, engine, storage code, System Backend client, app screens and clients, hold page |
| Real DMS code, temporary copy | System Backend routes and rules, dashboard, patient app |
| Test doubles | Firebase checks, DMS database, meal recognition, USDA food service |
| Synthetic release data | Foods, templates and policy, registered only inside the test process. Production registries are empty, so every real request is still refused |
| Injected directly | Glucose events |

**DMS does not send glucose events to GMP.** DMS has a client for it, but no code calls it and its own file says "NOT WIRED". Only GMP's receiving side is verified.

## 6. Security and regression (Task D)

| Check | Result |
|---|---|
| D1 permissions | Verified at the API and in the browser |
| D2: exactly one regeneration | Verified, including repeated events and simultaneous workers |
| Hold lifecycle and authorized clearing | Verified |
| Late readings relative to a clearance | Existing tests pass; behaviour unchanged (Option A) |
| Strict JSON, release file hashes | Existing tests pass |
| Firestore concurrency | 147 emulator tests passed, 0 failed, 0 skipped |

No safety check or expected behaviour was changed to make a test pass.

## 7. Commands and counts

**Environment:** Windows 11, Python 3.13.8 with the versions in `Backend/constraints.txt`, Flutter 3.44.1, Node 22.17.1, Edge 159.0.4402.78, Firestore emulator 1.22.0.

**Servers:** all on 127.0.0.1 with random ports and a random secret per run. GMP uses SQLite, or the emulator where stated.

From `Backend`:

```powershell
$dms = "<DMS-Backend>"; $out = "<folder outside the repositories>"
$run = "integration\run_dms_integration.py","--dms-dir","<copy>\backend","--ml-dir","..\ML","--out",$out
.venv\Scripts\python @run                                                              # cross-backend
.venv\Scripts\python @run --skip-scenarios --dashboard $dms\doctor_dashboard           # browser
.venv\Scripts\python @run --skip-scenarios --patient-app $dms\patient_interface        # patient app
.venv\Scripts\python -m pytest tests                                                   # Backend; engine: same in ..\ML
```

The emulator runs set `FIRESTORE_EMULATOR_HOST` (`Backend/TESTING.md`, sections 4 and 5).

| Run on the final code | Passed | Failed | Skipped |
|---|---|---|---|
| Browser, hold page | 13 | 0 | 0 |
| App Dart tests with live servers | 81 | 0 | 0 |
| Integration, SQLite | 61 | 0 | 0 |
| Integration, Firestore emulator | 61 | 0 | 0 |
| Backend, no emulator | 2,003 | 0 | 194 |
| Emulator tests | 147 | 0 | 0 |
| Engine | 392 | 0 | 7 |
| Dashboard unit tests, temporary copy | 407 | 0 | 1 |

The rows overlap and must not be added together.

- **How they were run:** large suites were split into parts that together contain every test. No two runs shared an emulator.
- **Backend skips:** the 192 of Task 2 plus the 2 new tests. They need the emulator or the integration runner, and were run there.
- **Engine skips:** the same 7 as in the baseline. The dashboard skip belongs to DMS.
- **One edit after the Backend run:** `test_b6` went from two to four snacks. That run skips the file; the integration runs used the final version.
- **One edit after the integration runs:** the runner now keeps the GMP test server's temporary data in the output folder.
  This only affects the browser and app runs, and both were repeated afterwards with the same results.
- **Not run:** a phone or phone emulator, Chrome or Firefox, real Firebase or Firestore, Python 3.12, Linux, the Docker image.

## 8. Defects and fixes

**GMP product defects:** none found.

| Problem in the tests or reports | Fix |
|---|---|
| Live app tests in different files ran at the same time and disturbed each other through the shared test server | End-to-end files now run one at a time |
| A menu click in the browser test missed because the page was still moving | The test waits until the element stands still and is not covered |
| **The Task 2 report wrongly said that no GMP demo server was in the repository** | Corrected there. `Backend/demo/gmp_demo.py` existed and serves two of the three files; the third now has `integration/gmp_test_server.py` |

**Files:**

| File | Change |
|---|---|
| `Backend/integration/gmp_test_server.py` | new: GMP test instance |
| `Backend/integration/synthetic_release.py` | new: synthetic release, moved out of the scenario test and shared |
| `Backend/integration/gmp_live_screens_test.dart` | new: 6 live screen tests |
| `Doctor_Hold_Dashboard/browser_tests/` | new: browser driver and 13 tests |
| `Backend/integration/dms_test_server.py`, `scenario_data.py`, `run_dms_integration.py` | extended |
| `Backend/tests/test_gmp_cross_backend_scenarios.py` | 2 tests added |
| `Patient_App/check_integration.py` | extended: extra live test files |
| `Backend/TESTING.md`, the two README files, the Task 2 report | updated |

## 9. Remaining blockers

| Blocker | Needs |
|---|---|
| Hold page is not installed in the DMS dashboard | Permission to change DMS |
| DMS sends no glucose events | DMS change and an approved classifier |
| App meals screen is simulated | DMS app change |
| "Too many requests" message | Permission to change DMS |
| Real Firebase, Firestore, phone, hosting | Accounts, a device and a hosting decision |
| No production food data, templates or policy | Clinical and data decisions (D4, D5, D6) |
| No automatic test runs (CI) | A small task inside GMP |

## 10. Decisions D1 to D12

**Decided:** D1 = (b), the doctor's three hold functions only. D2 = (a), one regeneration, then a hold. Both were kept and verified.

**Open, nothing assumed:**

| Decision | Subject |
|---|---|
| D3 | Unreviewed allergies and restrictions |
| D4 | Nutrition targets |
| D5 | Food data and Arabic names |
| D6 | Medications |
| D7 | Glucose-based meal changes |
| D8 | Food preferences |
| D9 | Data retention |
| D10 | Outcome evaluation |
| D11 | Plan duration |
| D12 | Optional main meals |

## 11. Updated matrix evidence

Ratings follow section 2 of `GMP_VERIFIED_ENGINEERING_RECONCILIATION_2026-12-29.md`. "Integration verified" there means proven locally across the actual components, with test sign-in and synthetic patients. A rating was raised only if the evidence that audit listed as missing now exists.

| ID | Was | Missing before | New evidence | Now | Weight × change |
|---|---|---|---|---|---|
| R26 Concurrent requests | Locally verified | A failing test | Fixed in Task 1; all 147 emulator tests pass today | **Integration verified** | 2 × 0.4 = 0.8 |
| R39 Keep the patient's meals | Locally verified | Cross-backend test with confirmed meals | Kept, one portion change, one substitution and "new meal last" cross both backends (`test_a1`, `a3`, `a8`). The substitution rule is synthetic | **Integration verified** | 2 × 0.4 = 0.8 |
| R42 Meal slots per patient | Locally verified | Cross-backend test with snacks | 0, 1 and 4 snacks cross both backends (`test_b1` to `b6`). D12 stays open as a gate | **Integration verified** | 1 × 0.4 = 0.4 |
| R45 Patient information entry | Locally verified | App run against a local System Backend | The app's client and screen ran against it, through to a plan | **Integration verified** | 2 × 0.4 = 0.8 |

**Unchanged although there is new evidence:**

| ID | Rating | Why it stays |
|---|---|---|
| R29 App shows plans and replacement | Locally verified | Real sign-in and a device are still missing |
| R37 Automated tests | Locally verified | All suites pass, but there is no CI |
| R10 Glucose readings | Partial | Events were injected; no real sender or classifier |
| R30 "Too many requests" | Partial | The patch is not installed |
| R40 Ingredient substitution | Partial | The release builder cannot publish rules, and none is approved |
| R38 End-to-end with real services | Partial | No real services were used |

**The hold page has no row in the matrix.** The browser result therefore adds no points. No row was invented for it.

## 12. Completion

Recalculated over all 45 requirements (total weight 94.5). The same calculation first reproduced the audit's figures exactly.

| Measurement | Audit | Now |
|---|---|---|
| 1. Verified engineering implementation | 64.3% (60.75) | **67.2% (63.55)** |
| 2. Requirements with passing tests | 65.6% (62), 28 of 45 | **69.8% (66), 30 of 45** |
| 3. Integration verified | 38.1% (36), 16 of 45 | **45.5% (43), 20 of 45** |
| 4. Deployment verified | 0% | **0%** |

- **Counts now:** 20 integration verified, 10 locally verified, 11 partial, 4 not implemented.
- **80% is not reached.** It needs 75.6 points, 12.05 more than now. The audit put the ceiling for engineering work alone at 69.9%. The rest depends on clinical decisions, food data, real services and hosting.

## 13. Final GMP Git status

- Branch `main`, HEAD `bc35533b76ec4aa323e3814d39425c32f7e15c18`, unchanged.
- Staged: 0. Modified: 36 (36 before). Untracked entries: 19 (14 before); a new folder counts as one entry.
- Of the 336 files hashed at the start, only the nine listed as extended or updated in section 8 differ. None was removed.
- `git diff --check`: no problem.

## 14. DMS integrity

- All 735 tracked files have the same SHA-256 as at the start, and HEAD is unchanged.
- `git status` is the same as at the start (the 7 generated Flutter files that were already modified).
- DMS code ran only from temporary copies.

## 15. Repository actions

Nothing was staged, committed, pushed, merged, deployed, published or released. No production registry was changed, and no real data was added.

## 16. Laptop

The laptop was not shut down, restarted, put to sleep, hibernated or logged out, and no power setting was changed. Only processes started for this task were stopped: test servers, emulators and the test browser. None of them is still running.
