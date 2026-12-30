# GMP Task 4: Dart errors in VS Code, and reproducible CI

Date: 2026-12-29. Synthetic data only. This is engineering verification. It says nothing about clinical approval, use with real patients, or production readiness.

## Verdict: PARTIAL

- **Dart errors: solved.** None was a code defect. VS Code now shows no problems, and the live-screen tests still pass (81 of 81).
- **CI: written and rehearsed on this computer, never run on GitHub.** The workflow exists only as an uncommitted file, and this computer has no Linux environment. Until a first green run on GitHub, the enabled jobs cannot be called passing.
- **One real GMP defect was found and fixed** while rehearsing CI: on Python 3.12, the version in the `Dockerfile`, some invalid time zone names caused a server error instead of a refusal (section 6).

Verified engineering completion stays at **67.2%** (section 8).

## 1. Root cause of the Dart errors

`Backend/integration/gmp_live_screens_test.dart` was added in Task 3. It is a test of the DMS patient app: it imports `flutter`, `flutter_test`, `http` and the app's own package. The test runner copies it into a temporary copy of that app, where those packages exist.

In GMP the file sits in a folder that is not a Flutter package. Dart finds packages through a file named `.dart_tool/package_config.json` in the folder or above it, and GMP has none. So every package import failed, and every name from those packages was then reported as undefined. The VS Code settings excluded only `Patient_App` from analysis, which is why the errors appeared for this file.

## 2. Real errors or workspace context

| Finding | Count | Kind |
|---|---|---|
| Import not found | 10 | Workspace context (the cause) |
| Undefined names, classes and functions, and other follow-on errors | 131 | Workspace context (follow from the imports) |
| Unused element warnings | 4 | Workspace context (the code that uses them could not be understood) |
| Real defects | **0** | |

- The analyzer reports these 145 findings when the file stands alone. The screenshot showed 155 problems. When checked, every problem VS Code reported was in this file; the difference of 10 was not explained further.
- **Proof that none is real:** given only the app's package list, with no change to the file, the analyzer reports "No issues found".
- **Proof that real errors still show:** a temporary file with one deliberate type error showed exactly that one error in VS Code. It was deleted afterwards.

## 3. The fix, and the steps on another computer

`Patient_App/check_integration.py` has a new option, `--editor`. It writes the package list of the DMS patient app to `Backend/integration/.dart_tool/package_config.json`. Git ignores that file, and the DMS folder is only read. No `pubspec.yaml`, no dependency and no new exclusion was added.

It has been run on this computer. On another computer, or after the app's packages change:

1. Make sure the DMS app's packages have been fetched (`flutter pub get` in `patient_interface`, in a DMS checkout).
2. From the `GMP` folder run `python Patient_App/check_integration.py --editor`.
3. If errors stay, run **Dart: Restart Analysis Server** from the Command Palette.

`--analyze`, the check without VS Code, now covers this file too. Before, no check analyzed it.

## 4. CI workflow

One file: `.github/workflows/ci.yml`. It runs on pull requests, on pushes to `main`, and by hand.

| Job | What it runs |
|---|---|
| Repository checks | `git diff --check` on the change |
| Backend | All Backend tests without an emulator, on Python 3.12 and 3.13 |
| Engine | All engine tests, on Python 3.12 and 3.13 |
| Firestore emulator | The three emulator test files, with their own emulator |
| Cross-backend (SQLite) | GMP and the DMS System Backend, real code of both |
| Patient app screens | Dart analyzer and the live-screen tests, in the DMS patient app |

- **Fixed versions:** the GitHub actions by commit, the emulator by SHA-256, Flutter by tag and commit, and DMS-Backend by commit (`8dfa3099008bc999409c3e388534318bff882bbc`).
- **Safety:** read-only permission, no secrets, no uploads, no deployment, synthetic data only.
- **No hidden results:** the emulator, cross-backend and patient app jobs fail if any test is skipped.
- **Why DMS can be used:** its repository is public, so CI reads it without credentials.

## 5. Python versions and install commands

Tested with Python 3.13.8 and 3.12.16.

```
python -m pip install -r Backend/requirements.txt -c Backend/constraints.txt          # Backend, emulator, integration
python -m pip install -e "./ML[test]" -c Backend/constraints.txt                      # Engine
python -m pip install -r dms/backend/requirements.txt -c gmp/Backend/constraints.txt -c gmp/Backend/integration/dms_constraints.txt   # DMS side, separate environment
```

`Backend/integration/dms_constraints.txt` is new: the DMS requirements do not name exact versions. Linux packages for every fixed version were confirmed to exist for Python 3.12 and 3.13.

## 6. Results

The commands of the CI jobs were run on Windows, on a clean copy of GMP with Linux line endings, new environments, and a fresh clone of DMS-Backend at the fixed commit. To save time, the Backend, engine and cross-backend suites ran in parts; the emulator command ran exactly as in CI. All results below are from after the fix. **The rows overlap and must not be added up.**

| Suite | Passed | Failed | Skipped | Earlier baseline | Difference |
|---|---|---|---|---|---|
| Backend, Python 3.13 | 2,005 | 0 | 194 | 2,003 / 0 / 194 | 2 new tests |
| Backend, Python 3.12 | 2,005 | 0 | 194 | not run before | |
| Engine, Python 3.13 | 395 | 0 | 7 | 392 / 0 / 7 | 3 new tests |
| Engine, Python 3.12 | 395 | 0 | 7 | not run before | |
| Firestore emulator | 147 | 0 | 0 | 147 / 0 | none |
| Cross-backend, SQLite | 61 | 0 | 0 | 61 | none |
| Cross-backend, emulator (not in CI) | 61 | 0 | 0 | 61 | none |
| Patient app live screens | 81 | 0 | 0 | 81 | none |
| Doctor page in a browser (not in CI) | 13 | 0 | 0 | 13 | none |
| Dart analyzer | no issues | | | | now includes the live-screen test |

Not run again: the dashboard's own unit tests (407 passed in Task 2). No dashboard file changed.

**The skipped tests are not passes.** The 194 Backend skips are the emulator and integration tests, which run in their own rows. The 7 engine skips need the USDA file (2), the Bahrain food file (2), the DMS backend folder (2), or a DMS module that GMP does not contain (1).

### The defect that was fixed

- **What happened:** a plan request with a time zone that is a folder name, such as `Asia`, or that is blank, ended in a server error on Python 3.12. Python 3.13 reports such names as "not found", which GMP already handled; 3.12 raises a file error that GMP did not expect. The blank name failed on Windows; the folder names are expected to fail on Linux too, which was not tested.
- **Fix:** GMP now treats that file error as an unknown time zone and refuses the request (422). It is one line each in `Backend/app/gmp/meal_plans/orchestrator.py` and `ML/dms_ml/meal_plan/contracts.py`. No clinical rule changed.
- **Tests:** 5 were added. On 3.12, the ones with folder names fail without the fix and pass with it. No existing test was changed.

### One emulator failure during the rehearsal

In the first rehearsal, 1 of the 147 emulator tests failed: a storage write got no confirmed answer, and GMP returned 503 (try again later). Three emulators, Flutter and the cross-backend tests were running at the same time. GMP gives a Firestore write 10 seconds (corrected in Task 6; this report first said 5) and deliberately does not repeat it, so an overloaded computer is the likely cause. The log does not name the exact error, so this is not proven. That test file then passed 3 times out of 3, and again in the full run above. In CI this job has a machine to itself. If the failure ever appears there, it should be investigated, not simply run again.

## 7. Limits of the emulator and integration tests

- The emulator is not a real Firestore project: access rules for GMP collections, indexes, limits and real delays are not proven.
- Firebase sign-in is replaced with test tokens. Plans come from a synthetic release that exists only in the test process.
- The live-screen tests are Flutter widget tests against local servers, not a phone.
- DMS is tested at one fixed commit. Later DMS changes are not covered until that value is updated. If the repository becomes private, two jobs fail.

## 8. What CI does not verify

- **CI itself on Linux:** no run has happened yet.
- The doctor page in a browser, and the cross-backend tests with plans in the emulator. Both passed on this computer only.
- The container image, a deployed service, real Firebase or Firestore, a phone.
- Real food data, clinical correctness or clinical approval.

**Completion.** No requirement changed status, so the 45-requirement result stays at 67.2%. The requirement for automated tests (R37) can be reviewed after CI has run green on GitHub.

## 9. DMS-Backend was not modified

HEAD is still `8dfa3099008bc999409c3e388534318bff882bbc`. All 735 tracked files have the same SHA-256 as before the task, and the Git status is the same, including the 7 generated Flutter files that were already modified.

## 10. Final Git status

| Item | Value |
|---|---|
| Branch, HEAD | `main`, `bc35533b76ec4aa323e3814d39425c32f7e15c18` (same as `origin/main`) |
| Staged | 0 |
| Modified | 39 (36 before; the 3 added are listed below) |
| Untracked files | 23 (20 before; the workflow, the DMS versions file and this report are new) |
| `git diff --check` | clean |

Changed in this task, all uncommitted:

- **New:** `.github/workflows/ci.yml`, `Backend/integration/dms_constraints.txt`, this report.
- **Newly modified:** `ML/dms_ml/meal_plan/contracts.py`, `ML/tests/test_meal_plan_generation.py`, `Backend/tests/test_gmp_security_contract.py`.
- **Changed further:** `Backend/app/gmp/meal_plans/orchestrator.py`, `Backend/TESTING.md`, `Patient_App/check_integration.py`, `Patient_App/README.md`, `.vscode/settings.json` (comments only).

Every other file has the same SHA-256 as at the start of the task.

## 11. What needs separate authorization

1. **Commit and push GMP, so that CI can run.** Most earlier work is also uncommitted, and CI tests only what is pushed. Pushing the workflow alone would test the old code and fail.
2. After the first run: fix anything that only appears on Linux, then decide whether CI must be green before a merge.
