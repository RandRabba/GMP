# GMP Task 2: cross-backend integration scenarios

Date: 2026-12-29. Synthetic data only. This report says nothing about clinical or production readiness.

## 1. Executive summary

**Verdict: PARTIAL.**

- All six scenarios (A to F) now have reproducible tests that cross the real connection between the two backends:
  44 new tests, 0 failures, with GMP plans stored in SQLite and in a local Firestore emulator.
- No GMP defect was found, so no GMP application code was changed. The work is tests, test-instance code and a guide.
- It is not PASS because some links do not exist or could not be tested here (section 15). The main ones: the System
  Backend does not send glucose events yet, the app's plan screens were not run against a live server, no production
  food data is released, and decisions D3, D4 and D6 are open.

## 2. Initial repository state

Branch `main`, HEAD = `origin/main` = `bc35533b76ec4aa323e3814d39425c32f7e15c18`. 0 staged, 34 modified and 11 untracked
files, all from earlier approved work. 333 file hashes were recorded before the first change.

## 3. Initial baseline

Reproduced on the unchanged files before starting. Same machine: Windows 11, Python 3.13.8, versions from
`Backend/constraints.txt`.

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| Backend, no emulator | 2,003 | 0 | 148 |
| Engine (ML) | 392 | 0 | 7 |
| Firestore emulator | 147 | 0 | 0 |
| DMS integration | 15 | 0 | 0 |

These rows overlap in what they cover. They must not be added together.

## 4. Architecture and boundaries exercised

```
test  --HTTP-->  DMS System Backend (real code, temporary copy)      patient and doctor API
test  ------->   GMP Backend (real app, in process)
                   |--HTTP + service assertion-->  DMS System Backend  patient bundle, doctor link check
                   |--> planning engine (real)
                   `--> SQLite, or the local Firestore emulator
```

What was replaced, and what that leaves unproven:

| Replaced | By | Why | What really ran | Not proven |
|---|---|---|---|---|
| Firebase sign-in | test tokens on both sides | no real accounts | roles, ownership, revocation re-check, single-use service assertions | real Firebase tokens |
| The System Backend's Firestore | its own in-memory test double | no real project | all its API, mapping and record code | its queries and transactions on real Firestore |
| The doctor-link query of the bundle | a direct lookup | the double lacks this query type | the link check used for the doctor functions | that query |
| Meal recognition and USDA | fixed answers behind the real clients | no network, no real photos | upload, matching, confirmation, storage | recognition quality, the live USDA service |
| Bahrain food data | an empty dataset | licence question open (D5) | USDA matching | Bahrain matching |
| Released catalogue, templates, policy | a synthetic release of the candidate data, registered only inside the test process | the production registries are empty | the real production loader, hash check and engine | any approved food, template or rule |
| The sender of glucose events | the test posts the event | the System Backend does not send it yet | GMP's receiving side, regeneration, hold | the sending side and who classifies readings |

This is backend and API testing. No phone app and no doctor page was started.

## 5. Scenario A: confirmed meals. 7 tests, passed

- A photo analysis is not a meal until the patient confirms it. After that the System Backend sends exactly the
  confirmed foods and amounts, and GMP keeps the meal in the breakfast slot, linked to the meal record.
- The stored plan equals the returned plan. Another patient, a doctor, a caregiver and an anonymous caller cannot
  confirm or read the meal, and another patient cannot open the plan.
- A meal that does not fit is changed by one recorded portion adjustment; the confirmed meal itself stays unchanged.
  A corrected meal (revision 2) replaces revision 1. A discarded meal disappears from the next plan.
- With no released production data, or with release files that are not registered, the request is refused and nothing
  is stored.
- Future or old dates, unknown meal types or components and empty meals are refused. A meal with one unmatched food is
  left out completely, never sent in part.
- Estimated portions are kept only when the policy allows it. Both settings were tested; neither is approved.

## 6. Scenario B: snacks. 5 tests, passed

- The snack slot is filled on every day, inside its targets, with snack templates only, and reads back unchanged.
- A confirmed snack is used in the snack slot and never as a main meal.
- `snack_5` is refused by both backends. A food that the System Backend knows but the catalogue does not contain is
  never planned.
- Without snack targets there is no snack; without any targets there is no plan.
- Replacing one snack changes only that snack and creates a new plan version.

## 7. Scenario C: allergic patient. 7 tests, passed (D3 open)

- A reviewed allergy reaches the engine. Every food in the resulting plan is verified free of the allergen.
- The patient's own meals are not used when they contain the allergen (walnuts) or a food whose status is unknown
  (bread). The same meals are used for a patient without the allergy.
- An allergy outside the 14 supported groups, and a dietary restriction without evidence, stop the plan.
- A refusal is stored with its reasons, and repeating the request returns the same refusal.
- An allergy entered after the plan was made stops a replacement that was offered earlier.
- **D3 open:** an allergy that no doctor reviewed is refused today. The test records this; it does not approve it.

## 8. Scenario D: patient information. 15 tests, passed, plus the app's own client

- Everything was entered through the System Backend's patient API, stored, and compared with what GMP receives.
  Missing values stay missing, and the newest measurement is used.
- 11 kinds of invalid or incomplete input are refused and leave nothing stored.
- Other roles, other accounts and invalid tokens are refused. Only the linked doctor can review.
- A change after a review needs a new review, and reviewing an outdated version is refused.
- **App client:** the app's real Dart client and patient-information screen also ran against the same live test
  instance (3 end-to-end tests, inside a run of the 63 GMP app tests). This was a widget test on a temporary copy of the
  app, not a phone.
- **D6 open:** a patient without any prescription record cannot state "no medication" and is refused today.

## 9. Scenario E: D1 boundaries. 3 tests, passed

- The linked doctor can view the active hold, view the hold history and clear the hold with a documented reference.
- An unlinked doctor, the patient, another patient and a caregiver get 403, see nothing and clear nothing.
- Seven doctor routes, including the removed assessment preview, answer 404. The patient's own assessment and plan
  still work.

## 10. Scenario F: failure handling. 7 tests, passed

| Failure | Result |
|---|---|
| Missing, invalid, expired or revoked sign-in; wrong role | 401 or 403, nothing stored |
| Missing, invalid or extra fields (also a patient id or allergies in the request) | 422, nothing stored |
| System Backend unreachable | 503; plan and hold unchanged; the same request succeeds later; the hold cannot be cleared without proof of the doctor link |
| Storage failure while saving a plan | 503 without internal details; current plan unchanged; the retry creates exactly one plan |
| Storage failure while clearing a hold | 503, the hold stays |
| Same request twice, same photo id twice, same glucose event twice | one plan, one analysis, one event |
| Four requests at the same time (same id, then different ids) | one active plan, no gaps in the versions, every "generated" answer is a stored version |
| Data about another patient returned by the source | refused, nothing stored, the other patient is not named |

## 11. Commands and results

From `Backend`, with the environment of `TESTING.md`:

```powershell
.venv\Scripts\python integration\run_dms_integration.py --dms-dir <copy>\backend --ml-dir ..\ML --out <outside the repositories> --patient-app <DMS-Backend>\patient_interface
$env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8085"    # second run: GMP plans in the emulator, without --patient-app
.venv\Scripts\python -m pytest tests
```

| Run on the final files | Passed | Failed | Skipped |
|---|---|---|---|
| Integration, plans in SQLite (15 earlier + 44 new) | 59 | 0 | 0 |
| Integration, plans in the Firestore emulator (the same 59) | 59 | 0 | 0 |
| GMP app tests with the live patient-information client | 63 | 0 | 3 |
| Backend, no emulator | 2,003 | 0 | 192 |
| Engine (ML) | 392 | 0 | 7 |

- **Repeats:** both integration runs had also passed 59 of 59 once before, before the `--patient-app` option was added.
- **Backend skips:** 192 = the 148 of the baseline + the 44 new tests. They need the emulator or the integration
  runner. The full suite was run in six parts that together contain every test file.
- **App skips:** 3 files need a GMP server. *Corrected in Task 3:* this report first said that no such server was in the
  repository. Two of the files work with the existing `Backend/demo/gmp_demo.py`; only `gmp_e2e_test.dart` had none.
- **Engine skips:** the same 7 as in the baseline.
- **Not repeated:** the 147 emulator tests. They passed on the baseline today, and no application code changed since.
- `git diff --check`: no problem.
- **The tests can fail:** in throwaway copies, three safety checks were removed one at a time. Treating "unknown
  allergen" as safe failed 2 of the 2 tests run, ignoring whose data arrived failed 1 of 1, and skipping the
  doctor-link check failed 3 of 3.

## 12. Files

| File | Change |
|---|---|
| `Backend/tests/test_gmp_cross_backend_scenarios.py` | new: the 44 tests |
| `Backend/integration/scenario_data.py` | new: synthetic patients, foods and photo colours |
| `Backend/integration/dms_test_server.py` | extended: patients without data, other roles, meal service with fake outside services |
| `Backend/integration/run_dms_integration.py` | extended: runs the new file; optional `--patient-app`; clears all pinned release settings |
| `Backend/TESTING.md` | extended: how to run the above |
| this report | new |

## 13. Defects

No GMP product defect was found. Every failure during development was a wrong assumption in a new test. Two observations:

- Asking for replacement options in a slot the plan does not have answers 200 with an empty list, while the meal-list
  route answers 422. Nothing unsafe is offered. Left as it is.
- The System Backend's in-memory test double is not written for parallel requests. The test instance now iterates over
  a copy of its entries.

## 14. Fixes

None to GMP application code.

## 15. Blocked or partial, and what is missing

| Item | Status | Missing |
|---|---|---|
| Glucose event from the System Backend to GMP | BLOCKED | the sender is not connected; needs a DMS change and your authorization |
| Plans from approved production data | BLOCKED | released catalogue, templates and policy |
| Unreviewed allergies and restrictions | PARTIAL | decision D3 |
| Targets without entry by a doctor | BLOCKED | decision D4 |
| Bahrain foods | BLOCKED | decision D5 |
| "No medication" stated by a patient | PARTIAL | decision D6 |
| App plan and replacement screens against a live server | NOT RUN | a GMP test server with the control routes those Dart tests expect |
| Doctor hold page in a browser against live servers | NOT RUN | only its API was tested here |
| Real Firebase and Firestore | NOT RUN | a non-production project |

## 16. Security and safety observations

- In every failure tested, the result was a refusal or an unchanged plan, never an unchecked plan.
- **Allergic patients may often be refused.** In the synthetic release, processed foods have an unknown status for
  allergens that are not declared. For the tree-nut patient, no breakfast template was left, and a plan was possible
  only with the patient's own confirmed single-food meals. This is safe behaviour, but it limits usefulness until
  there is evidence for more foods. Only tree nuts were examined this way.

## 17. D1 to D12

No decision was changed or assumed. D1 (b) and D2 (a) stay as approved; D3 to D12 stay open. Tests that touch an open
decision record today's behaviour and say so.

## 18. DMS-Backend integrity

Read only. The tests ran on a temporary copy whose `app` folder and test doubles are identical to the original. After
testing, HEAD is still `8dfa3099008bc999409c3e388534318bff882bbc` and all 735 tracked files match the hashes taken
before. Its 7 modified generated Flutter files were already modified.

## 19 to 21. Final Git status

- Branch `main`, HEAD `bc35533b76ec4aa323e3814d39425c32f7e15c18`, unchanged.
- Staged: 0. Modified: 36 (34 before, plus the test server and the runner). Untracked: 14 (11 before, plus the scenario
  tests, the scenario data and this report).
- Compared with the starting hashes, only `TESTING.md`, the test server and the runner differ.

## 22. Commit, push, deploy

None. No release was published, and no production system or real patient data was used.

## 23. Remaining engineering work

1. Connect the glucose event sender in the System Backend (needs authorization).
2. Provide a GMP test server for the app's plan and replacement end-to-end tests.
3. Run the doctor hold page in a browser against both backends.
4. Run Python 3.12 or Linux, and a non-production Firestore project.

**Completion percentages are unchanged.** The new evidence is relevant to the requirements matrix (for example R42,
which listed a cross-backend test with snacks as missing), but the matrix was not recalculated in this task.

## 24. Laptop and environment

The laptop was not shut down, restarted, put to sleep or logged out, and no power setting was changed. Only processes
started for these tests were stopped: two Firestore emulators and the temporary test instances.
