# GMP Task 16: 48-hour master completion plan

30 December 2026. For the project lead. Audit and plan only: no code, test, setting or other document was changed.

## Summary

**100% within 48 hours is not realistic.** None of the 22 open requirements can be finished by engineering alone. Each needs a permission, a decision, approved data, a change in DMS or a hosted service.

| | Declared | Conservative |
|---|---|---|
| Verified now | 67.65 of 94.5 = **71.6%** | 65.95 of 94.5 = **69.8%** |
| Realistic in 48 hours, if you act on day 1 (milestones 1 to 4) | **75.3%** | 73.5% |
| The same, with GMP and DMS hosted (milestone 5) | 78.9% | 77.1% |
| The same, with approved values from a doctor and a nutrition specialist (milestone 6) | **83.6%** | 82.8% |
| Highest possible in 48 hours, if every person answers at once | 89.3% | 88.5% |

- **The remaining gap is mostly outside engineering.** Four requirements worth 7.0 points (R15, R16, R18, R21) need more reviewed foods and meals, product labels and a licence. While they are open, the score cannot pass 92.6%.
- **The most valuable single step is the approval of the blank values:** 4.4 points. It needs a doctor and a nutrition specialist, so they should be contacted first.
- **The fastest points are the permission to push and the Firebase test project:** 2.0 points.

### New findings

1. **Two undecided values decide whether plans are possible at all.** With the 39 candidate foods and 19 draft meals, a 7-day plan was possible in 0 to 63 of 63 cases (section 8). The largest portion (P02) and how often a meal may repeat (P08) made the difference. If both are strict, approved values alone will not produce plans, and the 4.4 points are at risk.
2. **80% also needs part of D6.** The medication rule is one of the 21 blank release values, so nothing can be released before it is decided.
3. **The documents and the code disagree about the reviewer.** `GMP_REMAINING_DECISIONS.md` says that no food or meal can be released without a registered reviewer. The release tool asks only for a named person who releases; it requires a registered reviewer only for substitution rules. You decide which one is right.
4. **A hosted test cannot show a plan yet.** The hosted service contains no released foods, so a test patient would only get a refusal. R38 needs an approved release, or your permission for a separate test version with synthetic data.
5. **The Firebase instructions deploy rules before the project is checked for data.** The test checks this, but it runs afterwards. A read-only check should come first.

## 1. Status of all 45 requirements

**Audit result:** 45 rows, weights 94.5, all row totals correct. All 82 files and 138 tests named in the traceability document exist. **No score changes.**

Rule, unchanged: 100% = proven across the actual components; 60% = built and tested with synthetic data; 30% = an essential part is missing; 0% = absent.

### Complete: 23 requirements, 48 points

| ID | Requirement | Weight |
|---|---|---|
| R02 | Refuse other plan lengths | 0.5 |
| R03 | Independent validation of every plan | 3 |
| R07 | Patient data from the System Backend | 3 |
| R12 | Plans respect the targets | 3 |
| R13 | Missing values never become zero | 3 |
| R14 | Measured, calculated and estimated values stay labelled | 1 |
| R19 | A known allergen is never offered | 3 |
| R20 | Unknown allergen information is never "safe" | 3 |
| R24 | Patient isolation and sign-in | 3 |
| R25 | Replace exactly one meal | 3 |
| R26 | Requests at the same time: one winner | 2 |
| R27 | Plan history | 2 |
| R28 | GMP API | 3 |
| R29 | App shows plans and replacement | 3 |
| R32 | Backup and restore (conservative: 60%) | 1 |
| R34 | Logging and monitoring (conservative: 60%) | 1 |
| R35 | Configuration checks | 0.5 |
| R36 | Rate limiting | 1 |
| R39 | Keep the patient's own meals | 2 |
| R42 | Meal slots per patient | 1 |
| R43 | Visible only after validation | 3 |
| R44 | Real food references only | 1 |
| R45 | Patient information entry | 2 |

These are proven on this computer with test sign-in and synthetic patients. The conservative count gives R32 and R34 60%, because no platform backup and no alert service exist.

### Open: 22 requirements, 19.65 of 46.5 points earned

| ID | Requirement | Weight | Score | Points to gain |
|---|---|---|---|---|
| R01 | Plans of 7, 14, 30 and 90 days for real patients | 3 | 60% | 1.2 |
| R04 | Personal portions | 2 | 60% | 0.8 |
| R05 | Meal variety | 1 | 60% | 0.4 |
| R06 | Real patients without an approval step | 3 | 60% | 1.2 |
| R08 | Use age, sex, height, weight, BMI | 2 | 60% | 0.8 |
| R09 | Use medications | 1 | 30% | 0.7 |
| R10 | Use glucose readings | 2 | 30% | 1.4 |
| R11 | Targets without a doctor (conservative: 30%) | 3 | 60% | 1.2 |
| R15 | Adequate food database | 3 | 30% | 2.1 |
| R16 | Enough meals | 3 | 30% | 2.1 |
| R17 | Arabic and English names | 2 | 30% | 1.4 |
| R18 | Bahrain food database | 1 | 30% | 0.7 |
| R21 | Plans for allergic patients | 3 | 30% | 2.1 |
| R22 | Plans for restricted patients | 2 | 30% | 1.4 |
| R23 | Patient-entered allergies without review | 3 | 60% | 1.2 |
| R30 | "Too many requests" in the app | 0.5 | 30% | 0.35 |
| R31 | Firestore storage | 3 | 60% | 1.2 |
| R33 | Deployment | 2 | 0% | 2.0 |
| R37 | Automated tests | 2 | 60% | 0.8 |
| R38 | End to end with real services | 2 | 30% | 1.4 |
| R40 | Replace an unsafe ingredient | 2 | 30% | 1.4 |
| R41 | Food preferences | 1 | 0% | 1.0 |
| | **Total** | | | **26.85** |

## 2. Decisions D3 to D12

Codes as in `Documentation/GMP_REMAINING_BLOCKERS.md`. **All ten are open. This report recommends no answer.** "Specialist" is a doctor or nutrition specialist.

| Code | In simple words | Options | Technical effect | Approval needed from | Possible without approval |
|---|---|---|---|---|---|
| **D3** | May GMP use allergies and restrictions that a patient typed in and no doctor checked? | (a) Yes. (b) Only "I have none". (c) No | (a) Two switches in DMS. (b) A code change in DMS. (c) Nothing changes; these patients get no plan | **Doctor** and project lead | Nothing left; (a) and (c) are tested |
| **D4** | How does GMP calculate a patient's energy, carbohydrate, protein and fat? | 13 blank fields. The main choice: one activity factor for everyone, or each patient's level | One factor: no DMS change. Each patient's level: a new DMS field and screen | **Specialist** and project lead | Nothing left; the form and tool are ready |
| **D5** | Which food data may be used, and who supplies Arabic names and local dishes? | (a) Bahrain database, with a licence. (b) USDA only at first. (c) Another licensed source | (b) uses the 39 foods that are ready. (a) and (c) need a licence and food reviews | Project lead, **nutrition specialist**, data owner | A worksheet for names and reviews |
| **D6** | What do medications do to a plan? | (a) Only allow or block. (b) Rules of a clinician | (a) Two release values. (b) New rules and code. Both need a DMS field for "takes none" | **Doctor** | Nothing before the choice |
| **D7** | Which glucose reading is critical, and do readings change meals? | Limits: none are proposed. Meals: (a) no change, (b) a doctor's rule | DMS must classify and send readings. (a) contradicts the project text of 27 December | **Doctor** | Nothing left; GMP's side is tested |
| **D8** | Are likes and dislikes part of this version? | (a) Yes. (b) Later | (a) A DMS field, an app screen and a planning rule. (b) R41 stays at 0% | Project lead | Nothing before the choice |
| **D9** | How long are plans kept, and is there a PDF? | (a) Adapt the rule of 20 November. (b) Cancel it | (a) A deletion job, a notice and a PDF | Project lead, data-protection owner | Not scored |
| **D10** | Does GMP measure results such as HbA1c? | (a) Cancelled. (b) Later. (c) Now | (c) is large work with new data | Project lead, **doctor** | Not scored |
| **D11** | Who chooses the plan length? | (a) The patient. (b) GMP recommends | (a) is today's behaviour. (b) needs a rule | Project lead, **doctor** for a rule | Not scored |
| **D12** | May breakfast, lunch or dinner be left out? | Keep all three required, or allow leaving one out | The second needs a DMS change | **Specialist** and project lead | GMP's side works; R42 is complete |

**One more decision has no code: unsafe ingredients (R40).** May GMP exchange one ingredient under an approved rule, for example for an allergy? Today it drops the whole meal. Project lead and nutrition specialist decide.

**Answers that leave points open.** R23 asks for allergies "usable without review", so only D3 (a) meets the text fully. D8 (b) leaves R41 at 0%. **A safety decision should not be made for the score.** If you choose another answer, decide separately how the requirement should read; I will not change the rubric.

## 3. The 22 open requirements in detail

**Times:** "Claude" is my own working time, including test runs. Times for people are rough estimates and exclude waiting for an answer. "Beyond 48 h" means that I see no realistic way within this plan.

### What exists and what is missing

| ID | Works today | Exactly missing |
|---|---|---|
| R37 | All suites pass on this computer; the workflow is checked | A green run on GitHub |
| R31 | All storage tests pass on the emulator; 15 tests for a real project are ready | A real test project with 15 passed, 0 skipped |
| R23 | Both answers are tested across both backends | D3, and its switch in DMS |
| R30 | A tested patch is ready | The patch in the DMS app |
| R33 | Container files, start check, 16 hosting checks | A built image, a host, an address, secrets |
| R38 | Both backends and the app on a virtual device, with test sign-in | Real sign-in, hosted services, a phone |
| R04 | Portions are calculated within limits | 6 approved values |
| R05 | The repetition rule works | 2 approved values |
| R06 | A tool builds the release and checks it | 21 blank values, a named person, a registered release |
| R08, R11 | Targets are calculated from patient data | An approved protocol: 13 blank fields |
| R01 | All four lengths work with synthetic values | R06, and enough meals for the approved rules |
| R17 | Names are shown in the app; each needs a source | Arabic names for 39 foods and 19 meals |
| R22 | Only confirmed foods are used | Restriction data for the foods, with sources |
| R21 | Only foods proven free of the allergen are used | Evidence per food, mostly labels, and more meals |
| R15 | 39 candidate foods, checked against the source | D5, local foods, approval |
| R16 | 19 draft meals, 29 of their amounts are drafts | Many more meals; confirmed amounts |
| R18 | Reader, review and publication steps | A written licence and the data |
| R09 | Medications are read; a plan can be blocked | D6, and "takes none" in DMS |
| R10 | One new plan, then the hold | D7, and DMS sending the readings |
| R40 | An unsuitable ingredient is exchanged under a rule | A policy, the unsafe case, approved rules, a registered reviewer |
| R41 | Nothing | D8, then work in GMP, DMS and the app |

### How to close them

| ID | Action | Time | Depends on | Test that must pass | Points |
|---|---|---|---|---|---|
| R37 | Commit, push a branch, open a pull request | You: 15 min. Claude: 30 min, plus fixes. GitHub: up to 40 min per run | Your permission | All 9 results green | 0.8 |
| R31 | Create the project; then check, deploy rules and indexes, test | You: 20 min. Claude: 30 min, plus the time Google needs for the indexes | Project ID, key, login | `test_gmp_firestore_real_project.py`: 15 passed, 0 skipped | 1.2 |
| R23 | Decide D3, set the switches | Doctor: 30 min. DMS team: 30 min | Doctor, DMS team | `test_c1`, `test_c1b` for the chosen answer | 1.2 |
| R30 | Apply `optional_rate_limit_429.patch` | DMS team: 1 h | DMS team | `gmp_rate_limit_test.dart` and the app's other tests in DMS | 0.35 |
| R33 | Choose a host, deploy a test service | You: 1 to 2 h. Claude: 1 to 2 h | R37 (built image), R31 (database), permission to deploy | `staging_check.py` without a failure | 2.0 |
| R38 | Host DMS for testing, connect the app, test on a phone | DMS team: half a day or more. Claude: 1 h. Phone test: 1 h | R33, a hosted DMS, test accounts, finding 4 | `staging_check.py`: 16 passed; a written phone test | 1.4 |
| R04, R05, R06 | Fill in and approve 21 values | Specialists and you: 2 to 4 h. Claude: 1 h | D6 for the medication values | Release builds; cross-backend tests with it | 2.4 |
| R08, R11 | Fill in and approve the protocol | Specialist: 1 to 3 h. Claude: 30 min | D4, R06 | `test_h1`, `test_h2`, `test_h3`, `test_h6` with it | 2.0 (2.9) |
| R01 | Create all four lengths with the approved release | Claude: 30 min | R04 to R06, R08, R11 | `test_h4` with it | 1.2 |
| R17 | Supply and check 58 names | Bilingual reviewer: 2 to 3 h. Claude: 20 min | D5, R06 | Released-names tests; app screens | 1.4 |
| R22 | State the 4 restrictions per food, with sources | Nutrition specialist: 3 to 5 h. Claude: 20 min | D5, R06 | `test_h5` with real data | 1.4 |
| R40 | Decide the policy, build the unsafe case, approve rules | Specialist: 1 to 2 h. Claude: 1 to 2 h | Policy, registered reviewer, evidence for the new ingredient | `test_a8`, and new tests for the unsafe case | 1.4 |
| R09 | Decide D6, add "takes none" | Doctor: 30 min. DMS team: about 1 day | D6, DMS | `test_d5`, and a new one for "takes none" | 0.7 |
| R10 | Decide D7, connect the readings | Doctor: 1 h or more. DMS team: 1 to 2 days | D7, DMS | A reading in the app reaches GMP once; `test_g4` | 1.4 |
| R41 | Decide D8, then build | Claude: 1 to 2 h for GMP. DMS team: 1 to 2 days | D8, DMS | New tests across both backends and the app | 1.0 |
| R21 | Approve evidence, collect labels, add meals | Beyond 48 h | Doctor, labels, R16 | Allergic patients get plans with real data | 2.1 |
| R15, R16 | Add and review foods and meals | Beyond 48 h | D5, nutrition specialist | Enough plans for all lengths and restrictions | 4.2 |
| R18 | Ask for the licence, import, review | Beyond 48 h | The owner of the database | Import with the real file | 0.7 |

## 4. Work by type

| Type | Work | Points |
|---|---|---|
| **A. Possible in GMP now** | Five preparations, below | **0** |
| **B. Your approval** | Push (R37), Firebase project (R31), D8 (R41), unsafe-ingredient policy (R40) | See section 3 |
| **C. DMS or another party** | R23 switch, R30 patch, R09, R10, R41, hosting of DMS (R38), Bahrain licence (R18) | See section 3 |
| **D. Firebase, GitHub, hosting** | R31, R33, R37, R38 | 5.4 |
| **E. Clinical or nutrition approval** | R01, R04, R05, R06, R08, R09, R10, R11, R15, R16, R17, R21, R22, R23, R40 | 19.4 |
| **F. Finished in GMP, evidence missing** | R37 (run on GitHub), R31 (real project), R30 (patch applied), R23 (decision and switch) | 3.55 |

The types overlap, so their points must not be added up.

**Type A: useful now, but worth no points themselves**

| # | Preparation | Why it saves time | Claude |
|---|---|---|---|
| A1 | A read-only check that a Firebase project is empty, before anything is deployed | Closes finding 5 | 20 min |
| A2 | One decision form: D3 to D12, the 21 and 13 values, the unsafe-ingredient policy | The present form uses older codes and does not contain D3 | 20 min |
| A3 | A command that shows how many cases get a plan with the values on the form | Specialists see the effect of P02 and P08 before they sign | 30 min |
| A4 | One worksheet for 39 foods and 19 meals (Arabic name, restrictions, amounts, source), and an import into the release form | Avoids errors from copying by hand | 40 min |
| A5 | A test-only version with synthetic foods for the hosted test, refused in production | Closes finding 4, if you allow it | 1 h |

Also: update old test counts in the roadmap, and correct the reviewer sentence after your answer to finding 3 (10 min).

## 5. Ten tasks with the highest effect

Only tasks that could still finish within 48 hours, by points. Section 7 gives the order of work.

| # | Task | Requirements | Points | Main obstacle |
|---|---|---|---|---|
| 1 | Approve the release values and the target protocol | R04, R05, R06, R08, R11 | 4.4 (5.3) | Specialists; D4 and D6 |
| 2 | Host GMP for testing | R33 | 2.0 | Platform; permission to deploy |
| 3 | Real sign-in and a phone | R38 | 1.4 | A hosted DMS |
| 4 | Arabic names | R17 | 1.4 | A supplier, and task 1 |
| 5 | Restriction data | R22 | 1.4 | A nutrition specialist, and task 1 |
| 6 | Unsafe ingredients | R40 | 1.4 | A policy, and task 1 |
| 7 | Firebase test project | R31 | 1.2 | Project and key |
| 8 | D3 | R23 | 1.2 | Doctor; DMS switch |
| 9 | All plan lengths with the approved release | R01 | 1.2 | Task 1; P02 and P08 |
| 10 | Push and green CI | R37 | 0.8 | Your permission |

Tasks 1 to 10 are 16.4 points. With R30 (0.35) the total would be 84.4 of 94.5 = 89.3%. This assumes that every person answers at once and nothing fails.

## 6. Tasks that can run in parallel

| Track | Who | Work | Waits for |
|---|---|---|---|
| 1. GitHub | You, Claude | Push, CI, fixes | Permission |
| 2. Firebase | You, Claude | Project, check, rules, tests | Project and key |
| 3. Specialists | Doctor, nutrition specialist | D3, D4, D6, D7, values | A2; better with A3 |
| 4. Food data | Bilingual reviewer, nutrition specialist | Names, restrictions, amounts | A4, D5 |
| 5. DMS | DMS team | R30 patch, D3 switch, test hosting | Hosting: a platform |
| 6. Preparation | Claude | A1 to A5 | Your approval of this plan |

**These cannot be parallel:** R33 after R37 and R31; R38 after R33 and a hosted DMS; R01, R17, R22 and R40 after R06.

## 7. 48-hour schedule

Hour 0 is your approval. Every row counts only when its proof exists.

### Day 1

| Hours | Work | Who | Depends on | Accepted when | Points |
|---|---|---|---|---|---|
| 0 to 1 | Contact doctor, nutrition specialist, DMS team and name reviewer; answer section 9 | You | - | Names and times are fixed | 0 |
| 0 to 2 | A1, A2, A3 | Claude | Approval | Tests pass; existing suites stay green | 0 |
| 1 to 3 | Commit, push, pull request, first CI run, fixes | You, Claude | Permission to push | 9 results green | **0.8** (R37) |
| 1 to 4 | Firebase: check, deploy test rules and indexes, 15 tests, clean-up | You, Claude | Project ID, key, login | 15 passed, 0 failed, 0 skipped | **1.2** (R31) |
| 2 to 5 | A4, A5 | Claude | Permission for A5 | Tests pass; production refuses the test version | 0 |
| 2 to 8 | D3, D4, D6; P02 and P08 checked with A3 | Specialists, you | A2, A3 | Signed, with source and date | 0 |
| 4 to 10 | D3 switch and R30 patch | DMS team | D3 | Tests of section 3 pass in DMS | **1.55** (R23, R30) |
| 4 to 10 | Choose the host; prepare secrets | You, Claude | - | Address and secret storage exist | 0 |
| 10 to 12 | Full test run, score check, backup | Claude | - | No failure | 0 |

### Day 2

| Hours | Work | Who | Depends on | Accepted when | Points |
|---|---|---|---|---|---|
| 24 to 28 | Deploy GMP for testing | You, Claude | R31, R37, permission | `staging_check.py` without a failure | **2.0** (R33) |
| 24 to 30 | Complete and sign the values; build and register the release | Specialists, Claude | D4, D6 | Release builds; cross-backend tests pass with it | **4.4** (R04, R05, R06, R08, R11) |
| 24 to 32 | Names and restriction data | Reviewer, nutrition specialist | D5, A4 | Release accepts them with sources; plans are created | **2.8** (R17, R22) |
| 28 to 36 | Hosted DMS, test accounts, app on a phone | DMS team, you, Claude | R33 | 16 checks pass; phone test recorded | **1.4** (R38) |
| 30 to 34 | All four plan lengths | Claude | The approved release | `test_h4` passes with it | **1.2** (R01) |
| 30 to 38 | Unsafe ingredients | Claude, nutrition specialist | Policy and rules | New safety tests pass across both backends | **1.4** (R40) |
| 38 to 44 | All suites, security and app tests | Claude | - | No failure; skipped tests explained | 0 |
| 44 to 48 | Review of all 45 requirements, final report | Claude, you | - | Every point has a proof | 0 |

**The most fragile parts** are the specialists' time on day 1 and a hosted DMS. If the values are not signed by hour 30, the realistic result is 75% to 79%.

### Expected score after each milestone

Each row includes all rows above it. **None of these points is earned.**

| # | Milestone | Points | Declared | Conservative |
|---|---|---|---|---|
| 0 | Now | - | 67.65 = 71.6% | 65.95 = 69.8% |
| 1 | Green CI (R37) | 0.8 | 68.45 = 72.4% | 66.75 = 70.6% |
| 2 | Real Firestore (R31) | 1.2 | 69.65 = 73.7% | 67.95 = 71.9% |
| 3 | D3 (R23) | 1.2 | 70.85 = 74.97% | 69.15 = 73.2% |
| 4 | Patch in the app (R30) | 0.35 | 71.20 = **75.3%** | 69.50 = 73.5% |
| 5 | Hosting, sign-in, phone (R33, R38) | 3.4 | 74.60 = 78.9% | 72.90 = 77.1% |
| 6 | Approved values (R04, R05, R06, R08, R11) | 4.4 (5.3) | 79.00 = **83.6%** | 78.20 = 82.8% |
| 7 | All lengths, names, restrictions (R01, R17, R22) | 4.0 | 83.00 = 87.8% | 82.20 = 87.0% |
| 8 | Unsafe ingredients (R40) | 1.4 | 84.40 = 89.3% | 83.60 = 88.5% |
| 9 | After the 48 hours: R09, R10, R41 | 3.1 | 87.50 = 92.6% | 86.70 = 91.7% |
| 10 | After the 48 hours: R15, R16, R18, R21 | 7.0 | 94.50 = 100% | 93.70 = 99.2% |

The last 0.8 conservative points need a platform backup (R32) and an alert service (R34).

## 8. Tests and evidence

**Run for this report, on the current files** (Windows, Python 3.13, a clean copy outside the repository):

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| Backend | 2,160 | 0 | 280 |
| Engine | 538 | 0 | 7 |

Skipped is not passed. The Backend's skipped tests need an emulator, a copy of DMS or a real project.

**Not run again:** Python 3.12, Linux, emulator, cross-backend, app, browser and virtual-device tests. Their last results are from Task 14 on the same code: `GMP_TASK14_MAJOR_BLOCKERS_80_PERCENT_EXECUTION_2026-12-30.md`, section 5.

**Measurement: can the 19 draft meals fill a 7-day plan?** Cases with a plan, of 63:

| Largest portion (P02) | A meal at most (P08) | Tolerance 10% | 15% | 20% |
|---|---|---|---|---|
| 1.5 times | 4 times in 7 days | 0 | 1 | 6 |
| 1.5 times | 7 times | 18 | 26 | 33 |
| 2 times | 4 times | 10 | 19 | 31 |
| 2 times | 7 times | 50 | 51 | 58 |
| 3 times | 4 times | 32 | 61 | 63 |
| 3 times | 7 times | 63 | 63 | 63 |

- **All values are invented for this measurement. They are not proposals.** Whether such portions or repetition are acceptable is a nutrition decision.
- The cases are 1,400 to 2,600 kcal, 40, 45 or 50% carbohydrate, and three ways to divide the day. The patient had no allergy or restriction. Only 7-day plans were tried, with a shortened search, so some results may be slightly low.
- Mostly, breakfast and lunch are too small for the targets. More or larger meals would help as well.

**Evidence to keep for every point:** the exact command, passed, failed and skipped counts, date, commit, and for a decision the name, role, source and signature. A synthetic result never counts as approved data.

**Security tests that stay mandatory after every change:** patient isolation, sign-in, unknown allergens, hold and clearance, access rules, refusal of the production project.

## 9. Approvals needed from you

| # | Question | Effect of a yes |
|---|---|---|
| 1 | May I commit this work to a new branch, push it and open a pull request? **The GitHub repository is public, so everyone could read all reports** | 0.8 points; the work is no longer only on this computer |
| 2 | Will you create the empty Firebase test project and give me its ID and the path of the key? May I use the Firebase login saved on this computer, only for that project? | 1.2 points |
| 3 | May I build A1 to A4? | Faster and safer approvals |
| 4 | May a test-only version with synthetic foods be used for the hosted test (A5)? | R38 can be tested before a release |
| 5 | Which hosting platform, and may I deploy a **test** service there? | 2.0 points |
| 6 | Who are the doctor, the nutrition specialist and the Arabic-name reviewer? | Starts D3 to D7 and the values |
| 7 | Will the DMS team apply the R30 patch and the D3 switch, and host DMS for testing? | 0.35, 1.2 and 1.4 points |
| 8 | Must foods and meals have a registered reviewer, or only a named person who releases them (finding 3)? | Settles the release rule |
| 9 | D8: are food preferences part of this version? | R41 can be planned |
| 10 | May unsafe ingredients be exchanged under approved rules? | R40 can be built |

Questions 1, 2, 3 and 6 are the urgent ones.

## 10. What still blocks 100% after 48 hours

| Blocker | Requirements | Points | What removes it |
|---|---|---|---|
| Too few foods and meals | R15, R16 | 4.2 | A food source (D5), and many more meals reviewed by a nutrition specialist |
| Allergen evidence | R21 | 2.1 | A decision on the evidence rules, product labels, more meals |
| Bahrain database | R18 | 0.7 | A written licence. If it is refused, 100% is impossible unless you change the requirement |
| Glucose and medication rules, with DMS work | R09, R10 | 2.1 | D6, D7, development in DMS |
| Food preferences | R41 | 1.0 | D8, then development in GMP, DMS and the app |
| Platform backup and alerts (conservative count only) | R32, R34 | 0.8 | A hosting platform and an alert service |

**100% would not mean clinical readiness.** Real patients also need a clinical safety assessment, an independent security review, data-protection approval and a supervised pilot.

## Repository and limits of this audit

- Branch `main`, commit `bc35533b76ec4aa323e3814d39425c32f7e15c18`. Nothing staged, no stash. 66 modified and 63 new files before this report; only this report was added.
- No commit, push or deployment. The DMS working directory was not opened. No Firebase project was contacted, and no real patient data were used.
- Requirement scores were checked through the matrix, the cited evidence and the two test suites. The code was not read again line by line.
