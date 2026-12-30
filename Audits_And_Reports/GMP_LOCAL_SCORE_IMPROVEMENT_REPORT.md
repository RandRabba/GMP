# GMP: local score improvement report

30 December 2026. For the project lead and the supervisor. All evidence uses synthetic data. **An engineering score is not clinical readiness.**

## 1. Result

| | Start | End | Points gained |
|---|---|---|---|
| **Declared** | 68.55 of 94.5 = 72.5% | **68.55 = 72.5%** | **0** |
| **Conservative** | 65.95 of 94.5 = 69.8% | **65.95 = 69.8%** | **0** |

**The score did not rise.** 22 requirements are still open, and each one needs something from outside GMP: a decision, food data, DMS, Firebase, hosting, GitHub or a phone. More GMP code would not complete any of them.

The work therefore tested requirements that already count as 100%. It found **two defects**, and both are fixed.

## 2. The starting score was checked

- **All 45 rows were recalculated.** The weights add up to 94.5 and did not change since the first audit.
- **R45 (patient information entry) is consistent.** It rose from 60% to 100% in Task 3 on 29 December, when the app's screen first ran against a local System Backend and a plan was created from the entered data. It is not part of the latest rise.
- **The latest rise, from 67.65 to 68.55, is only R40 (+0.6) and R41 (+0.3).**
- **No test is counted twice** in the totals of a suite. Results of different suites overlap and are never added up.

## 3. The open points

| Class | Requirements | Points left |
|---|---|---|
| Can be completed locally | None | 0 |
| Partly local; the missing part is outside GMP | R40, R41 | 1.5 |
| Clinical, owner or data approval | R01, R04, R05, R06, R08, R09, R11, R15, R16, R17, R18, R21, R22, R23 | 17.3 |
| Firebase, hosting or GitHub | R31, R33, R37 | 4.0 |
| DMS or a phone | R10, R30, R38 | 3.15 |
| **Total** | **22** | **25.95** |

**Three increases were considered and rejected**, because no new evidence supports them:

| ID | Tempting increase | Why not |
|---|---|---|
| R23 (allergies entered by the patient) | 60% to 100%, +1.2 | Both settings work, but decision D3 is open and the function is off |
| R33 (deployment) | 0% to 30%, +0.6 | The container files are prepared, but nothing was ever deployed |
| R37 (automated tests) | 60% to 100%, +0.8 | Everything passes locally, but CI has never run on GitHub |

## 4. What was improved

| Requirement | Problem found | Now |
|---|---|---|
| R24, R28 (sign-in, API) | An account whose id contains, for example, `@` or `/` got a server error (500) when it requested a plan. Ids made by Firebase itself never look like this, so only accounts with custom ids were affected | A clear refusal (403) on every patient and doctor route; nothing is stored |
| R03 (validation) | A changed meal records which nutrients rose or fell. The validator checked the listed values, but not that the list was complete | An incomplete list is refused |

Two new permanent tests came out of this:

- **Random histories (R25, R27, R43 and decision D2):** long random sequences of plan requests, glucose events, holds, clearances and replacements are compared with a separate small model of the rules.
- **Damaged plans (R03):** one value of a valid plan is changed at a time, and the plan must be refused.

Details: `GMP_LOCAL_IMPLEMENTATION_EVIDENCE.md`. Test results: `GMP_LOCAL_REGRESSION_TEST_REPORT.md`.

## 5. Risks and open questions

- **75% depends on other people.** The shortest way needs a green CI run, a patch in DMS and decision D3, all three. See `GMP_REMAINING_BLOCKERS_AND_NEXT_STEPS.md`.
- **For decision D7:** GMP accepts a glucose reading whose measurement time is in the future. Whether to refuse it changes the glucose behaviour, so it was not changed.
- **CI may still find problems** that do not appear on this computer.
- **Nothing here is approved for real patients.**

## 6. Not done, and safety check

| Rule | Result |
|---|---|
| DMS working folder | Not opened and not changed. Integration tests used a separate copy of the public repository |
| Firebase, production and test project | Not contacted; nothing deployed. Only the local emulator was used |
| Git | No commit, staging or other change; read-only listing only |
| Files | None deleted. All changes are inside GMP |
| Clinical values and rules | None invented or changed; D3 to D12 remain open |
| Existing tests | None weakened or removed |
