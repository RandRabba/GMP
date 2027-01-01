# GMP: remaining blockers

31 December 2026, updated after the green CI runs (R37), the tests on a real Firestore project (R31), the merged app change (R30), the Arabic names and food preferences screen (R17, R41), and the first hosted run (R33). For the project lead, the doctor, the nutrition specialist and the DMS team.

**21.50 of 94.5 points are missing. The declared score is 73.00 (77.2%), the conservative one 70.10 (74.2%). None of them can be earned inside GMP alone.** All point values are estimates until the work is verified. Decisions are entered in `GMP_OWNER_DECISION_FORM.md`.

## 1. Clinical and data decisions

| Blocker | Requirements | Points | Who |
|---|---|---|---|
| D3: may allergies that a patient entered be used without a review? | R23 | 1.2 | Doctor, project lead |
| 21 release values, the target protocol (D4), enough meals | R01, R04, R05, R06, R08, R11 | 5.6 | Doctor, nutrition specialist; DMS for the activity level |
| Food sources (D5), allergen and restriction evidence, Bahrain licence; a release that carries the Arabic names (they are ready) | R15, R16, R17, R18, R21, R22 | 9.2 | Data supplier, nutrition specialist, project lead |
| D6 (medication) and D7 (critical glucose reading), with changes in DMS | R09, R10 | 2.1 | Doctor, DMS team |
| U-1 to U-4: may an unsafe ingredient be exchanged, and by which rules? | R40 | 0.8 | Nutrition specialist, doctor, project lead |
| A released catalogue for the food preferences (D8 is decided: yes; the screen is merged in DMS) | R41 | 0.4 | Project lead, with the release decisions |
| A released catalogue, so that the last hosted check (`isolation`) has a plan to try; then a new hosted run | R33 | 0.8 | Project lead, with the release decisions |

## 2. External work

| Blocker | Requirements | Points | Who |
|---|---|---|---|
| A hosted test version again, with real sign-in in the app, and a phone | R38 | 1.4 | Project lead |

**Partly closed on 31 December 2026:**

- **R33 (1.2 of 2 points):** a short hosted run on Render Free with synthetic accounts: 15 PASS, 0 FAIL, only `isolation` NOT RUN. Both services were deleted afterwards. It was not production, not load, not a phone and not a clinical release. Record: `GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 8; unedited report: `staging-report-20261231-004127.json`.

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
| 4. Arabic names (R17) | 0.6, counted | **71.50 (75.7%)** | **Done**; CI is green (run 52837700141, commit `0dd8111`) |
| 5. Food preferences screen merged in DMS (R41) | 0.3, counted | **71.80 (76.0%)** | **Done** as `b7ad1d5`, tested on this computer; CI against this DMS commit is green (run 52859088987, commit `e352174`, reported by the project owner) |
| 6. Hosted test on Render (R33), without a clinical release | 1.2 of 2, counted | **73.00 (77.2%)** | **Done** on 31 December 2026 (ledger, section 8). The other 0.8 points need a released catalogue |
| 7. Decision D3 (R23) | 1.2 | 74.20 (78.5%) | Answers (a) "yes" and (c) "no" implemented and integration tested; (b) needs a change in DMS; not approved |
| 8. One synthetic patient on a real phone (R38) | 1.4 | 75.60 (80.0%) | Needs hosted test services again: those of step 6 were deleted |
| 9. The 2 variety values (R05) or the 6 portion values (R04) | 0.4 or 0.8 | **76.00 (80.4%) or more** | Implemented; values blank |

- **75% was reached with step 3.** 70.875 points are required; steps 4, 5 and 6 add a margin of 2.125.
- **Steps 7 and 8 together reach exactly 80%, without a margin.** 75.6 points are required, 2.60 more than today.
- **With the conservative score, steps 1 to 9 give 73.10 points or more (77.4%).**

## 4. Firebase projects

- **`gmp-verification-test`:** only GMP's indexes and access rules were deployed there. Synthetic data only.
- **`gmp-render-test`:** used for the hosted run. The accounts and the key were deleted; some synthetic documents remain.
- **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**
