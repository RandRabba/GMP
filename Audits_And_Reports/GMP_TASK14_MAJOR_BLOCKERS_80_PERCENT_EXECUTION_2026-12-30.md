# GMP Task 14: major blockers and the way to 80%

30 December 2026. For the project lead.

## 1. Executive summary

**The score did not change: 71.6% declared, 69.8% conservative.** 80% cannot be reached from this repository alone. Every missing point needs a push, a decision, approved data, a change in DMS, or a hosted environment.

What did change is how much is left to do once those are available:

- **GMP runs on Linux.** The exact contents of the planned container were started there for the first time, and every Backend and engine test passed. The container itself has still not been built.
- **The first hosted environment can be checked with one command,** including real sign-in and the separation of patients. The check was rehearsed with both backends on this computer.
- **A Firebase test project can be set up with one command,** which refuses the production project.
- **Two weaknesses in GMP were fixed.** A weight entered just after midnight could block a plan, and restriction labels could be released without a source.
- **For DMS there is a tested patch and a specification** of what GMP still needs.

**The most useful next step is permission to commit and push.** It gives the first 0.8 points, and all work since the first commit exists only on this computer.

## 2. Baseline and final verified scores

| Score (of 94.5 points) | Before | After | Missing to 75% | Missing to 80% |
|---|---|---|---|---|
| Declared | 67.65 = 71.6% | 67.65 = **71.6%** | 3.225 points | 7.95 points |
| Conservative (R11 at 30%, R32 and R34 at 60%) | 65.95 = 69.8% | 65.95 = **69.8%** | 4.925 points | 9.65 points |

## 3. Actual engineering changes

| # | Requirement | Before | Now | Files |
|---|---|---|---|---|
| 1 | R33 | The base image could change without notice, and packages had versions but no checksums | Base image fixed by digest; 45 packages, each with its SHA-256; test tools left out; a tool renews the list | `Backend/Dockerfile`, `Backend/requirements.lock.txt`, `Backend/integration/lock_requirements.py` |
| 2 | R33 | The whole `Backend` folder was sent to the build, including any local key or `.env` | Only the app and the package list are sent | `Backend/.dockerignore` |
| 3 | R33 | Nothing noticed a file missing from the image | A test builds the image's folders and starts the service from them alone | `Backend/tests/test_gmp_container.py` |
| 4 | R38, R33 | The checks for a hosted environment were a list on paper | A script with 16 checks and fixed acceptance rules | `Backend/integration/staging_check.py`, `Backend/tests/test_gmp_staging_check.py` |
| 5 | R31 | The files for the test project had to be copied from a report | Files in the repository. Deployment to the production project is stopped, because these rules would lock its apps out | `Backend/firebase.gmp-test.json`, `Backend/firestore.gmp-test.rules`, `Backend/integration/refuse_production_project.js` |
| 6 | R08, R45 | **Defect:** the assessment treated a height or weight with the patient's own date as "from the future" between 00:00 and 03:00 in Bahrain. If the release requires that value, the plan was refused. The target calculation already accepted the date | Both use one rule. It takes effect when DMS accepts such values, see row 10 | `ML/dms_ml/meal_plan/targets.py`, `assessment.py`, `target_protocol.py` |
| 7 | R17, R18, R22 | **Gap:** Arabic names and labels such as "vegan" could be released without a source. A label could contradict the allergen data | Each entry names a source with version, licence and supplier. "Vegan" for a food in which milk is present refuses the release | `ML/dms_ml/meal_plan/release.py` |
| 8 | R35 | A key file of another Firebase project was not noticed at the start | A warning. It is not an error, because two projects are possible | `Backend/app/gmp/meal_plans/preflight.py` |
| 9 | R10 | Only a stand-in for the DMS sender of glucose events was tested | The actual sender of DMS is tested against GMP | `test_g4` in `Backend/tests/test_gmp_cross_backend_scenarios.py` |
| 10 | R08, R09, R10, R23 | What GMP needs from DMS was spread over several reports | One specification and one tested patch | `Backend/integration/DMS_INTERFACES.md`, `Backend/integration/dms_patches/measurement_local_date.patch` |

**Not changed:** clinical rules and thresholds, nutrition targets, medication and allergy rules, doctor permissions, D1 to D12, the app and the doctor's page. The contradictions in row 7 follow from the meaning of the words. They can only stop a release, never allow a food.

## 4. High-impact blockers addressed

**A** can be finished in GMP alone. **B** can only be prepared in GMP. **C** waits for somebody else. Points are what the requirement can still add.

| ID | Requirement | Score | Points | Class | Done in Task 14 |
|---|---|---|---|---|---|
| R33 | Deployment | 0% | 2.0 | B | Rows 1 to 4 |
| R38 | Real services, end to end | 30% | 1.4 | B | Row 4 |
| R31 | Firestore | 60% | 1.2 | B | Row 5 |
| R37 | Automated tests | 60% | 0.8 | B | All tests passed on Linux, so the first run on GitHub is less uncertain |
| R30 | "Too many requests" in the app | 30% | 0.35 | B | Nothing new; the patch was ready |
| R09, R10 | Medications, glucose readings | 30% | 0.7, 1.4 | B | Rows 9 and 10 |
| R17, R18, R22 | Arabic names, Bahrain foods, restrictions | 30% | 1.4, 0.7, 1.4 | B | Row 7 |
| R08, R11 | Body data, targets without a doctor | 60% | 0.8, 1.2 | C | Row 6 for R08 |
| R23 | Patient-entered allergies | 60% | 1.2 | C | None; both answers were already tested |
| R01, R04, R05, R06 | Plan length, portions, variety, no approval step | 60% | 1.2, 0.8, 0.4, 1.2 | C | None |
| R15, R16, R21 | Foods, meals, allergic patients | 30% | 2.1 each | C | None; they need approved data |
| R40, R41 | Unsafe ingredients, preferences | 30%, 0% | 1.4, 1.0 | C | None; a policy and D8 are missing |

**No open requirement is in class A.** Together these are the 26.85 missing points of the declared score.

## 5. Exact test evidence

**All results are from this task, on the final code, unless marked.** The rows overlap and must not be added up. Skipped is not passed.

Environment: Windows 11; Python 3.13 and 3.12; Flutter 3.44.1; Firestore emulator 1.22.0; Microsoft Edge. The tests ran in a clean copy. The System Backend and the app came from an earlier copy of the public DMS commit `8dfa3099008bc999409c3e388534318bff882bbc`.

| Suite | Command | Passed | Failed | Skipped | Before |
|---|---|---|---|---|---|
| Backend, 3.13 and 3.12 (each) | `python -m pytest tests` in `Backend` | 2,160 | 0 | 280 | 2,132 |
| Engine, 3.13 and 3.12 (each) | `python -m pytest tests` in `ML` | 538 | 0 | 7 | 517 |
| **Backend on Linux** (new) | The same | 2,156 | 0 | 284 | - |
| **Engine on Linux** (new) | The same | 538 | 0 | 7 | - |
| Storage on the emulator | `python -m pytest tests/test_gmp_meal_plans_firestore.py tests/test_gmp_firestore_timeouts.py tests/test_gmp_production_engineering_firestore.py` | 199 | 0 | 0 | 199 |
| Access rules for the test project | `python -m pytest tests/test_gmp_firestore_rules.py`, emulator with `firestore.gmp-test.rules` | 19 | 0 | 0 | 19 |
| Rehearsal of the tests for a real project | `python -m pytest tests/test_gmp_firestore_real_project.py`, on the emulator | 14 | 0 | 1 | 14 |
| Cross-backend, SQLite | `python integration/run_dms_integration.py --dms-dir <copy> --ml-dir ../ML --out <folder>` | 74 | 0 | 0 | 72 |
| Cross-backend, emulator | The same, with `FIRESTORE_EMULATOR_HOST` | 74 | 0 | 0 | 72 |
| App screens, live servers | The same, with `--skip-scenarios --patient-app <copy>` | 82 | 0 | 0 | 82 |
| Doctor's page in Edge | The same, with `--skip-scenarios --dashboard <copy>` | 13 | 0 | 0 | 13 |
| Whole app on an Android virtual device, live servers | The same, with `--skip-scenarios --patient-app <copy> --device <serial>` | 4 | 0 | 0 | 4 |
| Dart analyzer | `python Patient_App/check_integration.py --app <copy> --analyze` | No issues | | | No issues |
| CI file | `actionlint .github/workflows/ci.yml` | No errors | | | No errors |
| DMS suite with the patch, in a copy | `python -m pytest` in the DMS `backend` | 1,150 | 3 | 10, and 212 errors | 1,143 without the patch |
| Access rules of DMS; app with the R30 patch | **Carried forward from Task 13** | 19; 65 | 0 | 0 | the same |

- **New: 51 test cases** (28 Backend, 21 engine, 2 cross-backend). The patch for DMS has 7 more.
- **How Linux was tested.** Docker is not installed here. The files of the official Python image, at the fixed digest, and the 45 locked packages were unpacked on the Linux system of an Android virtual device. There the service started with a complete configuration, refused to start with an empty one, answered its health address, and stopped cleanly. **This is not a built container:** the build itself, the container's user and its network were not tested. The 4 additional skipped tests need Node.
- **Controls.** Five deliberate mistakes in the container files were all found by the new test. The staging check failed, as it should, for six kinds of faulty service. The new date tests fail without the fix.
- **The 3 failures and 212 errors in the DMS suite are not caused by the patch.** The same ones appear without it. Nearly all come from the Bahrain food file, which is not in the public repository.
- **GMP also works with the patched DMS copy.** The 26 cross-backend tests that depend most on patient information passed against it (SQLite). The other 48 were not run against the patched copy.
- **Not tested, because it is not available here:** GitHub Actions, a container build, real Firebase or Firestore, real sign-in, hosting, a physical phone. The emulator, the stand-in for sign-in and the virtual device are not evidence for any of these.

## 6. Requirement-by-requirement scoring changes

**No requirement qualifies for an upgrade.** All 45 were evaluated again: the 23 complete ones passed all tests again and stay at 100%; the 22 open ones keep their scores. In the conservative score, R11, R32 and R34 also stay as they were.

| ID | Previous and proposed | Why the new work is not enough |
|---|---|---|
| R33 | 0% and 0% | The requirement is the deployment. Nothing is hosted, and the image has not been built |
| R38 | 30% and 30% | The essential part, real services, is missing. A rehearsal with stand-ins does not replace it |
| R31 | 60% and 60% | The rubric asks for a real project. Files and rehearsals are preparation |
| R37 | 60% and 60% | The missing evidence is a green run on GitHub. Linux results from this computer are not that run |
| R10 | 30% and 30% | The sender works, but DMS does not call it, and no rule says which readings are critical (D7) |
| R17, R18, R22 | 30% and 30% | The structure is better, but the real names, licence and restriction data are still missing |
| R08, R09, R23, R30 | Unchanged | They wait for D4, D6, D3 and a change in the app |

## 7. Remaining external blockers and the precise action for each

In the recommended order. Totals assume that every step above is also done: declared / conservative.

| # | Smallest next action | Who | Accepted when | Points | Total after |
|---|---|---|---|---|---|
| 1 | Allow the commit and push of this work, and a pull request | Project lead | All 9 results on GitHub are green (R37) | 0.8 | 72.4 / 70.6 |
| 2 | Answer D3: may allergies be used before a doctor reviews them? Then set the two switches in DMS | Doctor, project lead, DMS team | The chosen behaviour passes across both backends (R23) | 1.2 | 73.7 / 71.9 |
| 3 | Create an empty Firebase project and follow `Backend/TESTING.md`, section 4a | Project lead | 15 passed, 0 skipped on that project (R31) | 1.2 | 74.97 / 73.2 |
| 4 | Apply `Patient_App/patches/optional_rate_limit_429.patch` in the DMS app | DMS team | The app's tests pass there (R30) | 0.35 | **75.3** / 73.5 |
| 5 | Name a hosting platform and provide https addresses and three synthetic accounts. Then run `staging_check.py` (`Backend/TESTING.md`, section 4c), and test once on a phone | Project lead | The script reports no failure, the image from CI is the one that runs, and the phone completes the flow (R33, R38) | 3.4 | 78.9 / 77.1 |
| 6 | Fill in `ML/data/release/gmp_release_settings_v1.json` and `gmp_target_protocol_settings_v1.json` with approved values and sources | Doctor, nutrition specialist, project lead | The cross-backend tests pass with the approved release (R04, R05, R06, R08, R11) | 4.4 (5.3) | **83.6 / 82.8** |

Not needed for 80%, but still open:

| Blocker | Requirements | Precise action |
|---|---|---|
| Date after midnight | None scored | DMS team: apply `measurement_local_date.patch` |
| D7 and D6 | R10, R09 | Doctor: decide which readings are critical and how medications are handled. Then DMS follows `Backend/integration/DMS_INTERFACES.md` |
| Food data (D5) | R15, R16, R17, R18, R21, R22 | Data owner and nutrition specialist: licence, foods, Arabic names, and allergen and restriction data, each with its source |
| Unsafe ingredients; D8 | R40; R41 | Project lead and nutrition specialist: decide the policy, and whether preferences belong to this release |

## 8. Safety and regression assessment

- **No regression was found.** Every suite passed on the final code.
- **Patient safety behaviour is the same or stricter.** Row 7 can only refuse a release. Row 6 accepts one more day for height and weight, exactly as the target calculation already did; two days ahead is still refused.
- **Existing release files with Arabic names or restriction labels now need sources.** No such file exists in the repository; the release form lists the new fields.
- **The fixed base image receives no security updates by itself.** `Backend/DEPLOYMENT.md`, section 3, explains how to renew it. Somebody must own this task after deployment.
- **The staging check signs in with test accounts.** Its passwords come from the environment and are never printed or stored. It refuses the production project.
- **Remaining risk:** the container build and everything about a hosting platform are still untested.

## 9. Git operations

| Check | Before | After |
|---|---|---|
| Branch and commit | `main`, `bc35533b76ec4aa323e3814d39425c32f7e15c18` | The same |
| Staged files, stashes, other branches | 0, 0, 0 | The same |
| Modified, new files | 64, 51 | 66, 63 (with this report) |

**No commit, push, deployment, staging, stash, reset, clean or branch change took place.** All 373 files from the start still exist. `SUBMISSION_2026-12-29/GMP_TEST_EVIDENCE.md` marks every file that this task changed. A search for known key patterns in the changed and new files found none.

## 10. DMS working directory

**It was not opened, hashed, changed or used by any command.** All work with DMS used an earlier copy of its public commit in a temporary folder, and the patch was applied only there. For the same reason, this report makes no statement about the current state of that directory.

Other outside contact was limited to anonymous downloads: the Python image from Docker Hub and packages from the Python index. No Firebase project was contacted, and no credentials or real patient data were used. The virtual device ran in a mode that saves nothing.
