# GMP: maximum safe completion report

30 December 2026. For the project lead and the reviewers of the project. All evidence uses synthetic data.

## 1. Score

| | Start | End | Change |
|---|---|---|---|
| Declared | 68.55 of 94.5 (72.5%) | 68.55 (72.5%) | **0** |
| Conservative | 65.95 (69.8%) | 65.95 (69.8%) | **0** |

**No row gained points.** All 22 open rows were checked again. Each needs an approval, real data, a DMS change, a push or an outside service, so no safe work inside GMP can raise the score. The rows are in `GMP_REQUIREMENT_SCORE_LEDGER.md`.

## 2. What was improved

| Improvement | Requirement | Why no points |
|---|---|---|
| A food preference can no longer cost the patient one of their own meals, or cause a refusal | R41 | The app still has no screen, and D8 is open |
| The list of preferences can always be saved again | R41 | The same |
| The central decision for unsafe foods is checked by a second, separate calculation | R40 | No rule is approved |

Both defects were in work that was reported as finished earlier today. The feature is switched off, so no patient was affected.

## 3. Status

| | Implemented | Locally tested | Integration tested | Approved | Deployed |
|---|---|---|---|---|---|
| R40, exchange of unsafe foods | Yes | Yes | Yes, with invented rules | No | No |
| R41, food preferences | Partly: no app screen | Yes | GMP with DMS code, not from the app | No | No |
| GMP as a whole | 23 of 45 requirements complete | Yes, no failures | 23 of 45 | No clinical value | No |

## 4. Tests

No failure on the final code: Backend 2,208 passed, engine 610, GMP with DMS 76 on each database, hold page 13, patient app 82. Skipped tests, commands and first-run problems are in `GMP_REGRESSION_TEST_EVIDENCE.md`.

## 5. What was considered and not done

| Work | Why not |
|---|---|
| Medication and glucose rules (R09, R10) | They need decisions D6 and D7 and a DMS change |
| More meals, Arabic names, allergen or restriction data (R16, R17, R21, R22) | They would be invented, or not approved |
| An app screen for preferences (R41) | The app belongs to DMS, and D8 is open |
| Raising R23 to 100% | Both settings work, but D3 is open |

## 6. Next steps

1. **Push the work and get a green CI run** (R37, +0.8).
2. **Ask the DMS team to apply the prepared app patch** (R30, +0.35).
3. **Get decision D3** (R23, +1.2).

All three together would give 70.90 points (75.0%); 70.875 are needed. The way to 80% is in `GMP_REMAINING_BLOCKERS.md`, section 3.

## 7. Boundaries

- **DMS:** its working folder was not opened and its code was not changed. Tests used a copy of its public repository.
- **Firebase:** neither the production project nor the test project was contacted. Rules and indexes were not changed.
- **Git:** nothing was staged, committed or pushed, and the history is unchanged.
- **Clinical content:** nothing was approved or invented for real use. GMP still refuses every real plan request.

## 8. Reports of this task

| Report | Content |
|---|---|
| `GMP_INDEPENDENT_VERIFICATION_REPORT.md` | Score check, audit of R40 and R41, defects |
| `GMP_REQUIREMENT_SCORE_LEDGER.md` | All 45 requirements |
| `GMP_CHANGED_FILES_AUDIT.md` | Every changed file |
| `GMP_REGRESSION_TEST_EVIDENCE.md` | Tests and commands |
| `GMP_REMAINING_BLOCKERS.md` | What is missing, who can provide it, way to 75% and 80% |
