# GMP Task 12: critical path preparation for 75% and 80%

30 December 2026. For the project lead, and for the clinical reviewers who must decide D3 to D12.

## 1. Executive summary

**No points were gained.** Nothing newly passed the rubric's evidence bar.

| Score (of 94.5 points) | Before | After | Missing to 75% | Missing to 80% |
|---|---|---|---|---|
| Declared | 67.65 = 71.6% | 67.65 = **71.6%** | 3.225 points | 7.95 points |
| Conservative (R11 at 30%, R32 and R34 at 60%) | 65.95 = 69.8% | 65.95 = **69.8%** | 4.925 points | 9.65 points |

- **Every remaining step to 75% needs a permission, a decision or an external service.** The GMP-side preparation is finished for all four: R37, R30, R23 and R31.
- **D3 to D12 are all still open.** No document in the repository approves any of them.
- **One safety gap was found and closed.** The tests for a real Firebase project would have accepted the DMS production project, because it holds no GMP data. They now always refuse it, and they refuse any project that something else uses.
- **The CI workflow looks ready but has never run.** Only a run on GitHub can prove it.

## 2. Repository baseline and preservation findings

Recorded at 00:17 on 30 December, before any change.

| Item | GMP | DMS-Backend (read only) |
|---|---|---|
| Branch and commit | `main`, `bc35533b76ec4aa323e3814d39425c32f7e15c18` | `8dfa3099008bc999409c3e388534318bff882bbc` |
| Uncommitted work | 61 modified and 46 new files | Unchanged since the earlier baseline |
| Staged, stashed | 0, 0 | Not touched |
| Files hashed | 368 | 735, all identical to the earlier baseline |

- The working copy was in the state in which Task 11 left it. The code was the code that Task 11 tested.
- **The uncommitted work is the main preservation risk.** Everything since the first commit exists only on this computer. No Git action was taken, as instructed.

**Files changed by Task 12:**

| File | Change |
|---|---|
| `Backend/tests/test_gmp_firestore_real_project.py` | Two new refusals and two tests for them |
| `Backend/TESTING.md` | Expected counts, new refusals, link to section 5 |
| `SUBMISSION_2026-12-29/GMP_REMAINING_DECISIONS.md` | The D12 entry was incomplete: it left out that the System Backend requires all three main meals |
| `SUBMISSION_2026-12-29/GMP_80_TO_100_PERCENT_ROADMAP.md`, `SUBMISSION_2026-12-29/GMP_TEST_EVIDENCE.md` | Test counts and file list |
| This report | New |

## 3. Decision register D3 to D12

**The codes are those of `Documentation/GMP_REMAINING_BLOCKERS.md`.** The questions and options come from `Documentation/GMP_SCOPE_RECONCILIATION_AUDIT.md`, section 12. `GMP_DECISION_REGISTER.md` uses D1 to D7 for different nutrition questions, so an approval must name the document.

**Unchanged:** D1 = (b) and D2 = (a), both decided on 28 December 2026.

**Status of D3 to D12: OPEN, all ten.** No recorded approval was found, and `GMP_MASTER_CLINICAL_DECISION_BLOCKERS.md` lists every group as unreviewed. This register recommends nothing. "Today" describes what the code does, not an approved choice.

| Code | Subject | Requirements | Who decides | Can GMP work continue now? |
|---|---|---|---|---|
| D3 | Patient-entered allergies | R23 | Doctor, project lead | Nothing left to build in GMP |
| D4 | Nutrition targets | R08, R11 | Doctor or nutrition specialist, project lead | Nothing left until values exist |
| D5 | Food sources | R15 to R18 | Project lead, nutrition specialist, data owner | No |
| D6 | Medications | R09 | Doctor | No |
| D7 | Glucose readings | R10 | Doctor | No |
| D8 | Food preferences | R41 | Project lead | No |
| D9 | Data retention and PDF | None scored | Project lead, data-protection owner | No |
| D10 | Measuring outcomes | None scored | Project lead, doctor | No |
| D11 | Plan length | None scored | Project lead, doctor | Current behaviour works |
| D12 | Optional main meals | R42 | Doctor or nutrition specialist, project lead | GMP side works |

### D3: patient-entered allergies

- **Question:** may the System Backend send allergies and dietary restrictions to GMP before a doctor has reviewed them?
- **Why it matters:** without it, a patient whose entries nobody reviewed gets no plan.
- **Today:** the plan is refused with `allergy_information_missing`.
- **Options:** (a) yes, through two System Backend settings; (b) only for "no allergies" and "no restrictions"; (c) no.
- **Technical facts:** the settings are `GMP_ACCEPT_UNREVIEWED_PATIENT_ALLERGIES` and `GMP_ACCEPT_UNREVIEWED_PATIENT_RESTRICTIONS` in DMS, both off. They cover (a) and (c). Option (b) needs a DMS code change.
- **Evidence:** `Backend/tests/test_gmp_cross_backend_scenarios.py`, `test_c1_an_allergy_the_doctor_has_not_reviewed_blocks_the_plan` and `test_c1b_with_the_setting_on_an_unreviewed_allergy_is_used_and_still_protects_the_patient`.
- **Missing:** the choice, separately for allergies and for restrictions. For (a), someone must also change the settings in DMS.

### D4: nutrition targets

- **Question:** how are targets calculated? Open are the equation, activity factor or collected activity level, BMI bands, carbohydrate, protein and fat, split between meals, tolerance and ages.
- **Why it matters:** without values, only a doctor can enter targets.
- **Today:** a doctor enters targets in DMS. The calculation is off.
- **Options:** the repository offers no approved values and no list of alternatives. The blank form is `ML/data/release/gmp_target_protocol_settings_v1.json`.
- **Technical facts:** DMS does not collect the activity level. If it is wanted, DMS must change; one fixed factor for everyone needs no DMS change.
- **Evidence:** `ML/dms_ml/meal_plan/target_protocol.py`, `ML/scripts/build_target_protocol.py`, `ML/tests/test_target_protocol.py`, and the cross-backend tests `test_h1_age_sex_height_weight_and_bmi_decide_the_targets_without_a_doctor` and `test_h6_approved_protein_and_fat_rules_reach_the_plan_through_the_protocol_file`. All use invented values.
- **Missing:** the completed form with sources, and a named reviewer.

### D5: food sources

- **Question:** which food databases may be used, and who supplies Arabic names and local dishes?
- **Why it matters:** no food is released, so no real plan is possible.
- **Today:** 39 candidate foods and 19 meals exist. None is approved, and none has an Arabic name.
- **Options:** (a) ask for permission to use the Bahrain database; (b) a first release with USDA data only; (c) another licensed regional source.
- **Evidence:** `Documentation/SOURCES_AND_PUBLICATION_NOTES.md`, `GMP_CANDIDATE_CATALOGUE_REPORT.md`, `GMP_BASIC_INGREDIENT_SOURCE_AUDIT.md`.
- **Missing:** the choice, any written licence, and a supplier for names and dishes. Separately, each food needs reviewed allergen and restriction data (R21, R22).

### D6: medications

- **Question:** may medications change meals, or only allow or block a plan?
- **Why it matters:** medications are an input of the plan, but no rule exists.
- **Today:** two release settings are blank, so nothing can be released. A plan for a patient with active medications is refused when the setting is `block_when_active`.
- **Options:** (a) allow or block only; (b) rules that a clinician defines.
- **Technical facts:** the settings are `medication_rule` and `require_known_medications` in `ML/data/release/gmp_release_settings_v1.json`. DMS reports "not collected" when there are no prescriptions, so it cannot state that a patient takes none.
- **Evidence:** `ML/dms_ml/meal_plan/eligibility.py`, `ML/tests/test_meal_plan.py` `test_active_medication_blocks_when_no_rule_is_approved`, and the cross-backend test `test_d5_missing_medication_information_is_not_read_as_none`.
- **Missing:** the choice, both setting values, and the rules if (b) is chosen.

### D7: glucose readings

- **Question:** which readings are critical (also called GL-1), and do glucose patterns or abnormal but controlled readings change future meals?
- **Why it matters:** without a definition of critical, the safety hold never starts for real patients.
- **Today:** GMP never classifies a reading itself, and no meal is adjusted.
- **Options for adjusting meals:** (a) none, which contradicts the project text of 27 December ("adjusts future meals"); (b) a rule that a doctor defines. The repository gives no options for the critical limits.
- **Technical facts:** `APPROVED_ADJUSTMENT_RULES` in `ML/dms_ml/meal_plan/glucose.py` is empty. In DMS, only a test calls the function that sends glucose events, so real use also needs a DMS change.
- **Evidence:** `GMP_GLUCOSE_CLASSIFICATION_REVIEW_PACKAGE.md`.
- **Missing:** the critical limits, the choice above, and confirmation of the two proposed rules for late readings in `SUBMISSION_2026-12-29/GMP_REMAINING_DECISIONS.md`, section 4.

### D8: food preferences

- **Question:** are likes and dislikes part of this release?
- **Why it matters:** one project text lists them, later ones do not.
- **Today:** they are not collected.
- **Options:** (a) yes, which needs a DMS field, an app screen and an engine rule; (b) later.
- **Missing:** the choice.

### D9: data retention and PDF

- **Question:** does the rule of 20 November apply to meal plans? It says: delete 6 or 3 months after the end, notify 7 days before, and offer a PDF.
- **Why it matters:** it was written for an older plan model and never cancelled.
- **Today:** plans are kept without a limit, and there is no PDF.
- **Options:** (a) adapt it to meal plans, which needs a storage job, a notification and a PDF; (b) cancel it.
- **Missing:** the choice, and any legal retention duty.

### D10: measuring outcomes

- **Question:** does GMP evaluate results such as HbA1c or adherence, and reassess the plan?
- **Why it matters:** it was in the design of 5 December but not in the correction of 18 December.
- **Today:** nothing is measured.
- **Options:** (a) cancelled; (b) later; (c) now, which is large work with new data.
- **Missing:** the choice.

### D11: plan length

- **Question:** does the patient always choose the length, or does GMP recommend one?
- **Why it matters:** a recommendation was an early idea and was never settled.
- **Today:** the patient chooses 7, 14, 30 or 90 days.
- **Options:** (a) the patient chooses; (b) GMP recommends, which needs a rule.
- **Evidence:** `Backend/app/routers/gmp_meal_plans.py`.
- **Missing:** the choice, and the rule if (b) is chosen.

### D12: optional main meals

- **Question:** may breakfast, lunch or dinner be left out for a patient?
- **Why it matters:** the two backends behave differently.
- **Today:** the System Backend refuses doctor-entered targets without all three. GMP plans exactly the meals in the targets it receives.
- **Options:** keep all three required, or allow optional main meals. The second needs a DMS change for targets that a doctor enters.
- **Evidence:** DMS `backend/app/schemas/patient_info.py` (`MAIN_SLOTS`), and `ML/tests/test_meal_plan_generation.py` `test_the_request_slots_come_from_the_patients_own_targets`.
- **Missing:** the choice.

**To record a decision,** use `GMP_DOCTOR_QUICK_DECISION_FORM.md`: document and code, option, name and role, date, evidence.

## 4. CI readiness

**The workflow has never run on GitHub.** The checks below are local.

| Check of `.github/workflows/ci.yml` | Result |
|---|---|
| Syntax, with actionlint 1.7.12 | No errors |
| Every file that a job uses exists and is not ignored by Git | Yes |
| Jobs | 7: `repository`, `backend`, `engine`, `firestore-emulator`, `container`, `cross-backend`, `patient-app`. Two run on Python 3.12 and 3.13, so 9 results |
| Secrets or paid services needed | None. All jobs use GitHub's `ubuntu-24.04` runners |
| Access to other repositories | Only DMS-Backend, at a fixed commit, readable without sign-in |
| Fixed versions of actions, Flutter and DMS match their tags | Yes (checked in Task 11) |
| Linux packages for Python 3.12 and 3.13 | All 51 available (checked in Task 11) |

**Only a real run can show:** the container build (no Docker here), all behaviour on Linux, and whether the jobs finish within their time limits on GitHub's computers.

**What starts the workflow:** a push to `main`, a pull request, or a manual start. Pushing another branch alone does not start it; it also needs a pull request.

**Evidence for R37:** the link to a run with all 9 results green, and its commit.

## 5. Firebase guide for a non-production project

**Status: not available yet.** Nothing in this section was run against Firebase.

> **Never use the production project `dmsa-d5604`.** It holds the DMS data. Never run `firebase deploy` inside the DMS folder: its default project is production. Never copy real patient data into the test project.

### Step 1: create the project

- Create a **new** Firebase project that only this test uses, with a Firestore database in native mode.
- Choose the location deliberately, because it cannot be changed later.
- The test writes about 1,500 documents and deletes them again. Check the project's current limits first.

### Step 2: indexes and security rules

GMP needs the 4 indexes in `Backend/firestore.indexes.gmp.json`. GMP's server uses a service account, so apps need no direct access. For this isolated project, the rules can refuse everybody.

Work in an **empty folder outside both repositories**, without a `.firebaserc` file. Copy the index file into it and add two files.

`firebase.json`:

```json
{"firestore": {"rules": "firestore.rules", "indexes": "firestore.indexes.gmp.json"}}
```

`firestore.rules`:

```text
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /{document=**} { allow read, write: if false; }
  }
}
```

Then run this from that folder, always with the project id:

```powershell
firebase deploy --only firestore --project <test project id>
```

Wait until the Firebase console shows all 4 indexes as enabled. **These rules are for the test project only.** Deploying them to the DMS project would lock its apps out.

### Step 3: service account

- Create a key for a service account of the test project. Store it outside both repositories, and never send or commit it.
- The name patterns in `.gitignore` are only a second line of defence.

### Step 4: confirm that the target is safe

Before running, check that:

- the project id is not `dmsa-d5604`;
- the console shows an empty database;
- `project_id` in the key file is the test project;
- `FIRESTORE_EMULATOR_HOST` is not set.

The test repeats these checks and stops without changing anything if one fails. It cannot know whether another project is important, so the person who runs it must check.

### Step 5: run

From `Backend`, with the environment of `Backend/TESTING.md`:

```powershell
$env:DMS_FIREBASE_CREDENTIALS = "<path of the key file>"
$env:GMP_FIRESTORE_REAL_PROJECT = "<test project id>"
.venv\Scripts\python -m pytest -rs -s tests/test_gmp_firestore_real_project.py
Remove-Item Env:GMP_FIRESTORE_REAL_PROJECT, Env:DMS_FIREBASE_CREDENTIALS
```

`DMS_GMP_FIRESTORE_TIMEOUT_SECONDS` is optional (default 10). Leave it unset, so that the result describes the normal setting.

**Expected: 15 passed, 0 skipped.** A skipped test means that something was not proven.

| Covered | Not covered |
|---|---|
| All 4 indexes; plans of 7 and 90 days with times; repeated and simultaneous requests; hold and clearance; backup and restore; reading without sign-in is refused | Real sign-in, access by a signed-in user, the DMS rules, hosting, a phone, load from many patients |

### Step 6: evidence for R31

- the full output, including the line `REAL project <id>`, the result and the printed times;
- a picture of the 4 enabled indexes;
- the date, and the GMP commit or file state that was tested;
- a picture of the empty database after the test.

Do not include the key file or its contents.

### Step 7: clean up

- The test deletes its own documents. Confirm it in the console.
- If a run is interrupted, start it again: it recognises its own leftovers and removes them.
- Delete the service-account key when the test is finished. Keep the project only if it stays free of patient data.

## 6. Critical path to 75% and 80%

Percentages in the last column are totals if every step above is also done: declared / conservative.

### To 75%

| Requirement | Now | Exact missing evidence | GMP preparation left | External need | Blocked? | Points | Total after |
|---|---|---|---|---|---|---|---|
| **R37** CI | 60% | A green run on GitHub | None | Permission to commit and push, then a pull request | Yes | +0.8 | 72.4 / 70.6 |
| **R30** "Too many requests" in the app | 30% | The patch in the DMS app, with its test passing | None. `Patient_App/patches/optional_rate_limit_429.patch` is ready | The DMS team applies it | Yes | +0.35 | 72.8 / 71.0 |
| **R23** Patient-entered allergies | 60% | Decision D3, and its setting active in DMS | None | Doctor and project lead; DMS setting | Yes | +1.2 | 74.1 / 72.3 |
| **R31** Firestore | 60% | Section 5 completed on a real test project | None | A Firebase test project | Yes | +1.2 | **75.3** / 73.5 |

**All four are needed for 75% on this route.** The conservative count needs further points from the next table.

### To 80%

| Requirement | Now | Exact missing evidence | GMP preparation left | External need | Blocked? | Points | Total after |
|---|---|---|---|---|---|---|---|
| **R33** Hosting | 0% | The service running at an address, with secrets and a passed health check | None that does not depend on the platform | Hosting choice (PL-10), address, secrets | Yes | +2.0 | 77.5 / 75.7 |
| **R38** Real sign-in and phone | 30% | One synthetic patient completes the flow on a physical phone, with real Firebase sign-in, against the hosted service | None before R33 | R33, a Firebase sign-in setup, a phone | Yes | +1.4 | 78.9 / 77.1 |
| **R04, R05, R06** Release values | 60% each | 21 approved settings, a named reviewer, a registered release | None. The form and builder are ready | Nutrition specialist, doctor, project lead | Yes | +2.4 | 81.5 / 79.7 |
| **R08, R11** Targets | 60% each (R11 conservative: 30%) | An approved protocol (D4), working with real settings | None. The form and builder are ready | Doctor or nutrition specialist; DMS if the activity level is collected | Yes | +2.0 (conservative +2.9) | **83.6 / 82.8** |

**80% cannot be reached on this route without clinical approvals.** Permission, Firebase, hosting and a phone together end at 78.9%.

## 7. Local verification

Environment: Windows 11, Python 3.13 and 3.12, a clean copy of the repository's files with Linux line endings, outside both repositories. No credentials and no Firebase connection.

| Check | Command | Result |
|---|---|---|
| Backend, Python 3.13 and 3.12 (each) | `python -m pytest tests` in `Backend` | 2,096 passed, 0 failed, 259 skipped |
| Engine, Python 3.13 and 3.12 (each) | `python -m pytest tests` in `ML` | 517 passed, 0 failed, 7 skipped |
| Rehearsal of the Firebase tests on a local emulator | `python -m pytest -rs -s tests/test_gmp_firestore_real_project.py` with a `demo-` project | 14 passed, 1 skipped |
| The same, with an unrelated collection in the database | The same | Refused as intended. The other document stayed, and nothing was written |
| The same, with the production id and an invented key file | The same, without the emulator | Refused as intended before any connection was made |
| CI file | `actionlint .github/workflows/ci.yml` | No errors |
| Configuration check, production mode | `python -m app.gmp.meal_plans.preflight` | Refuses to start with 4 errors. This is correct: nothing is released |
| Configuration check, development mode | The same with `--development` | 0 errors, 4 warnings |

- **Skipped tests are not passes.** The Backend's 259 need an emulator, a copy of the System Backend, or a real project. The rehearsal's skipped test needs real access rules.
- **The Backend suites ran in parallel parts**, so that the computer was not overloaded; the parts together are the whole suite.
- **Not repeated:** storage tests on the emulator (199 passed), cross-backend tests (72 on SQLite and 72 on the emulator), app tests (82), browser tests (13) and the Dart analyzer (no problems). These are Task 11 results. GMP's own code has not changed since; Task 12 changed one test file and documents.
- **Not possible here:** GitHub Actions, the container build, Linux, real Firebase, hosting and a physical phone.

## 8. Risks, blockers and required approvals

| Risk or blocker | Effect | Who can act |
|---|---|---|
| All work since the first commit is only on this computer | A disk failure would lose it | Project lead: allow a commit and push, or make a separate backup |
| CI has never run | Linux problems may appear in the first run | Project lead |
| D3 to D12 are open | No real patient can receive a plan | See section 3 |
| 21 release settings are blank and no reviewer is registered | Nothing can be released | Doctor, nutrition specialist, project lead |
| Replacing one unsafe ingredient (R40) has no approved policy | GMP drops the whole meal, which is safer | Nutrition specialist, project lead |
| DMS never sends glucose events in real use | The safety hold cannot start | DMS team, after D7 |
| DMS compares measurement dates with UTC | Between 00:00 and 03:00 in Bahrain, a height or weight dated today is refused | DMS team. Found in Task 11, not changed |

**Approvals needed, in the order of section 6:** permission to push; the DMS app patch; D3; a Firebase test project; hosting; the release values; D4.

## 9. Final repository integrity check

Checked after the last code change and the test runs.

| Check | Result |
|---|---|
| GMP branch and commit | `main`, `bc35533b76ec4aa323e3814d39425c32f7e15c18`: the same as at the start |
| Staged files, stashes, local branches | 0, 0, only `main` |
| Uncommitted work | 61 modified and 47 new files. The one additional file is this report |
| The 368 files from the start | All exist. Only the 5 files named in section 2 differ |
| `git diff --check`, and spaces at line ends in the changed documents | Clean |
| Search for keys and passwords in changed and new files | None found |
| Release registries | Empty: nothing was approved or released |
| Tested copy | Same backend and engine code as the repository |
| DMS-Backend | Same commit, same status, all 735 files identical |
| Emulator started for this task | Stopped |

## 10. Statement

During Task 12 there was **no commit, no push, no deployment, no staging, no stash and no new branch**. DMS-Backend was not modified. No Firebase project was contacted, and no credentials were requested, created or used. No clinical, nutrition or product decision was made. D1, D2, all scores and the scoring rules are unchanged.
