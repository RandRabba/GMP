# GMP: remaining blockers after the maximum completion task

30 December 2026. The codes D3 to D12 are defined in `Documentation/GMP_REMAINING_BLOCKERS.md`. `../GMP_OWNER_DECISION_FORM.md` has a line for each answer.

**25.95 of 94.5 points are missing. None of them can be earned inside GMP alone.**

## 1. Shortest way to 75%

| Step | Requirement | Points | Total | Who |
|---|---|---|---|---|
| Push the work and get a green CI run on GitHub | R37 | 0.8 | 73.4% | Project lead |
| Apply `Patient_App/patches/optional_rate_limit_429.patch` in the DMS app | R30 | 0.35 | 73.8% | DMS team |
| Decision D3: may allergies that a patient entered be used without a review? | R23 | 1.2 | **75.0%** (70.90 points; 70.875 are needed) | Doctor, project lead |

All three must succeed. The result is the declared one; the conservative one would be 72.3%.

## 2. All blockers

| Blocker | Requirements | Points | Who |
|---|---|---|---|
| Push, so that CI runs | R37 | 0.8 | Project lead |
| Patch in the DMS app | R30 | 0.35 | DMS team |
| Decision D3 | R23 | 1.2 | Doctor, project lead |
| Test Firebase project, hosting, real sign-in, a phone | R31, R33, R38 | 4.6 | Project lead |
| 21 release values, the target protocol (D4), more meals | R01, R04, R05, R06, R08, R11 | 5.6 | Doctor, nutrition specialist |
| Food sources (D5), allergen and restriction evidence, Arabic names, Bahrain licence | R15, R16, R17, R18, R21, R22 | 9.8 | Data supplier, nutrition specialist, project lead |
| Medication rule (D6) and glucose rule (D7), with changes in DMS | R09, R10 | 2.1 | Doctor, DMS team |
| Decision on unsafe ingredients (U-1 to U-4) and approved rules | R40 | 0.8 | Project lead, nutrition specialist |
| Decision D8, then a screen in the app | R41 | 0.7 | Project lead, DMS team |

## 3. Clinical approvals still required

- **D3, D4, D6 and D7**, and D10 to D12 if they are wanted.
- **The 21 release values**, among them portions, variety, and the rules for conditions and medications.
- **Every food, meal, allergen statement and dietary label.** None is approved, and no reviewer is registered.
- **Every rule for exchanging a food.** None exists.

## 4. Deferred on purpose

- **Firebase:** the project `gmp-verification-test` was not contacted. The production project was not accessed.
- **DMS:** its working folder was not opened. Still open there: the glucose event sender, "no medication", the activity level, the prepared app patch, and installing the hold page.
- **Deployment and Git:** nothing was deployed, staged, committed or pushed.
