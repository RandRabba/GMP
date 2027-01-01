# GMP: final blockers and owner actions

31 December 2026, updated after the green CI runs (R37), the tests on a real Firestore project (R31), the merged app change (R30), the Arabic names and food preferences screen (R17, R41), and the first hosted run (R33). For the project lead. Instructions for each step are in `GMP_EXTERNAL_INTEGRATION_HANDOFF.md`.

**Score today: 77.2% declared, 74.2% conservative.** 21.50 points are missing, and all of them need something from outside GMP.

## 1. Your actions, in this order

| # | Action | Earns | Total | Handoff |
|---|---|---|---|---|
| 1 | **Done:** green CI runs (R37) | 0.8, counted | 73.4% | Section 1 |
| 2 | **Done:** tests on `gmp-verification-test` (R31), 15 passed in the second run | 1.2, counted | 74.7% | Section 4 |
| 3 | **Done:** app change merged in DMS and tested with the default limits (R30). CI for this change is green (run 52808451275, commit `b48808d`) | 0.35, counted | 75.0% | Section 2 |
| 4 | **Done:** Arabic names (R17); decisions D5-2 (names) and D8 | 0.6, counted | 75.7% | Ledger, section 6 |
| 5 | **Done:** food preferences screen (R41) merged in DMS as `b7ad1d5` and tested. CI against this DMS commit is green (run 52859088987, commit `e352174`, reported by the project owner) | 0.3, counted | 76.0% | Ledger, section 6 |
| 6 | **Done:** hosted test on Render (R33) on 31 December 2026: 15 PASS, 0 FAIL, only `isolation` NOT RUN. Rated 60%; 100% needs a released catalogue | 1.2, counted | 77.2% | Ledger, section 8 |
| 7 | Get D3 decided by the doctor and record it | 1.2 | 78.5% | Section 3 |
| 8 | Run one synthetic patient on a real phone. The test services were deleted, so they must be hosted again | 1.4 | 80.0% | Section 6 |
| 9 | Get the 2 variety values or the 6 portion values approved | 0.4 or 0.8 | 80.4% or more | `GMP_OWNER_DECISION_FORM.md` |

- **Points are earned by the evidence, not by the action.** For example, a red CI run earns nothing.
- **If D3 is answered with (b)**, DMS must build it first.
- **Actions 7 and 9 can start now**, at the same time.

## 2. Decisions that are still needed

| Decision | Who | Why it matters |
|---|---|---|
| D3 | Doctor, project lead | Needed for 80% |
| Variety and portion values | Nutrition specialist, doctor | Needed for 80% if D3 or the phone test is late |
| D9: how long are plans kept? | Project lead, data protection | Needed before old plans can be archived. Each patient can store about 1,600 plans until then |
| D7: which readings are critical? Is a future measurement time refused? | Doctor | Needed for glucose events from DMS |
| D4, D5 (food source, local dishes), D6, U-1 to U-4 | See the decision form | Needed beyond 80% |

## 3. Blockers beyond 80%

| Blocker | Requirements | Points |
|---|---|---|
| Approved foods and meals (for R17: a release that carries the names), allergen and restriction data, Bahrain licence | R15, R16, R17, R18, R21, R22 | 9.2 |
| Release values, reviewer, target protocol | R01, R04, R05, R06, R08, R11 | 5.6, of which 0.4 or 0.8 is already used in action 9 |
| Medication rule and critical readings, with work in DMS | R09, R10 | 2.1 |
| Exchange of unsafe ingredients; food preferences (a released catalogue) | R40, R41 | 1.2 |
| The last hosted check, `isolation` (a released catalogue and a new hosted run) | R33 | 0.8 |

## 4. Not claimed

A running or production host, load, real sign-in in the patient app, a physical phone, the hosted check `isolation`, and any clinical approval. The hosted test was a short run on a free host with synthetic data. **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**
