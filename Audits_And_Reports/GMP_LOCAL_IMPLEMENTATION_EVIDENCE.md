# GMP: local implementation evidence

30 December 2026. For reviewers of the code. All data is synthetic.

**This file covers two tasks:** the 80% sprint (section S) and, below it, the earlier local score improvement task (sections 1 to 6, unchanged).

## S. The 80% sprint

### S1. A request sent twice (R25, R26, R28)

- **Cause:** GMP looked for an already stored result only at the start. When the same request arrived twice, the slower copy started before the faster one had stored its plan, and then found "its" plan replaced.
- **Fix:** before any refusal, `_already_stored` in `orchestrator.py` looks again. If this very request has a plan, the answer is that plan. Another request is still refused.
- **Evidence:** `test_a_confirmation_sent_twice_is_never_refused_because_its_twin_was_faster` and `test_a_plan_request_sent_twice_is_never_refused_because_its_twin_was_faster`. Both failed on the old code.
- **How it was found:** `test_plans_replacements_critical_readings_and_clearances_at_the_same_time` failed once on Linux. After the fix it passed there in the full run and in 4 more runs under load.

### S2. Size of a patient's record (R27, R31)

- **Cause:** every plan stays in the record for ever, at about 440 bytes each. The emulator refused a record above 1,048,576 bytes.
- **Fix:** `history_full` in `plan_store.py`. A patient's own request or replacement stops above 700,000 bytes (without the event list) with 503 and `history_full`; the log shows an error without the patient's id. Glucose events, the one regeneration, holds and clearances are not limited.
- **700,000 is a technical value**, not a clinical one. It leaves room for 2,000 events and many critical episodes.
- **Evidence:** `test_a_full_record_stops_new_plans_but_never_the_critical_path`, on SQLite and on the emulator. Four deliberate errors in the limit were all detected.

### S3. Memory of the request limiter (R36)

- **Fix:** when 10,000 entries exist, those outside their time window are removed.
- **Evidence:** `test_the_rate_limiter_forgets_users_who_stopped_sending_requests`. With the clean-up switched off, 5,000 entries remain and the test fails.

### S4. First CI run (R37)

- **Cause:** the job "Repository checks" runs `git diff --check`. It refused 6 lines of `Backend/integration/dms_patches/measurement_local_date.patch`, where a space marks an empty line.
- **Fix:** `.gitattributes` with `*.patch -whitespace`.
- **Evidence:** a push of the whole working folder was simulated in a temporary repository, from the state of `origin/main`. Exit status 2 without the file, 0 with it. The workflow also passes `actionlint` 1.7.12.
- **Also changed:** the emulator job runs `test_gmp_check_test_project.py`, whose emulator case was skipped in CI.

## 1. Files changed

| File | Change |
|---|---|
| `Backend/app/routers/gmp_meal_plans.py` | `firebase_identity` refuses account ids that GMP cannot store |
| `ML/dms_ml/meal_plan/validator.py` | Check V21 requires a complete `nutrient_effect` |
| `Backend/tests/test_gmp_meal_plans.py` | 1 new test, 6 cases |
| `Backend/tests/test_gmp_random_histories.py` | New file, 5 tests |
| `ML/tests/test_plan_corruption.py` | New file, 5 tests |
| Three files in `SUBMISSION_2026-12-29/` (matrix, traceability, test evidence) | References to this task; no score changed |
| Five new reports in `Audits_And_Reports/` | This file and the four others of this task |

No file was deleted. No dependency, lock file, workflow or clinical value changed.

## 2. Unusual account ids (R24, R28)

- **Cause:** Firebase allows any text of up to 128 characters as a custom account id. GMP's stored data accepts letters, digits and `_ . : -`, starting with a letter or digit. Such an account passed sign-in and then failed while its first record was created.
- **Fix:** the check now happens directly after sign-in, in the one function that all patient and doctor routes use. The answer is 403, not 401, because signing in again would not help. The id is not repeated in the answer.
- **Not affected:** ids made by Firebase, and all data already stored.
- **Evidence:** `test_an_account_id_that_gmp_cannot_store_is_refused_clearly_and_nothing_is_stored` checks a plan request, a read and a hold clearance for six ids. It failed on the old code.

## 3. Incomplete record of a meal change (R03)

- **Cause:** the validator compared each listed nutrient effect with its own calculation, but accepted a list with entries missing.
- **Fix:** every nutrient that is known exactly before and after the change must be listed. The generator already did this, so valid plans still pass.
- **Not affected:** foods, amounts, totals, targets and allergies were already checked.
- **Evidence:** `test_the_recorded_effect_of_a_change_is_complete`. It failed on the old code.

## 4. New tests of finished functions

| Test | What it proves | Size |
|---|---|---|
| `test_a_random_history_follows_the_documented_rules` | After every step, the plans, the history, the hold and the doctor's view match a separate model. Other patients see nothing, old plans stay readable, and a backup restores the same state | 4 histories of 40 steps. Together they must reach all 18 kinds of events, and the test fails if they do not |
| `test_no_single_changed_value_passes` | A valid plan with new, kept and changed meals is refused after one random change | 480 changes |

- **Longer searches ran once** before the tests were fixed at this size: 48 random histories, about 5,700 single changes to a plan, and about 2,500 malformed requests to all routes. They found only the two defects above.
- **Known limit:** the validator does not recalculate six descriptive fields, such as the creation time and the list of missing information. They contain no foods, amounts or nutrients.

## 5. Do the tests detect mistakes?

Ten deliberate errors were put into temporary copies, one at a time. **All ten were detected.** In the first round three were missed, because the random histories did not reach those rules. The histories were then extended until they did.

| Deliberate error | Detected by |
|---|---|
| A late reading undoes a doctor's clearance | Random histories |
| A reading from before the regeneration is counted | Random histories |
| An unclassified reading closes the episode | Random histories |
| Six technical failures allowed instead of five | Random histories |
| Readings during a hold are judged | Random histories |
| Replacement offers stay valid for longer | Random histories |
| Account id not checked, or checked only at the start (2 errors) | Account id test |
| Nutrient effect may be incomplete, or its values wrong (2 errors) | Damaged plans |

## 6. Why no points were awarded

R03, R24, R25, R27, R28 and R43 already count as 100%. The rubric gives nothing for making a finished requirement more robust.
