# GMP: external integration handoff

30 December 2026. For the project lead, the DMS team and the doctor who decides D3. Each section can be used on its own. **Sections 1 (R37), 2 (R30) and 4 (R31) are done, and section 5 (R33) is done as a short hosted test (31 December 2026).** Nothing in sections 3 and 6 has been carried out, except the local checks that are named.

| Section | Requirement | Points | Who |
|---|---|---|---|
| 1. Push and CI: **done** | R37 | 0.8, counted | Project lead |
| 2. App patch: **done** | R30 | 0.35, counted | DMS team |
| 3. Decision D3 | R23 | 1.2 | Doctor and project lead, then DMS team |
| 4. Firebase test project: **done** | R31 | 1.2, counted | Project lead |
| 5. Hosting: **tested for a short time** | R33 | 1.2, counted; 0.8 left | Project lead |
| 6. Test on a phone | R38 | 1.4 | Project lead, DMS team |

## 1. Push and CI (R37): done

**Done on 30 December 2026.** All 9 jobs were green for commit `2c5ce69` (run 52766873999) and for commit `5c7bdf2` ([run 52782371084](https://github.com/RandRabba/GMP/actions/runs/52782371084), CI run 4). The steps below are kept for later pushes.

**Before the push**

1. Look at the list from `git status`. Two entries need care:
   - `Backend/requirements.lock.txt.bak` is an older copy of the lock file. It does not belong in the repository unless you want to keep it there.
   - `.gitattributes` is new and must be included. Without it, the first CI job fails.
2. After the commit and before the push, run in the repository folder:

```powershell
git diff --check origin/main HEAD
```

No output means that the job "Repository checks" will pass.

**After the push**, open the Actions page of the repository, workflow "GMP tests". All of these must be green:

| Job | Local evidence |
|---|---|
| Repository checks | Failed in a simulated push; passes after the fix |
| Backend, Python 3.12 and 3.13 | Passed on Windows with both versions, and on Linux with 3.12 |
| Engine, Python 3.12 and 3.13 | The same |
| Firestore emulator | The same tests passed here |
| Container image | Not possible on this computer (no Docker). GitHub Actions built the image and started it |
| Cross-backend (SQLite) | Passed on Windows |
| Patient app screens | Passed on Windows |

- **If a job is red:** open it, copy the first error and the job's name. Do not repeat the run without a change, except when a download failed.
- **CI needs the public repository `RandRabba/DMS-Backend`** at commit `9140bfb` (`DMS_COMMIT` in `.github/workflows/ci.yml`). If that repository becomes private, the last two jobs fail.
- **Evidence for R37:** the address of a run in which every job is green, for the commit that is on `main`.

## 2. App patch for "too many requests" (R30): done

**Done on 30 December 2026.** The patch is commit `9d6d28e`, merged into the `main` branch of DMS as `9140bfb`. GMP has copied the changed files back. Proven: the merged app (DMS commit `9140bfb`) against a local GMP server with the default limits, with synthetic data. **CI for this change is green:** [GitHub Actions run 52808451275](https://github.com/RandRabba/GMP/actions/runs/52808451275) (CI run 6), commit `b48808d`: all 9 jobs, including the patient app job with this test, in 4m 27s. A physical phone and a hosted server were not tested. Record: `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 5.

**Do not apply the patch again.** The rest of this section is kept as history.

**Purpose:** when GMP limits requests, the app shows a clear message with the waiting time instead of a general error.

| | |
|---|---|
| File | `Patient_App/patches/optional_rate_limit_429.patch` |
| Made for | DMS commit `8dfa309` |
| Changes in `patient_interface/` | `lib/gmp_errors.dart` (new), `lib/gmp_meal_plan.dart`, `lib/gmp_meal_plan_screen.dart`, `lib/gmp_meal_replacement_screen.dart`, `lib/l10n.dart`, `test/gmp_rate_limit_test.dart` (new) |
| Checked before the merge, on a copy of the public commit | Applies and can be removed again; 68 GMP tests of the app pass, 8 of them new; the analyzer reports nothing |

**Steps, in the root folder of DMS and on a new branch**

```powershell
git apply --check <GMP>/Patient_App/patches/optional_rate_limit_429.patch
git apply <GMP>/Patient_App/patches/optional_rate_limit_429.patch
cd patient_interface
flutter test test/gmp_rate_limit_test.dart
flutter test
```

- **"Patch does not apply" on Windows** usually means different line endings. Add `--ignore-whitespace` to `git apply`. Then undo the change by dropping the branch, not with `git apply -R`, which leaves some line endings changed.
- **Rollback before the commit:** `git apply -R <the same file>`. After the commit: `git revert`.
- **After the merge, GMP copies the changed files back**, because both repositories must hold the same app files.
- **Evidence for R30:** the commit in DMS, the output of the two test commands, and a test of the app with the default limits of a real GMP server (`Backend/integration/gmp_rate_limit_live_test.dart`).

## 3. Decision D3: allergies that a patient entered (R23)

**The question:** may GMP use allergies and restrictions that a patient entered before a doctor has reviewed them?

**Today:** no. DMS sends them as "unknown", and GMP refuses every plan until the review.

| Answer | What happens | Built? |
|---|---|---|
| (a) Yes | GMP uses the entry at once. Foods with the allergen, or without verified allergen information, are excluded | Yes, and tested across both backends. Off by default |
| (b) Only "I have none" | "I have no allergies" is used at once; every named allergy waits for the doctor | **No.** DMS needs a small change in `allergies_field` and `restrictions_field` of `backend/app/services/patient_info.py`, and tests |
| (c) No | As today | Yes, and tested |

**What to consider**

- **With (a) or (b), a patient who forgets an allergy or enters "none" by mistake receives a plan without a doctor noticing.** GMP cannot detect this.
- **With (c), every patient waits for a doctor**, also those without allergies.
- In all three cases, an allergy that has no supported food group still blocks the plan.
- D3-A (allergies) and D3-R (restrictions) can have different answers.

**After the decision**

1. Record it in `GMP_OWNER_DECISION_FORM.md`, section 2, rows D3-A and D3-R, with name, role and date.
2. For (a), the DMS team sets `GMP_ACCEPT_UNREVIEWED_PATIENT_ALLERGIES=true`, and for restrictions `GMP_ACCEPT_UNREVIEWED_PATIENT_RESTRICTIONS=true`. **These are settings of DMS, not of GMP.** For (c), nothing changes.
3. Repeat `test_c1_an_allergy_the_doctor_has_not_reviewed_blocks_the_plan` and `test_c1b_with_the_setting_on_an_unreviewed_allergy_is_used_and_still_protects_the_patient`.

**Until then, both settings stay off.**

## 4. Firebase test project (R31): done

**Done on 30 December 2026** on `gmp-verification-test`, commit `5c7bdf2`, synthetic data only (reported by the project owner):

- **Run 1:** 8 failed, 7 passed, because the indexes were not ready.
- **Run 2, without a code change:** 15 passed, 0 skipped.
- Record: `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 4. **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**

The steps below are kept for a repetition. **Each one needs your explicit permission first.** Only the project `gmp-verification-test`; never the production project.

1. Follow `Backend/TESTING.md`, section 4a: check the project (read only), deploy indexes and rules, wait until all indexes show **Enabled**, run the tests.
2. The configuration `Backend/firebase.gmp-test.json` refuses the production project. Its rules deny every client; GMP's own service account is not affected.
3. **Evidence for R31:** 15 passed, 0 skipped, with the line `REAL project gmp-verification-test`.

| Local evidence before the real test | Result |
|---|---|
| Storage, simultaneous writes, failures, timeouts | Passed on the emulator |
| Long random histories and a very large patient record (new) | Passed on the emulator |
| Access rules | 21 passed with the rules of DMS |
| Indexes | Compared with the queries in the code. The emulator does not enforce indexes, so only the real project could prove them; run 2 did |

## 5. Hosting (R33)

**Hosted test done on 31 December 2026** on Render Free with synthetic accounts: 15 PASS, 0 FAIL, only `isolation` NOT RUN. Both services were deleted afterwards. The other 0.8 points need a released catalogue. Record and limits: `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 8. The steps below are kept for the next hosted version.

1. Choose a host that runs containers and offers https, and a region (data protection).
2. Build: `docker build -f Backend/Dockerfile -t gmp-backend .` in the repository folder. The container listens on the port in the variable `PORT`, else on **8000**. For Render, see `Backend/DEPLOYMENT.md`, section 3a.
3. Enter the settings and secrets listed in `Backend/DEPLOYMENT.md` in the host's secret store, never in a file of the repository. The service does not start when one is missing.
4. Use one instance at first: request limits and counters are kept in the memory of each instance.
5. **Evidence for R33:** `Backend/integration/staging_check.py` against the https address (`Backend/TESTING.md`, section 4c). The rating rule is in `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 7; the steps for Render are in `GMP_RENDER_TEST_GUIDE.md`.

**Checked today without Docker:** the files of the official Python image and the locked packages ran GMP's tests on Linux. GitHub Actions has since built the image itself and started it.

## 6. Synthetic patient on a phone (R38)

Needs sections 4 and 5, and a test version of DMS and of the app.

| Step | Expected |
|---|---|
| Sign in with a synthetic account | The account opens |
| Enter sex, date of birth, height, weight, allergies | Saved and shown again after a restart of the app |
| The linked doctor reviews the entry (if D3 is not "yes") | The entry is marked as reviewed |
| Request a plan for 7 days | The plan appears, with the foods and amounts |
| Replace one meal | Only that meal changes; the old plan is in the history |
| Send a synthetic critical reading twice, as in `test_g4` | One new plan, then a hold; the app asks the patient to contact the doctor |
| The doctor clears the hold on the web page | New plans are possible again |

**Evidence for R38:** date, app version, both addresses, one screenshot per step. Synthetic data only.
