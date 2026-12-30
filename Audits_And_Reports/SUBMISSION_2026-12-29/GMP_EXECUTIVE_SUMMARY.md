# GMP: executive summary

29 December 2026. GMP (Generate My Plan) creates personal meal plans of 7, 14, 30 or 90 days for people with diabetes. It is the meal-plan part of the DMS graduation project and runs as its own backend.

## Verdict: BELOW 75%. The rest needs decisions, data, hosting or permissions

- **Verified engineering completion: 72.5%** (68.55 of 94.5 weighted points, 45 requirements).
- **Conservative result: 69.8%** (65.95 points). It leaves out five judgements: backup, monitoring, nutrition targets, unsafe ingredients and preferences.
- **75% needs 2.325 more points, and 80% needs 7.05.** All of them need something outside GMP's code: a push to GitHub, decisions, approved data, hosting, or changes in DMS.
- **No real patient can receive a plan today.** No food, meal, target protocol or policy is approved, so GMP refuses every real request. This is intended.
- **GMP is not deployed and not clinically approved.** The percentage measures engineering only.

## What GMP does today, with synthetic data

- A patient requests a plan. GMP fetches their data from the DMS System Backend, generates the plan, validates it independently, and stores it.
- Targets for energy, carbohydrate, protein and fat can be calculated from age, sex, height and weight, with an invented protocol. Until a real one is approved, a doctor enters the targets.
- The patient can replace one meal. The new plan is checked again before it appears.
- Known allergens are excluded, and unknown allergen information is never treated as safe.
- The first critical glucose reading creates exactly one new plan. If readings stay critical, new plans stop until the patient's linked doctor clears the hold.
- The doctor can do only three things in GMP: see the hold, see its history, and clear it.

## Status by level of proof

| Level | Share of the weighted requirements | What it covers |
|---|---|---|
| **Implemented** | 76.2% fully (33 of 45); 11 more partly, 1 not | Partly: medications, glucose rules, foods, meals, Arabic names, Bahrain database, preferences. Deployment has only its preparation |
| **Locally verified** | 76.2% (33 of 45) | Automated tests pass on Python 3.12 and 3.13 |
| **Integration verified** | 50.8% (23 of 45) | GMP with the actual System Backend code on one computer, with test sign-in; the app on an Android virtual device |
| **Browser verified** | No requirement of its own | The doctor's hold page: 13 tests in Microsoft Edge. The page is not yet installed in DMS |
| **Deployment verified** | 0% | Nothing is hosted. The container has not been built; its contents were tested on Linux |
| **Clinically approved** | None | No rule, food, meal, protocol or threshold is approved |

## What the last tasks changed

**Latest task, maximum completion (+0.9 points).** Two functions that wait for a decision are now built and tested with invented rules. Both stay off:

- **One unsafe food can be exchanged** instead of dropping the whole meal, only under a rule that names the reason (R40).
- **Liked and disliked foods** change the order of the meals and never a safety rule (R41). The app has no screen for them.
- **Two defects of the doctor's hold page were fixed.** An outage of DMS was shown as "no account id", and a failed clearance erased the reference that the doctor had typed.

Details: `../MAXIMUM_COMPLETION_2026-12-30/GMP_MAXIMUM_COMPLETION_REPORT.md`.

**Task 14 (+0 points).** It prepared the steps that need somebody outside GMP, and fixed two weaknesses in GMP itself:

- **GMP runs on Linux.** For the first time, the exact contents of the container were started there, and all Backend and engine tests passed. The container itself is still not built.
- **One command checks the first hosted environment,** including real sign-in and the separation of patients. It was rehearsed with both backends on one computer.
- **A weight entered just after midnight no longer blocks a plan.** GMP treated it as a date in the future. DMS refuses such a value too; a tested patch for DMS is ready.
- **Restriction labels and Arabic names now need a source and a licence,** and a label that contradicts the allergen data is refused.

No score was raised, because nothing was hosted and no real service was used.

**Task 13 (+0 points).** It searched for hidden defects in the running service and fixed ten. The most important ones:

- **An outage at Google no longer signs patients out.** Before, they were told that their session had expired, and the monitor noticed nothing.
- **Production cannot start with storage pointing to a test emulator,** or with a wrong key file.
- **Oversized or malformed requests are refused cleanly.** Before, some caused an internal error, and a request without sign-in could be of any size.

No score was raised, because these requirements already had 100%.

**Task 11 (+0 points).** It prepared GMP for a real Firebase project (R31):

- **Tests for a real project now exist.** Before, every storage test refused to run anywhere but on the local emulator.
- **Long plans are stored faster over a network:** 2.4 instead of 11.3 seconds for 90 days, with a simulated delay of 0.1 seconds per operation.
- **The log now names the cause** when Firestore refuses a request, for example a missing index. Before, it showed only error 503.

No score was raised, because no real project exists yet.

**Task 10 (+0 points).** It checked how GMP reads and uses approved values, and fixed what was wrong:

- **Wrong values are refused at once, by name.** Before, some were accepted or silently converted, and failed only when a patient asked for a plan.
- **The approval of a target protocol now covers its exact content,** not only its name and version.
- **A protocol without usable targets gives a clear refusal** and is counted, instead of causing an error.

No score was raised, because the real approved values are still missing.

**Task 9 (+0.9 points).** Two missing parts of GMP were built, so that decision D4 can be used as soon as it is made:

- **Protein and fat targets.** Before, a protocol could set only energy and carbohydrate.
- **A form and a tool for the approved values.** They refuse every value that is missing, wrong or contradictory. The form in the repository is blank.

**Task 8 (+0 points).** Seven new test cases ran GMP with the actual System Backend code and found no defect:

- Targets calculated from the patient's own data, including after a changed weight and in a meal replacement.
- Complete plans for 14, 30 and 90 days.
- A plan for a vegetarian patient that uses only foods confirmed as suitable.

They use invented protocols and food data, so **no score was raised**.

**Task 7 (+2.3 points):**

- **The whole app runs on an Android virtual device** against both backends: sign-in, plan, replacement, patient information, Arabic, a failure, and a hold.
- **Alerts are now sent, not only printed.** A drill stopped the connection to the System Backend, and the alert arrived.
- **Backups can run on a schedule**, and a drill restored everything after a total loss, including a patient's hold.
- **Food records in the format of the Bahrain database** become a validated plan. The actual database is not used, because there is no licence.
- Accepting allergies without a doctor's review is now tested across both backends. It stays switched off until decision D3.

**Task 6 (score unchanged):** eight defects in backups, storage failures and the start of the service were fixed. They are listed in `GMP_TEST_EVIDENCE.md`, section 3.

Two of the four increases (0.8 points, backup and alerts) are judgements: their platform part does not exist yet. The conservative result leaves them out, and the increase of Task 9 as well.

## What is needed next

| Step | Points | Total after it | Who |
|---|---|---|---|
| 1. Allow the push, so that CI runs | 0.8 | 73.4% | Project lead |
| 2. Apply the "too many requests" patch in the DMS app | 0.35 | 73.8% | Project lead, DMS team |
| 3. Decision D3 on allergies entered by patients | up to 1.2 | **75.0%** | Doctor, project lead |
| 4. A non-production Firebase project, for the storage tests | up to 1.2 | 76.3% | Project lead |
| 5. Hosting, real sign-in and a phone | up to 3.4 | 79.9% | Project lead |
| 6. Approved release values and target protocol | up to 4.4 | **84.6%** | Doctor, nutrition specialist, project lead; activity level in DMS |

The order can change. Each step still has to be tested before its points count. Even 100% would not mean that GMP is clinically safe or approved.

## The other documents

| Document | Content |
|---|---|
| `GMP_VERIFIED_ENGINEERING_MATRIX.md` | Score, points and gap of each requirement; dependency graph |
| `GMP_REQUIREMENTS_TRACEABILITY.md` | Code, tests and evidence of each requirement |
| `GMP_TEST_EVIDENCE.md` | Test results, defects before and after, how to repeat the tests |
| `GMP_SECURITY_AND_SAFETY_REVIEW.md` | Protections, proof and known gaps |
| `GMP_DEPLOYMENT_AND_OPERATIONAL_GAPS.md` | What is ready and what a real platform still needs |
| `GMP_REMAINING_DECISIONS.md` | Every open decision |
| `GMP_80_TO_100_PERCENT_ROADMAP.md` | The route, with the first CI run step by step |

**Older reports contain other percentages.** 60.9% used 38 requirements. 47.2% used a formula that includes clinical approval. 64.3%, 67.2%, 68.2%, 70.6% and 71.6% use the current rubric at different times on 29 December. Only 72.5% is current.
