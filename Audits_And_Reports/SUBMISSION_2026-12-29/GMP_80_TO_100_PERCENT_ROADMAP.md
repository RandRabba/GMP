# GMP: roadmap to 80% and 100%

29 December 2026, updated 30 December 2026 (steps 1 to 3 are done). The scoring rule is in `GMP_VERIFIED_ENGINEERING_MATRIX.md`.

| | Declared | Conservative |
|---|---|---|
| Now | 70.90 of 94.5 = **75.0%** | 68.30 = **72.3%** |
| History: after step 2, before step 3 | 70.55 = 74.7% | 67.95 = 71.9% |
| History: after step 1, before step 2 | 69.35 = 73.4% | 66.75 = 70.6% |
| History: before step 1 | 68.55 = 72.5% | 65.95 = 69.8% |
| Missing to 75% (70.875 points) | **0** (0.025 above it) | 2.575 |
| Missing to 80% (75.6 points) | **4.70** | 7.30 |

The points below are upper limits. They count only after the new evidence exists. **A signed decision or a document alone earns nothing.**

## 1. Route to 75% and 80%

| Step | Requirements | Points | Total, declared | Total, conservative | Needs | Proof required |
|---|---|---|---|---|---|---|
| 1. CI on GitHub: **done** | R37 | 0.8, counted | 69.35 (73.4%) | 66.75 (70.6%) | - | Run 52766873999, commit `2c5ce69`: all 9 jobs green, 15 worksheet tests skipped. Run 52782371084, commit `5c7bdf2`: all 9 jobs green (section 3) |
| 2. Test database: **done** | R31 | 1.2, counted | 70.55 (74.7%) | 67.95 (71.9%) | - | `Backend/tests/test_gmp_firestore_real_project.py` on `gmp-verification-test`: first run 8 failed (indexes not ready), second run 15 passed, 0 skipped (`../GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 4) |
| 3. "Too many requests" message: **done** | R30 | 0.35, counted | 70.90 (**75.0%**) | 68.30 (72.3%) | - | `Backend/integration/gmp_rate_limit_live_test.dart`: the merged app (DMS commit `9140bfb`) against a local GMP server with the default limits, with synthetic data (`../GMP_UPDATED_REQUIREMENT_SCORE_LEDGER.md`, section 5). CI for this change is green (run 52808451275, commit `b48808d`) |
| 4. Decision D3 | R23 | 1.2 | 72.10 (76.3%) | 69.50 (73.5%) | Doctor, project lead | The chosen behaviour across both backends; both answers are already tested |
| 5. Staging | R33, R38 | 3.4 | 75.50 (79.9%) | 72.90 (**77.1%**) | Hosting, real sign-in, a phone | The 8 checks in `GMP_DEPLOYMENT_AND_OPERATIONAL_GAPS.md`; `Backend/integration/staging_check.py` does most of them |
| 6. Approved release values and target protocol | R04, R05, R06, R08, R11 | 4.4 (5.3) | 79.90 (**84.6%**) | 78.20 (**82.8%**) | Doctor, nutrition specialist, project lead; activity level in DMS | The cross-backend tests with the approved release |

- **Step 4 is the quickest that remains.** Its code exists and is tested, except answer (b) to D3.
- **75% (declared) is reached with step 3, by only 0.025 points:** 70.90, and 70.875 are needed. The conservative result passes 75% with step 5 or step 6.
- **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**
- **80% needs step 6, the approved values.** Steps 1 to 5 end at 79.9%.
- In step 6, R11 gives 1.2 points in the declared result and 2.1 in the conservative one. It counts only if D4 is decided and, when D4 asks for it, DMS collects the activity level.

### What each kind of work can give

Each requirement is counted once, under its main blocker. Together these are the 23.60 missing points.

| Kind of work | Requirements | Points |
|---|---|---|
| Possible now, without any permission | None | 0 |
| Permission of the project lead | None left (R37 is complete) | 0 |
| Decision of the project lead | R40, R41 | 1.5 |
| Clinical or nutrition approval, with the values or data | R01, R04, R05, R06, R08, R09, R10, R11, R15, R16, R17, R18, R21, R22, R23 | 18.7 |
| Change in DMS only | None left (R30 is complete) | 0 |
| Hosting and real services | R33, R38 | 3.4 |

R08, R09, R10 and R11 need a change in DMS as well.

### Prepared in GMP, and not switched on

| Requirement | What is ready | What switches it on |
|---|---|---|
| R08, R11 | Targets for energy, carbohydrate, protein and fat from the patient's data, tested across both backends. A blank form (`ML/data/release/gmp_target_protocol_settings_v1.json`) and a tool that checks it | Approved values in the form, then registration of the file by its SHA-256 |
| R22, R21 | Plans that use only foods confirmed for a restriction or free of an allergen | Reviewed evidence for each food in the release settings |
| R23 | Both answers to D3 | Two switches in the System Backend |
| R40 | Replacement of one ingredient under an approved rule, also for an allergen or a dietary restriction | A decision, a registered reviewer and approved rules |
| R17 | Arabic names in the plan and the meal choices | Reviewed names in the release settings |
| R10 | One regeneration, the hold and its clearance | Decision D7, and DMS sending the events |
| R41 | Storage, interface and ranking for liked and disliked foods | Decision D8, `DMS_GMP_FOOD_PREFERENCES=on`, and a screen in the app |

## 2. From 84.6% to 100% (14.6 points)

| Work | Requirements | Points | Needs |
|---|---|---|---|
| Complete plans of all lengths with approved data | R01 | 1.2 | Step 6 and enough meals |
| Medication and glucose rules | R09, R10 | 2.1 | D6, D7, and changes in DMS |
| More foods and meals, with local ones | R15, R16 | 4.2 | D5, a data supplier, a nutrition specialist |
| Plans for allergic and restricted patients | R21, R22 | 3.5 | Evidence for each food, more meals |
| Arabic names | R17 | 1.4 | A supplier and a reviewer |
| Bahrain food database | R18 | 0.7 | A written licence, then food reviews |
| Unsafe ingredient substitution | R40 | 0.8 | A decision and approved rules |
| Food preferences | R41 | 0.7 | D8, then a screen in the app |

**The largest risk is food data.** With the 39 candidate foods and 19 draft meals, at best 9 of 63 target combinations gave a plan, and only with a tolerance of 20%. If the Bahrain licence is refused, 100% is not possible unless the project lead changes that requirement.

**100% is not clinical readiness.** Real patients also need a clinical safety assessment, an independent security review, data-protection approval and a supervised pilot.

## 3. First run on GitHub Actions

**Done.** [GitHub Actions run 52766873999](https://github.com/RandRabba/GMP/actions/runs/52766873999), commit `2c5ce69`: all 9 jobs green (result reported by the project lead). **15 worksheet tests were skipped in that run**, because `openpyxl` was not installed. **The later changes are covered by a second run:** [GitHub Actions run 52782371084](https://github.com/RandRabba/GMP/actions/runs/52782371084) (CI run 4), commit `5c7bdf2`: all 9 jobs green. That commit contains them: `openpyxl` is installed for the 15 worksheet tests, the storage failure tests also cover `update`, and the access rule tests are part of CI. The number of skipped tests in that run was not read from its log.

The rest of this section is the plan of 29 December, kept as history. Its commands were not updated.

> **Warning: do not run `git add --all`.** It would stage protected files: `Doctor_Hold_Dashboard/patches/gmp_hold_dashboard_integration.patch`, `Backend/integration/dms_patches/`, `.vscode/`, `Backend/requirements.lock.txt.bak` and `Backend/pip-freeze-local.txt`. Stage files by name instead.

These commands publish the work, including the reports, to `https://github.com/RandRabba/GMP.git`. **The repository is public, so everyone can then read them.** Run the commands only after the project lead agrees.

```
git switch -c gmp-verified-engineering
git add --all
git status                      # check the list: only GMP files, no secrets
git commit -m "GMP: verified engineering work, tests, CI and submission reports"
git push -u origin gmp-verified-engineering
```

1. On GitHub, open a **pull request** from `gmp-verified-engineering` to `main`. The workflow starts on a pull request; pushing the branch alone does not start it.
2. Open **Actions**, then **GMP tests**. If GitHub asks for approval to run workflows, a repository owner gives it. No secrets need to be set.
3. Wait for the nine results:

| Job | Expected |
|---|---|
| Repository checks | No whitespace errors |
| Backend (3.12 and 3.13) | About 2,160 passed, 0 failed, about 280 skipped |
| Engine (3.12 and 3.13) | About 517 passed, 0 failed, 7 skipped |
| Firestore emulator | 193 passed, 0 skipped |
| Container image | Refuses an empty production configuration, then answers in development mode |
| Cross-backend | 72 passed, 0 skipped |
| Patient app screens | 82 passed, 0 skipped |

4. The last two jobs download `RandRabba/DMS-Backend` at a fixed commit. That repository is public today, so no token is needed. If it becomes private, these jobs fail at the checkout.
5. If a job fails, read its log and fix the cause. Do not simply run it again: the emulator job had one unexplained failure on an overloaded computer.
6. When all are green, record the address of the run and its commit in the matrix. Only then does R37 change to 100%.

Do not merge before the changes have been reviewed.
