# GMP Task 17: preparations A1 to A4 and Firebase readiness

30 December 2026. For the project lead.

**A1 to A4 are finished and tested. The Firebase project could not be checked, because no project ID and no key are available on this computer.** Firebase was not contacted, and nothing was deployed.

**The score did not change: 71.6% declared, 69.8% conservative.** These are preparations, not evidence for a requirement.

## 1. Summary of A1 to A4

| Task | Result | Where |
|---|---|---|
| **A1** Firebase safety check | A read-only check that must succeed before the first deployment | `Backend/integration/check_test_project.py` |
| **A2** Decision form | One form for D3 to D12, the 21 and 13 blank values, unsafe ingredients and the approvals. Every answer is empty | `Audits_And_Reports/GMP_OWNER_DECISION_FORM.md` |
| **A3** Feasibility tool | Counts for how many invented patients a plan is possible with experimental values | `ML/scripts/plan_feasibility.py` |
| **A4** Review worksheet | An Excel file with 39 foods and 19 meals, and a tool that checks it. Every row is "not reviewed" | `Audits_And_Reports/GMP_FOOD_AND_MEAL_REVIEW_WORKSHEET.xlsx` |

### A1: Firebase safety check

It stops at the first problem, in this order:

1. The project ID must be written exactly, twice. `dmsa-d5604` is refused in any spelling of capitals.
2. No emulator may be configured, because it would look like an empty project.
3. The key must belong to exactly this project and lie outside every Git repository.
4. The project must have no sign-in accounts.
5. The database must exist and have no collection.

- If something cannot be read, the answer is "NOT CONFIRMED", never "empty". Keys, account names and collection names are not printed.
- **A program cannot see why a project was created.** By repeating the ID, you state that it exists only for GMP's tests.
- **The check does not block a deployment by itself.** It is now step 3 of the instructions (`Backend/TESTING.md`, section 4a), directly before the deployment. The existing protection of the production project is unchanged.

### A2: decision form

- Each line has the possible entries, who decides, and empty fields for the decision, person, date, and source or evidence.
- "Possible entries" are the limits of the software, not advice.
- It also asks you to confirm six values that were already filled in, and to settle whether foods and meals need a registered reviewer.
- A test compares the form with the real settings files. It fails if a blank value is missing or an answer is filled in.

### A3: feasibility tool

- Every value must be stated in a file marked `EXPERIMENTAL - NOT APPROVED`. Otherwise the tool refuses.
- It uses the same plan engine and the same independent validation as the service, with synthetic patients only. Its results cannot be used for a real patient.
- The result file lists every case, with the reason when no plan was possible. The same input always gives the same result.

**Example, with invented values:** plans possible, of 63 cases for each tolerance.

| Largest portion | A meal at most | Tolerance 10% | 15% | 20% |
|---|---|---|---|---|
| 1.5 times | 4 times in 7 days | 0 | 2 | 6 |
| 1.5 times | 7 times | 18 | 26 | 33 |
| 2 times | 4 times | 10 | 19 | 31 |
| 2 times | 7 times | 50 | 51 | 58 |
| 3 times | 4 times | 32 | 61 | 63 |
| 3 times | 7 times | 63 | 63 | 63 |

This agrees with the measurement of Task 16, except for one of 1,134 cases. **It counts plans. It does not say which values are suitable;** that is a nutrition decision.

### A4: review worksheet

| Sheet | Rows | Content |
|---|---|---|
| Foods | 39 | Name, source, quantity, nutrition, known allergens |
| Meals | 19 | Ingredients, quantities, nutrition, known allergens, source |
| Meal quantities | 51 | Each ingredient; 29 quantities are drafts without a source |
| Arabic names | 58 | Empty: no reviewed Arabic name exists |
| Restrictions | 39 | Empty: vegetarian, vegan, gluten-free, lactose-free |
| Allergens | 546 | Each food with each of the 14 allergen groups |
| Sources | 10 lines | To fill in: name, version, licence, supplier |

- All sheets except Sources have approval status, reviewer name, role, date, evidence and comment.
- All data come from the repository. The meal totals match the existing meal validation file.
- A missing value is shown as "not reported", never as zero. An allergen without approved evidence is "unknown", never "absent".
- The checking tool finds changed data and approvals without reviewer, role, date or evidence. It **cannot** check whether a reviewer is entitled to approve.
- Approved Arabic names and restrictions can be exported for the release form. Approved allergens, quantities, foods and meals are only counted; a developer must enter them after the review.
- **I could not look at the file in Excel,** because Excel is not installed here. Its content was checked by program. Please open it once before you send it to reviewers.

## 2. Files created and modified

**Created (9):**

- `Audits_And_Reports/GMP_OWNER_DECISION_FORM.md`
- `Audits_And_Reports/GMP_FOOD_AND_MEAL_REVIEW_WORKSHEET.xlsx`
- `Audits_And_Reports/GMP_TASK17_PREPARATIONS_REPORT.md` (this report)
- `Backend/integration/check_test_project.py`
- `Backend/tests/test_gmp_check_test_project.py`
- `ML/scripts/plan_feasibility.py`
- `ML/scripts/food_meal_worksheet.py`
- `ML/data/experiments/feasibility_example_v1.json`
- `ML/tests/test_approval_preparations.py`

**Modified (2):** `Backend/TESTING.md` (section 4a) and `ML/README.md` (new section "Prepare approvals").

No other file changed, and none is missing. No service code, engine code, policy, target, existing test or setting was changed.

## 3. Tests

Windows, in a clean copy outside the repository. The rows overlap and must not be added up. **Skipped is not passed.**

| Suite | Passed | Failed | Skipped | Before |
|---|---|---|---|---|
| Backend, Python 3.13 and 3.12 (each) | 2,185 | 0 | 281 | 2,160 passed, 280 skipped |
| Engine, Python 3.13 and 3.12 (each) | 556 | 0 | 22 | 538 passed, 7 skipped |
| A1, with a local Firestore emulator | 26 | 0 | 0 | New |
| A2 to A4, with openpyxl, Python 3.13 and 3.12 (each) | 33 | 0 | 0 | New |
| Rehearsal of the tests for the real project, on the emulator | 14 | 0 | 1 | The same |

- **New tests:** 26 for A1 and 33 for A2 to A4. No existing test was changed or removed.
- **New skips in the normal suites:** one A1 test needs the emulator, and 15 worksheet tests need `openpyxl`, which the project does not install. All of them passed in the separate runs above. They would also be skipped on GitHub.
- **Deliberate faults:** six faults were built into copies of the tools. The tests found five at once. For the sixth, one test was too weak; it was made stricter and now finds it.
- **Not run again:** Linux, cross-backend, app, browser and virtual-device tests. This task did not change the code they test. Their last results are in the Task 14 report.

Commands: `python -m pytest tests` in `Backend` and in `ML`; `python -m pytest tests/test_gmp_check_test_project.py` with `FIRESTORE_EMULATOR_HOST`; `python -m pytest tests/test_approval_preparations.py` with `openpyxl` 3.1.5.

## 4. Status of the Firebase safety check

| Run | Answer |
|---|---|
| `dmsa-d5604` and `DMSA-D5604` | REFUSED, before any contact |
| Any other ID, without a key | NOT CONFIRMED, before any contact |
| Empty database on the local emulator | REHEARSAL. This is not evidence for a real project |
| **The real test project** | **Not run: ID and key are missing** |

Rules and indexes were not deployed. R31 stays at 60%.

## 5. What is missing for Firebase

1. **The exact project ID** of an empty, non-production project with a Firestore database in native mode, named `(default)`. The ID must not start with `demo-`.
2. **The path of its service-account key**, outside the GMP and DMS folders. Never paste the content of the key anywhere.
3. **Your statement** that the project exists only for GMP's tests.
4. **Later, your permission to deploy** the test rules and indexes, and to use the Firebase login saved on this computer for that project. I have not used this login or looked at which projects it can reach.

Please do not add sign-in accounts or collections before the check. With points 1 to 3, the check is one command:

```powershell
$env:DMS_FIREBASE_CREDENTIALS = "<path of the key file>"
python integration/check_test_project.py --project <project id> --confirm-dedicated <project id>
```

## 6. Remaining blockers

| Blocker | Requirements | Who |
|---|---|---|
| All work since the first commit is only on this computer; GitHub has never run the tests | R37 | You: commit, push, pull request |
| Firebase project, key and permission to deploy | R31 | You |
| Decisions and values in the form | R01, R04 to R06, R08 to R11, R23, R40, R41 | Doctor, nutrition specialist, you |
| Review of foods and meals in the worksheet | R15 to R17, R21, R22 | Nutrition specialist, reviewer of Arabic names |
| Licence for the Bahrain food database | R18 | Data owner |
| Changes in DMS | R09, R10, R23, R30, R41 | DMS team |
| Hosting, real sign-in, a phone | R33, R38 | You, DMS team |

## 7. Git branch and HEAD

Branch `main`, HEAD `bc35533b76ec4aa323e3814d39425c32f7e15c18`, the same as before. 66 modified files as before; new files went from 64 to 73. Nothing is staged and no stash exists.

## 8. No Git write operations

Confirmed. No add, commit, push, stash, reset, clean, branch change or discarded change took place. Only reading Git commands were used.

## 9. DMS

Confirmed. `C:\Users\VICTUS\Desktop\DMS-Backend` was not opened, inspected, hashed or changed, and no DMS copy was used in this task.

## 10. No deployment

Confirmed. No application, rules or indexes were deployed. The only outside contact was the download of `openpyxl` from the Python package index into a temporary folder. The local emulator that was started for the tests is stopped.
