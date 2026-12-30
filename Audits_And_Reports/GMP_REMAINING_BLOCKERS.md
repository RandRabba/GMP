# GMP: remaining blockers

30 December 2026, updated after the green CI runs (R37), the tests on a real Firestore project (R31) the merged app change (R30), and the Arabic names and food preferences screen (R17, R41). For the project lead, the doctor, the nutrition specialist and the DMS team.

**23.00 of 94.5 points are missing. The declared score is 71.50 (75.7%), the conservative one 69.20 (73.2%). None of them can be earned inside GMP alone.** All point values are estimates until the work is verified. Decisions are entered in `GMP_OWNER_DECISION_FORM.md`.

## 1. Clinical and data decisions

| Blocker | Requirements | Points | Who |
|---|---|---|---|
| D3: may allergies that a patient entered be used without a review? | R23 | 1.2 | Doctor, project lead |
| 21 release values, the target protocol (D4), enough meals | R01, R04, R05, R06, R08, R11 | 5.6 | Doctor, nutrition specialist; DMS for the activity level |
| Food sources (D5), allergen and restriction evidence, Bahrain licence; a release that carries the Arabic names (they are ready) | R15, R16, R17, R18, R21, R22 | 9.2 | Data supplier, nutrition specialist, project lead |
| D6 (medication) and D7 (critical glucose reading), with changes in DMS | R09, R10 | 2.1 | Doctor, DMS team |
| U-1 to U-4: may an unsafe ingredient be exchanged, and by which rules? | R40 | 0.8 | Nutrition specialist, doctor, project lead |
| Merge of the food preferences screen in DMS, and a released catalogue (D8 is decided: yes) | R41 | 0.7, of which 0.3 with the merge | DMS team, project lead |

## 2. External work

| Blocker | Requirements | Points | Who |
|---|---|---|---|
| Hosting, address and secrets, then real sign-in and a phone | R33, R38 | 3.4 | Project lead |

**Closed on 30 December 2026:**

- **R37 (0.8 points):** GitHub Actions runs 52766873999 and 52782371084, all 9 jobs green in each.
- **R31 (1.2 points):** the first run on `gmp-verification-test` had 8 failures, because the indexes were not ready. The second had 15 passed, 0 skipped. Record: `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 4.
- **R30 (0.35 points):** the app change is merged in DMS as `9140bfb`. Proven: the merged app (DMS commit `9140bfb`) against a local GMP server with the default limits, with synthetic data. **CI for this change is green:** [GitHub Actions run 52808451275](https://github.com/RandRabba/GMP/actions/runs/52808451275) (CI run 6), commit `b48808d`: all 9 jobs, including the patient app job with this test, in 4m 27s. A physical phone and a hosted server were not tested. Record: the same file, section 5.

## 3. Safest way to 80%

| Step | Points | Declared total | Status today |
|---|---|---|---|
| 1. Green CI run (R37) | 0.8, counted | 69.35 (73.4%) | **Done** |
| 2. Test Firebase project (R31) | 1.2, counted | 70.55 (74.7%) | **Done** |
| 3. App patch in DMS (R30) | 0.35, counted | **70.90 (75.0%)** | **Done**; CI for this change is green (run 52808451275, commit `b48808d`) |
| 4. Arabic names (R17) | 0.6, counted | **71.50 (75.7%)** | **Done** on this computer; CI has not run on it yet |
| 5. Decision D3 (R23) | 1.2 | 72.70 (76.9%) | Answers (a) "yes" and (c) "no" implemented and integration tested; (b) needs a change in DMS; not approved |
| 6. Hosting for a test version (R33) | 2 | 74.70 (79.0%) | Container image built and started by CI, check prepared; never hosted |
| 7. One synthetic patient on a real phone (R38) | 1.4 | 76.10 (80.5%) | Needs step 6 |
| 8. The 2 variety values (R05) or the 6 portion values (R04) | 0.4 or 0.8 | **76.50 (81.0%) or more** | Implemented; values blank |
| 9. Merge of the food preferences screen in DMS (R41) | 0.3, if R41 then becomes 60% | **76.80 (81.3%) or more** | Built and tested on this computer; not in DMS. It can be done at any time: merged today, the total would be 71.80 (76.0%) |

- **75% was reached with step 3.** 70.875 points are required; step 4 adds a margin of 0.625.
- **Steps 5, 6 and 7 together reach 80%.** 75.6 points are required, 4.10 more than today.
- **With the conservative score, steps 1 to 8 give 74.20 points or more (78.5%).**

## 4. Firebase projects

- **`gmp-verification-test`:** only GMP's indexes and access rules were deployed there. Synthetic data only.
- **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**
