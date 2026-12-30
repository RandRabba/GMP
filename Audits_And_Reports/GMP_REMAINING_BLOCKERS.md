# GMP: remaining blockers

30 December 2026, after the independent verification. For the project lead, the doctor, the nutrition specialist and the DMS team.

**25.95 of 94.5 points are missing. None of them can be earned inside GMP alone.** All point values are estimates until the work is verified. Decisions are entered in `GMP_OWNER_DECISION_FORM.md`.

## 1. Clinical and data decisions

| Blocker | Requirements | Points | Who |
|---|---|---|---|
| D3: may allergies that a patient entered be used without a review? | R23 | 1.2 | Doctor, project lead |
| 21 release values, the target protocol (D4), enough meals | R01, R04, R05, R06, R08, R11 | 5.6 | Doctor, nutrition specialist; DMS for the activity level |
| Food sources (D5), allergen and restriction evidence, Arabic names, Bahrain licence | R15, R16, R17, R18, R21, R22 | 9.8 | Data supplier, nutrition specialist, project lead |
| D6 (medication) and D7 (critical glucose reading), with changes in DMS | R09, R10 | 2.1 | Doctor, DMS team |
| U-1 to U-4: may an unsafe ingredient be exchanged, and by which rules? | R40 | 0.8 | Nutrition specialist, doctor, project lead |
| D8: are food preferences part of this version? Then a screen in the app | R41 | 0.7 | Project lead, DMS team |

## 2. External work

| Blocker | Requirements | Points | Who |
|---|---|---|---|
| Push the work and get a green CI run | R37 | 0.8 | Project lead |
| Apply `Patient_App/patches/optional_rate_limit_429.patch` in the DMS app | R30 | 0.35 | DMS team |
| A non-production Firebase project | R31 | 1.2 | Project lead |
| Hosting, address and secrets, then real sign-in and a phone | R33, R38 | 3.4 | Project lead |

## 3. Safest way to 75%, then 80%

| Step | Points | Declared total | Status today |
|---|---|---|---|
| 1. Green CI run (R37) | 0.8 | 69.35 (73.4%) | Implemented and locally tested; never run on GitHub |
| 2. App patch in DMS (R30) | 0.35 | 69.70 (73.8%) | Patch tested locally; not applied |
| 3. Decision D3 (R23) | 1.2 | **70.90 (75.0%)** | Both answers implemented and integration tested; not approved |
| 4. Test Firebase project (R31) | 1.2 | 72.10 (76.3%) | Tests prepared; emulator only |
| 5. Hosting for a test version (R33) | 2 | 74.10 (78.4%) | Container files and check prepared; never built or hosted |
| 6. One synthetic patient on a real phone (R38) | 1.4 | 75.50 (79.9%) | Needs step 5 |
| 7. The 2 variety values (R05) or the 6 portion values (R04) | 0.4 or 0.8 | **75.90 (80.3%) or more** | Implemented; values blank |

- **75% needs steps 1 to 3, all of them.** 70.875 points are required, so nothing is left over.
- **80% needs all seven.** 75.6 points are required.
- **With the conservative score, the same seven steps give 73.30 points or more (77.6%).**

## 4. Not touched in this task

The DMS folder, both Firebase projects, and Git history. Nothing was deployed.
