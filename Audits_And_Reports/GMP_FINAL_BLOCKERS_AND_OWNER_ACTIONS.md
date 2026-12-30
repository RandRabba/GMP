# GMP: final blockers and owner actions

30 December 2026, updated after the green CI runs (R37), the tests on a real Firestore project (R31) the merged app change (R30), and the Arabic names and food preferences screen (R17, R41). For the project lead. Instructions for each step are in `GMP_EXTERNAL_INTEGRATION_HANDOFF.md`.

**Score today: 76.0% declared, 73.5% conservative.** 22.70 points are missing, and all of them need something from outside GMP.

## 1. Your actions, in this order

| # | Action | Earns | Total | Handoff |
|---|---|---|---|---|
| 1 | **Done:** green CI runs (R37) | 0.8, counted | 73.4% | Section 1 |
| 2 | **Done:** tests on `gmp-verification-test` (R31), 15 passed in the second run | 1.2, counted | 74.7% | Section 4 |
| 3 | **Done:** app change merged in DMS and tested with the default limits (R30). CI for this change is green (run 52808451275, commit `b48808d`) | 0.35, counted | 75.0% | Section 2 |
| 4 | **Done:** Arabic names (R17); decisions D5-2 (names) and D8 | 0.6, counted | 75.7% | Ledger, section 6 |
| 5 | **Done:** food preferences screen (R41) merged in DMS as `b7ad1d5` and tested. CI against this commit has not run yet: push the change and check that all 9 jobs are green | 0.3, counted | 76.0% | Ledger, section 6 |
| 6 | Get D3 decided by the doctor and record it | 1.2 | 77.2% | Section 3 |
| 7 | Do the hosted test on Render by hand: `GMP_RENDER_TEST_GUIDE.md`. Without a clinical release R33 can reach 60% (rule in the ledger, section 7) | 1.2 | 78.5% | Section 5 |
| 8 | Run one synthetic patient on a real phone | 1.4 | 80.0% | Section 6 |
| 9 | Get the 2 variety values or the 6 portion values approved | 0.4 or 0.8 | 80.4% or more | `GMP_OWNER_DECISION_FORM.md` |

- **Points are earned by the evidence, not by the action.** For example, a red CI run earns nothing.
- **If D3 is answered with (b)**, DMS must build it first.
- **Actions 6, 7 and 9 can start now**, at the same time.

## 2. Decisions that are still needed

| Decision | Who | Why it matters |
|---|---|---|
| D3 | Doctor, project lead | Needed for 80% |
| Variety and portion values | Nutrition specialist, doctor | Needed for 80% if D3, hosting or the phone test is late |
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

## 4. Not claimed

Hosting, real sign-in, a physical phone, and any clinical approval. **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**
