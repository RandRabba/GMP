# GMP: audit of the changed files

30 December 2026. Compared with the last commit (`64932e0`), with the state before the maximum completion task, and with the state at the start of this verification.

## 1. Result

- **No unintended change was found**, and no duplicate or conflicting implementation.
- **No policy, threshold, target, clinical value or security check was changed or weakened.**
- **Two earlier changes contained a defect.** Both are in the food preferences and are fixed: section 2.
- **The state at the start was copied to a folder outside the repository** before anything was edited (404 files).

"Tests" names the test file that covers the change. Paths start at the repository folder.

## 2. Changed in this verification

| File | Change | Why |
|---|---|---|
| `ML/dms_ml/meal_plan/builder.py` | New `build_days_with_preferences`; `build_days` accepts slots that are already decided | A preference must not cost the patient one of their own meals |
| `ML/dms_ml/meal_plan/generator.py` | Calls the new function | The same |
| `Backend/app/gmp/meal_plans/preferences.py` | New `shown` | Return only foods of the current list |
| `Backend/app/routers/gmp_meal_plans.py` | Both preference routes use `shown` | The same |
| `ML/tests/test_food_preferences.py` | 3 new cases | Both fixes in the engine |
| `Backend/tests/test_gmp_food_preferences.py` | 1 new case | The list can be saved again |
| `ML/tests/test_preservation_oracle.py` (new) | 4 cases | Second calculation for R40 |
| `Audits_And_Reports/SUBMISSION_2026-12-29/`: matrix, traceability, test evidence | New tests, new counts, no score | Keep them correct |
| `Audits_And_Reports/MAXIMUM_COMPLETION_2026-12-30/GMP_IMPLEMENTATION_EVIDENCE.md` | One correction | It said that preferences never affect the patient's own meals |
| The six reports of this task, in `Audits_And_Reports/` | New | Requested |

## 3. Changed in the maximum completion task

### Meal-plan engine

| File | Purpose of the change | Policy, threshold or safety check changed? | Tests |
|---|---|---|---|
| `ML/dms_ml/meal_plan/contracts.py` | Preferences in the patient data; reasons for an exchange | No. Without the new fields, the stored form and its checksum are the same | `ML/tests/test_unsuitable_food_exchange.py`, `ML/tests/test_food_preferences.py` |
| `ML/dms_ml/meal_plan/templates.py` | A rule states what it may be used for | Stricter: the default excludes unsafe foods | `ML/tests/test_unsuitable_food_exchange.py` |
| `ML/dms_ml/meal_plan/preservation.py` | Exchange of one unsafe food | No effect without a rule that names the reason; none exists | The same, and `ML/tests/test_preservation_oracle.py` |
| `ML/dms_ml/meal_plan/restrictions.py` | Lists every reason why a food is unsuitable | No: the filter itself is unchanged | `ML/tests/test_unsuitable_food_exchange.py` |
| `ML/dms_ml/meal_plan/validator.py` | Independent check of such an exchange | More checks, none removed | The same |
| `ML/dms_ml/meal_plan/release.py` | A rule in the release file can state its use | No: the reviewer is still required | `ML/tests/test_release.py` |
| `ML/dms_ml/meal_plan/builder.py`, `portions.py`, `replacement.py` | Order by preference | Order only, with the defect described in section 2 | `ML/tests/test_food_preferences.py` |

### GMP Backend

| File | Purpose of the change | Security or validation changed? | Tests |
|---|---|---|---|
| `Backend/app/gmp/meal_plans/preferences.py` (new) | Stores preferences; off by default | A patient reaches only their own | `Backend/tests/test_gmp_food_preferences.py` |
| `Backend/app/routers/gmp_meal_plans.py` | Two routes for them | Sign-in and rate limit as for the other routes | The same |
| `Backend/app/gmp/meal_plans/orchestrator.py`, `replacements.py` | Use them for a plan and for suggestions | No. A storage failure stops the request | The same |
| `Backend/app/gmp/meal_plans/plan_store.py`, `backup.py` | One new collection, also backed up | Its owner is checked; older backups can still be restored | The same, and `Backend/tests/test_gmp_backup.py` |
| `Backend/app/gmp/meal_plans/preflight.py` | Refuses a misspelt switch at the start | One check more | `Backend/tests/test_gmp_food_preferences.py` |
| `Backend/DEPLOYMENT.md`, `Backend/TESTING.md`, `Backend/app/gmp/meal_plans/FIRESTORE.md` | Describe the above | - | - |

### Doctor's hold page

| File | Purpose of the change | Tests |
|---|---|---|
| `Doctor_Hold_Dashboard/doctor_dashboard/js/pages/gmp-hold.js` | Keeps the typed reference after a failed clearance. The evaluation must be confirmed again | `Doctor_Hold_Dashboard/browser_tests/hold-page.browser.mjs` |
| `Doctor_Hold_Dashboard/doctor_dashboard/js/data/gmp-hold-patient.js` | Tells a DMS outage from a missing account id | `Doctor_Hold_Dashboard/doctor_dashboard/tests/gmp-hold.test.js` |
| `Doctor_Hold_Dashboard/patches/gmp_hold_dashboard_integration.patch` | The text for it, in Arabic and English | The browser tests apply the patch |
| `Doctor_Hold_Dashboard/README.md` | Test counts | - |

The doctor still has exactly three functions, as decided in D1: see the active hold, see earlier holds, clear a hold.

### Tests and documents

| File | Purpose |
|---|---|
| `Backend/tests/test_gmp_cross_backend_scenarios.py`, `ML/tests/test_release.py`, `ML/tests/test_unsuitable_food_exchange.py`, `ML/tests/test_food_preferences.py`, `Backend/tests/test_gmp_food_preferences.py` | New cases. No existing test was removed or weakened |
| `ML/README.md`, `Audits_And_Reports/GMP_OWNER_DECISION_FORM.md`, six files in `Audits_And_Reports/SUBMISSION_2026-12-29/`, four in `Audits_And_Reports/MAXIMUM_COMPLETION_2026-12-30/` | Documentation |

## 4. Your own uncommitted changes, left as they were

| File | Finding |
|---|---|
| `Backend/requirements.lock.txt` | Three added checksums (cffi, charset-normalizer, cryptography). An earlier check found that they belong to genuine packages on PyPI. No version changed |
| `Backend/requirements.lock.txt.bak` | The same as the lock file in the last commit |
| Part of `Doctor_Hold_Dashboard/patches/gmp_hold_dashboard_integration.patch` | Removes the texts of the plan history, which fits D1 |
| `.vscode/settings.json`, `Backend/integration/dms_patches/measurement_local_date.patch`, earlier reports | Not changed |

## 5. Unchanged

`Patient_App/`, `ML/data/`, `.github/` and `Backend/Dockerfile` are the same as in the last commit. The 14 app files are identical to the public DMS copy.
