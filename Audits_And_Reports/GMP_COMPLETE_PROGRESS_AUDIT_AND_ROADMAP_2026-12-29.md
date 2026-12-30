# GMP: complete progress audit and continuation roadmap

**Date:** 29 December 2026
**Audited code:** GMP `main` at `bc35533b76ec4aa323e3814d39425c32f7e15c18`, which is also the head of `main` on GitHub.
**Compared with:** System Backend, patient app and dashboard repository (`DMS-Backend`) at `8dfa309`.
**Type of work:** audit only. All tests ran in temporary copies. This report is the only file added to the repository; nothing was committed.

> **Later status:** this audit describes the committed code before the later work of the same day. The current score and
> roadmap are in `SUBMISSION_2026-12-29/`.

**How to read the evidence labels**

- **Verified:** I ran it or read it in the code during this audit.
- **Earlier claim:** stated in an existing project document and not reproduced here.
- **Not verified:** could not be checked here.
- **Recommendation:** my judgement, not a fact.

"System Backend" means the DMS backend that owns patient records. All patients in every test were synthetic. Nothing here is clinical validation.

---

## 1. Executive summary

**GMP's engine and workflow are built and work on synthetic data. No real patient can receive a plan today.**

What works, verified end to end over HTTP with synthetic patients and a synthetic release:

- A patient requests a 7, 14, 30 or 90 day plan. GMP fetches the patient's data from the System Backend, generates the plan, checks it independently and stores it.
- A critical glucose event triggers exactly one regeneration. The old plan is kept in history.
- A further critical event puts the patient on hold. New plans and replacements are then refused.
- Only a linked doctor can clear the hold. After that the patient can generate again.

Main findings:

1. **There is no released food catalogue, template set or policy.** All production registries are empty and most release settings are still blank. GMP correctly refuses to generate for real patients.
2. **A real release cannot be deployed as documented, even once approved.** The startup check and the engine calculate the SHA-256 value differently, so no single value satisfies both (section 9, B2).
3. **The food library is too small.** With 19 draft meals, a 7-day plan succeeded for 0 of 63 tested target combinations at ±10% tolerance and 9 of 63 at ±20%. Any single allergy led to a refusal.
4. **Glucose does not change meals.** The agreed rule says controlled abnormal readings should adjust future meals. The code records them and changes nothing.
5. **Critical glucose cannot trigger anything in real use.** Nothing classifies readings and nothing sends them to GMP.
6. **The "ML" component is a rule-based planning engine, not machine learning.** No model is trained, so there are no model accuracy figures to report.
7. **There are defects in the critical-glucose logic** that need fixing before events are connected (section 6.3).

**Recommended next task:** fix the SHA-256 mismatch between the startup check and the engine (roadmap task 1.1). It is small, needs no clinical decision, and blocks every future release.

**The largest remaining piece of work** is different: clinical and data decisions, plus a much larger meal library with allergen evidence.

---

## 2. GMP architecture and components

```
Patient app (Flutter) ──Firebase ID token──► GMP Backend (FastAPI)
Doctor dashboard (hold page) ──ID token────►   │  ├─ dms_ml.meal_plan (engine, imported in process)
                                               │  └─ GMP's own store (Firestore; SQLite in development)
                                               │
                                               └─ signed service call + patient's token ─► System Backend API
System Backend ──glucose events (built, not connected)──► GMP Backend
```

| Component | Location | Role |
|---|---|---|
| GMP Backend | `Backend/app/gmp/meal_plans/`, `Backend/app/routers/gmp_meal_plans.py` | API, workflow, storage, holds, history |
| Engine ("ML") | `ML/dms_ml/meal_plan/` | Selects meals and portions, applies restrictions, validates |
| Food data | `ML/data/` | Candidate foods, draft templates, allergen evidence, policy proposal, demo data |
| Patient app files | `Patient_App/lib/` | Plan, replacement, history, hold and refusal screens |
| Doctor hold page | `Doctor_Hold_Dashboard/` | View and clear a hold |

**Boundary check (verified).** GMP has its own backend and store. It reads patient data only through the System Backend API (`Backend/app/gmp/meal_plans/data_source.py`) and I found no direct access to the System Backend database. The architecture matches the agreed decisions.

**Boundary caveat.** `Backend/app/main.py` still mounts older DMS routers (authentication, glucose, alerts, reminders, chat, caregivers, doctor links) and an earlier task-plan system. They do not feed the meal-plan system, but they enlarge the deployed surface and blur the boundary. This is open decision PL-06.

---

## 3. Accomplishments so far

"Tests" refers to section 8.

### 3.1 GMP Backend

| Item | Detail |
|---|---|
| Purpose | Run the meal-plan workflow and own its data |
| Implemented | Plan requests, history, meal assessment and replacement, critical regeneration, holds and clearing, internal glucose events, rate limits, backup, startup check |
| Key decisions | Plan state is append-only with compare-and-set revisions. Requests are idempotent. Assessments expire after 5 minutes and are recomputed on confirmation. Plans are validated again before activation |
| Works now | Full workflow with synthetic configuration |
| Evidence | 1,838 Backend tests passed, 15/15 cross-backend tests passed, full-chain run in section 7 |
| Limitations | No release, startup-check defect, lifecycle defects, in-memory rate limits per instance, never deployed |

### 3.2 Planning engine

| Item | Detail |
|---|---|
| Purpose | Build a safe, varied plan within nutrition targets |
| Implemented | Restriction filters, portion scaling, ranked search with backtracking, independent validator, replacement assessment, target protocol calculations |
| Key decisions | Deterministic output. Missing nutrients are treated as unknown, never zero. Unknown allergens block a food. Refuse rather than relax a rule |
| Works now | Synthetic plans up to 90 days |
| Evidence | 381 engine tests passed; 18 of 18 evaluation runs for eligible synthetic profiles had no rule violations |
| Limitations | No glucose adjustment; no released data |

### 3.3 Patient app

Implemented: request, day-by-day plan, daily totals, replacement, history, hold card and refusal messages, in Arabic and English. The 14 GMP files match the copies already integrated in the main patient app byte for byte. 60 GMP tests passed. Real sign-in, a physical device, and Android or iOS builds were **not verified**.

### 3.4 Doctor hold page

Implemented: view the hold and history, confirm the evaluation, enter a reference, clear the hold. In a temporary copy, the patch applied cleanly to the dashboard and its tests passed. **It is not installed in any dashboard**, and I did not run it in a browser.

### 3.5 System Backend side

Implemented in `DMS-Backend/backend/app/api/v1/gmp_data.py` and `services/gmp_patient_data.py`: patient data bundle, doctor authorization, token revocation check, and review of patient-entered allergies and targets. The event sender exists in `services/gmp_events.py`, but **nothing calls it**.

---

## 4. ML progress and evaluation

### 4.1 What it is

There is no trained model, training code, training dataset or prediction step anywhere in GMP. The engine (version 1.3.0) works in this order:

1. Check eligibility and required information.
2. Remove foods and meals that break an allergy or dietary rule.
3. Rank the remaining meals, for example by variety and familiarity.
4. Search for a combination that meets the targets.
5. Validate the result with a separate module (checks V01 to V23).

Calling this "ML" in reports or a defence would be inaccurate. "Rule-based, constraint-solving planner" describes it correctly.

### 4.2 Data

| Dataset | Content | Status |
|---|---|---|
| Candidate catalogue | 39 USDA Foundation foods | Not released. 0 Arabic names; 18 energy values need acceptance |
| Meal templates | 19 drafts: 5 breakfasts, 7 lunches, 7 dinners and snacks; a template can serve several slots | Not released. 16 use draft amounts, 3 are fully sourced |
| Allergen evidence | 346 entries | 15 of 39 foods have no evidence that any allergen is absent |
| Dietary attributes | 0 known values | Vegetarian and similar restrictions cannot be satisfied |
| Policy proposal | 22 values | All awaiting decision; 16 are blank in the release settings |
| Demo data | 25 foods, 41 templates, 4 synthetic patients | Demo and tests only |

Preprocessing consists of nutrient normalisation, unit handling and provenance records. There is no feature engineering in the machine-learning sense.

### 4.3 Evaluation, kept in three separate groups

**Model performance:** not applicable. There is no model.

**Engineering verification (synthetic profiles, extended test library):**

- 6 eligible profiles received plans for 7, 30 and 90 days: 18 of 18 runs, 0 rule violations, repeatable output, 0.08 to 0.66 seconds each.
- 1 profile (milk and egg allergy) was refused because no valid day existed.
- 3 profiles were correctly refused: unknown allergies, missing targets, contradictory data.

**Capacity with the real candidate data** (7 days, 1,400 to 2,600 kcal, 40/45/50% carbohydrate, synthetic release settings):

| Tolerance | Plans produced |
|---|---|
| ±10% | 0 of 63 |
| ±15% | 2 of 63 |
| ±20% | 9 of 63, all at 1,400 or 1,600 kcal |

The main cause is that no breakfast is large enough; limited variety comes next. A few refusals hit the search limit, which I had reduced from 200,000 to 20,000 steps, so these figures may be slightly pessimistic.

With any one of the 14 allergens set, a plan was refused under all three proposed evidence rules. All 4 dietary restrictions were refused.

**Clinical readiness:** none established. No clinician-reviewed outcomes, no real patients, no approved rules.

### 4.4 Uncertainty and safety

"Uncertainty" here means unknown nutrient bounds, explicit "unknown" and "not collected" statuses, and refusals. It is not statistical confidence.

### 4.5 Integrated or experimental

The engine is integrated into the backend. The target protocol (energy and carbohydrate only) is implemented and tested but inactive, because no protocol is released. Glucose adjustment has an empty rule registry and no effect.

---

## 5. Patient-specific generation assessment

Tested by changing one input at a time with everything else fixed.

Categories: **1** influences meal selection; **2** eligibility or safety only; **3** received but unused; **4** missing.

| Input | Category | Finding |
|---|---|---|
| Glucose readings | 3 | Normal, controlled and critical readings gave identical meals. The System Backend sends every reading as `unclassified` |
| Critical glucose event | 2 | Triggers regeneration and hold. The new plan uses the same targets |
| Age | 3 today, 1 with a released protocol | Would affect calculated targets |
| Sex | 3 today, 1 with a released protocol | Same |
| Height, weight, BMI | 3 today, 1 with a released protocol | Same. A patient without them still got a plan from doctor-entered targets |
| Diabetes type | 2 | Type 1 and type 2 gave the same plan; gestational diabetes is refused |
| Conditions | 2 | Refused if no rule covers the condition (e.g. kidney disease) |
| Medications | 2 | Insulin did not change meals. Unknown medications can cause a refusal |
| Allergies | 1 and 2 | Removes foods; unknown status causes a refusal |
| Dietary restrictions | 1 and 2 | Same, but food attributes are missing, so real data always refuses |
| Nutrition targets | 1 | The main driver of meals and portions. Today only a linked doctor can enter them |
| Past confirmed meals | 1 | Changed 16 to 17 of 28 slots, through a familiarity ranking only |
| Stated likes and dislikes | 4 | Not collected (decision D8) |
| Activity level | 4 | Not collected, but needed by the target protocol (decision D4) |
| Catalogue and templates | 1 | Only foods in the pinned release can appear |
| Variety and portion limits | 1 | Values await decision |

**Caution when demonstrating personalization.** The random seed derives from the whole patient record, so any change can rotate the meals. A different menu after a glucose change does **not** show that glucose influenced it.

---

## 6. Safety and clinical workflow assessment

### 6.1 Agreed rules compared with code

| Agreed rule | Code | Result |
|---|---|---|
| Controlled abnormal readings do not stop generation | Reading is recorded, generation continues | Match |
| Controlled abnormal readings adjust future meals | No adjustment rule; `CONTROLLED_UPDATE_RULE = None` | **Mismatch** |
| Critical glucose causes one regeneration | One per episode | Match, with defects in 6.3 |
| Old plan is kept | Marked superseded, stays in history | Match |
| Next critical reading causes a hold | Implemented | Match, timing undecided |
| Hold blocks plans and replacements | Both return 409 | Match |
| Replacements are blocked only by an active hold | Implemented in `replacements.py` | Match |
| Only a linked doctor clears a hold | Unlinked doctor gets 403 | Match |
| No doctor approval for plans or replacements | No approval step exists | Match in GMP; see 6.2 |
| Allergies checked per ingredient; unknown is blocked | Implemented | Match |
| Refuse when no safe plan exists | Implemented | Match |

These protections are tested, but in real use the critical-glucose rules have never been triggered, because events are not connected.

### 6.2 Contradictions and unresolved decisions

1. **"No doctor needed" versus actual behaviour.** Plans need no approval, but the System Backend requires a doctor to enter targets and, by default, to review patient-entered allergies and restrictions.
2. **Pending targets.** The System Backend documentation says GMP refuses `pending_approval` targets. GMP accepts them.
3. **Unclassified readings.** The review package says they have "no effect". The code lets one close a critical episode.
4. **Stale documents.**
   - `Documentation/GMP_REMAINING_BLOCKERS.md` section D says replacements are blocked during an open episode; they are not.
   - `Backend/README.md` and `GMP_PROGRESS_HANDOFF.md` describe an older state.
   - `Backend/DEPLOYMENT.md` section 7 still mentions approvals.
5. **Completion matrix.** It rates configuration checks (R35) as fully integrated, which finding B2 contradicts.
6. **Two meanings for the same decision codes.** `GMP_DECISION_REGISTER.md` uses D1 to D7 for nutrition decisions, while `GMP_REMAINING_BLOCKERS.md` uses D1 to D12 for project decisions. State which document is meant whenever a code is approved.

### 6.3 Defects in the critical-glucose logic (verified by running the code)

| # | Behaviour | Type |
|---|---|---|
| L1 | An `unclassified` reading after a regeneration closes the episode, so the next critical reading starts over instead of setting a hold (`lifecycle.py:94`) | Defect |
| L2 | A late-arriving critical reading, measured before an episode closed or before a doctor cleared a hold, opens a new episode | Defect; the fix must respect GL decisions on stale readings |
| L3 | Alternating critical and normal readings produced 10 regenerations and no hold | Needs a decision |
| L4 | A critical reading minutes after a regeneration sets a hold at once, before the new plan could have any effect | Needs a decision |
| L5 | A patient with no plan can be put on hold | Needs a decision |

---

## 7. Integration status

| Link | Status | Evidence |
|---|---|---|
| Patient app → GMP Backend | Works against the local demo backend | Demo test passed; replacement demo passed only with rate limits off |
| GMP → System Backend (patient data) | Works with real code on both sides, test tokens and an in-memory store | 15/15 |
| System Backend → GMP (glucose events) | Endpoint and sender built; **not connected** | No caller found |
| Glucose classification | **Missing** | No classifier exists |
| Doctor dashboard → GMP | Built; **not installed**, base URL not configured | Patch applies cleanly |
| Real Firebase sign-in | **Not verified** | No staging project used |
| Hosting | **Missing**. The Docker image has never been built | Not verified |

**Full-chain run (verified, synthetic).** The run used the actual System Backend and GMP code over HTTP. It passed only after three synthetic policy changes:

1. Unknown medications allowed. Without this every patient was refused, because "no prescription" is sent as "not collected" and a patient cannot state "I take none".
2. The same meal allowed on all 7 days.
3. Portions allowed up to 2.0 times.

Results: plan created, controlled reading recorded only, first critical event regenerated once, second set a hold, request and replacement refused, unlinked doctor refused, linked doctor cleared, new plan created, full history kept.

**The first undocumented blocker is item 1 above.** It would affect most patients on day one.

---

## 8. Testing and verification results

All counts are from this audit on 29 December 2026 (Windows, Python 3.13.8, Node 22.17.1). They must not be added together: they cover different programs and setups. Counts in older documents belong to earlier candidates.

### 8.1 Tests of this repository

| Suite | Passed | Failed | Skipped | Notes |
|---|---|---|---|---|
| Engine, installed as documented | 166 | 186, plus 27 errors | 7 | `tzdata` missing from dependencies (Windows) |
| Engine, with `tzdata` | **381** | 0 | 5 | Skips: absent optional module and food source files |
| Backend, installed as documented | 1,718 | 121 | 128 | Same cause |
| Backend, with `tzdata` | **1,838** | 1 | 128 | See F1. Skips need the emulator or second backend; most were run separately below |
| Firestore emulator, meal plans | 69 | 1 | 0 | See F2 |
| Firestore emulator, engineering and backup | 42 | 0 | 0 | |
| Firestore emulator, timeouts, storage, indexes | 195 | 0 | 0 | |
| GMP with System Backend over HTTP | **15** | 0 | 0 | |

- **F1.** `test_gmp_m21_plan_requests.py::test_the_route_only_reads` finds no route in `app.routes`, although the route responds correctly. The likely cause is a newer FastAPI, since versions are not pinned. It is in the older task-plan code.
- **F2.** `test_threads_racing_for_the_same_revision_exactly_one_wins` failed in all 4 runs. Exactly one writer won each time, so data stayed correct. Some losing writers received `CreateOutcomeUnknown` (Firestore `Aborted`) instead of the `StateConflict` the test expects.
- About 1,580 of the 1,967 collected Backend tests cover older or shared modules. The Backend total therefore overstates meal-plan coverage.

### 8.2 Tests in the other repository (temporary copy of `8dfa309`)

| Suite | Passed | Failed | Skipped | Notes |
|---|---|---|---|---|
| System Backend, GMP tests | 40 | 0 | 0 | |
| System Backend, GMP Firestore tests | 8 | 0 | 0 | |
| System Backend, all | 1,144 | 3, plus 212 errors | 9 | Errors come from an absent licensed food file; at least one failure is a line-ending check. None traced to GMP |
| Dashboard as it is | 391 | 0 | 1 | |
| Dashboard with hold page added | **407** | 0 | 1 | |
| Patient app, GMP tests | **60** | 0 | 4 | Skips are opt-in end-to-end tests |
| Patient app, all | 502 | 2 | 4 | Both failures are due to the git-ignored `firebase_options.dart`; the two files pass (78 tests) once it exists |

One earlier run of the full app suite had a third failure that did not recur. I did not identify it.

### 8.3 End-to-end and builds

| Check | Result |
|---|---|
| App demo flow against demo backend | Passed |
| App replacement flow, default limits | **Failed:** 31st assessment in a minute returned 429, shown as a generic error |
| App replacement flow, limits off | Passed |
| `flutter build web` | Succeeds with the example Firebase options; fails without |
| Android, iOS, physical device | Not run |
| Docker build, staging, real sign-in, hold page in a browser | Not run |
| Opt-in tests `gmp_e2e_test`, `gmp_patient_info_e2e_test` | Not run (the first needs a test server that is not in the repository) |

There is no continuous integration in the repository.

---

## 9. Current blockers and limitations

### Blocks every real patient

| # | Blocker | Evidence |
|---|---|---|
| B1 | No released catalogue, templates or policy | Registries empty: `catalogue.py:113`, `templates.py:191`, `policy.py:95`; release settings blank |
| B2 | SHA-256 mismatch: startup check hashes file bytes (`preflight.py:157`), engine compares a content hash (`orchestrator.py:74`) | Tried both values; each is rejected by one side |
| B3 | Targets exist only if a linked doctor enters them | `patient_info.py`; no released target protocol |
| B4 | Unreviewed allergies and restrictions are sent as unknown | Both flags default to False, `config.py:97-98` |
| B5 | "No medications" cannot be expressed | `gmp_patient_data.py:92` |
| B6 | Library too small, allergen and dietary data missing | Section 4.3 |
| B7 | No hosting, staging or real sign-in test | Section 7 |

### Blocks the critical-glucose workflow

| # | Blocker |
|---|---|
| B8 | No approved classification, no classifier, no event delivery |
| B9 | Lifecycle defects L1 and L2 |
| B10 | Hold page not installed, so a real hold could not be cleared |

### Other limitations

- `tzdata` is undeclared and versions are not pinned.
- Rate limits are held in memory per instance.
- The patient is not notified of a regeneration or a hold; it appears on reload.
- Glucose readings are capped at 2,000 in 90 days, so continuous sensor data would be cut short.
- Food names have no Arabic versions, and several templates use raw or dry weights that patients could misread.

---

## 10. Completion assessment

### 10.1 Status table

| Component | Current implementation | Verification status | Remaining work |
|---|---|---|---|
| GMP Backend | Full workflow built | Verified with synthetic data; 1 test failure plus 1 on the emulator | B2, L1, L2, dependencies, deployment |
| ML | Rule-based engine; no trained model | 381 tests passed; synthetic evaluation clean | Released data; glucose rules if approved |
| Patient application | Screens built and integrated | 60 tests and local demo flow passed | 429 message, notifications, real sign-in, device |
| Doctor hold dashboard | Page built | Passed in a temporary copy | Install, configure, browser test |
| Food catalogue | 39 candidate foods | Structure tested; not released | More foods, Arabic names, allergen evidence, release |
| Meal templates | 19 drafts | Capacity measured as insufficient | Many more meals, especially breakfasts; approve amounts |
| Clinical policies | Mechanism built; 22 values proposed | Mechanism tested; no approved values | All decisions |
| Patient information integration | API and review built | 15/15 over HTTP, synthetic | Medications, targets, review flags |
| Glucose event integration | Receiver and sender built | Receiver verified; no real flow | Classification, connection, lifecycle fixes |
| End-to-end workflow | Works locally with synthetic release | Verified once, with loosened policy | Real release, staging, device, acceptance |

### 10.2 Four separate judgements

| Dimension | Assessment | Basis |
|---|---|---|
| Engineering completeness | **Mostly complete** | All main components exist; known defects and connections remain |
| Testing completeness | **Strong on logic, weak on real environments** | Broad automated tests; no staging, device, browser hold page or CI |
| Backend integration readiness | **Partly ready** | Patient data works; events and hold page are not connected |
| Real-patient readiness | **Not ready** | Seven blockers (B1 to B7) apply to every patient |

I give no new percentage, because any single figure would hide this difference. The project's own matrix (`Documentation/GMP_REQUIREMENT_COMPLETION_MATRIX.xlsx`) reports 60.9% overall and 74.8% engineering. It scores 38 weighted requirements by maturity. Treat those as **earlier claims**: at least one rating (R35) is too high, and neither number measures clinical readiness.

---

## 11. Prioritized remaining roadmap

D codes in this report use the numbering in `Documentation/GMP_REMAINING_BLOCKERS.md` (section A). GL and PL codes use `Audits_And_Reports/GMP_DECISION_REGISTER.md`. "SB" marks files in the System Backend repository.

### Group 1: Critical blockers

**1.1 Make the startup check and the engine use the same SHA-256**
- **Why:** no real release can start without it.
- **Current state:** `preflight.py` hashes file bytes; the engine and release builder use a content hash.
- **Files:** `Backend/app/gmp/meal_plans/preflight.py`, a new or existing preflight test in `Backend/tests/`, `Backend/DEPLOYMENT.md`.
- **Depends on:** nothing.
- **Implementation:** load each pinned file with its engine model and compare its content hash; also report whether the value is in the code registry.
- **Acceptance:** unmodified output of the release builder passes both the startup check and engine loading; an altered file fails both.
- **Tests:** build a synthetic release and run it through both; altered, missing and wrong-hash cases.
- **Risks/decisions:** low. Keep the content hash, since the engine and builder already use it.

**1.2 Fix lifecycle defects L1 and L2**
- **Why:** an unknown reading could prevent a hold, and an old one could undo a doctor's clearance.
- **Current state:** any non-critical value closes an episode; no check on measurement time after closing.
- **Files:** `Backend/app/gmp/meal_plans/lifecycle.py`, possibly `state.py`, and lifecycle tests.
- **Depends on:** nothing for L1. L2 needs the stale-reading decision.
- **Implementation:** `unclassified` is recorded with no effect; readings measured before the last closure or clearance are recorded only.
- **Acceptance:** the reproduced sequences no longer close or open episodes.
- **Tests:** unclassified, late, out-of-order and post-clearance readings, in memory and on the emulator.
- **Risks/decisions:** approve how late readings are handled. Also decide L3, L4 and L5.

**1.3 Decide the release settings and policy**
- **Why:** GMP refuses all production requests without them.
- **Current state:** 3 choices, 16 policy values and the release name and date are blank.
- **Files:** `ML/data/release/gmp_release_settings_v1.json`, `Audits_And_Reports/GMP_DECISION_WORKBOOK.md`.
- **Depends on:** your decisions, with qualified clinical input on clinical values.
- **Implementation:** record each value with its owner and source.
- **Acceptance:** no blanks; the release builder completes.
- **Tests:** release builder tests and the capacity measurement with the chosen values.
- **Risks/decisions:** tight tolerances with today's library mean most patients are refused.

**1.4 Expand the meal library and food evidence**
- **Why:** the largest substantive gap; even approved data would refuse most people.
- **Current state:** 39 foods, 19 meals, no dietary attributes, incomplete allergen evidence.
- **Files:** `ML/data/` candidate catalogue, template and evidence files.
- **Depends on:** D5 (food source, licence, local dishes); 1.3 for tolerances.
- **Implementation:** add larger breakfasts first, then allergy-friendly meals per slot, Arabic names, dietary attributes, and clear raw or cooked weights.
- **Acceptance:** an agreed grid of energy, carbohydrate and common allergies gets 7-day plans at the approved tolerance.
- **Tests:** a repeatable capacity report; source and allergen checks for every new food.
- **Risks/decisions:** approve the target coverage. Allergen absence must come from evidence, never assumption.

**1.5 Decide how patients get targets**
- **Why:** without targets there is no plan.
- **Current state:** doctor entry only; an automatic protocol exists but is unreleased.
- **Files:** `ML/dms_ml/meal_plan/target_protocol.py`, `targets.py`; SB `services/patient_info.py`.
- **Depends on:** D4.
- **Implementation:** either keep doctor entry, or release a protocol and collect activity level.
- **Acceptance:** an eligible patient has targets with a recorded source; ineligible ones are refused clearly.
- **Tests:** boundary ages, body sizes, missing fields, full chain.
- **Risks/decisions:** a clinical decision. The equation, ranges and exclusions need qualified review.

**1.6 Resolve the allergy, restriction, medication and condition "unknown" states**
- **Why:** these refuse most patients.
- **Current state:** review flags are off; no way to state "no medications".
- **Files:** SB `services/gmp_patient_data.py`, `services/patient_info.py`, `core/config.py`; patient information screens; GMP policy values.
- **Depends on:** D3 and D6.
- **Implementation:** add explicit "none" answers; set the flags or policy as decided.
- **Acceptance:** "none", "unknown" and "not asked" remain distinct from app to engine.
- **Tests:** each state across the HTTP chain.
- **Risks/decisions:** accepting unreviewed allergies speeds access but relies on patient accuracy.

### Group 2: Backend and integration

**2.1 Declare and pin dependencies**
- **Why:** the documented install fails 121 Backend tests on Windows and is not repeatable.
- **Current state:** no `tzdata`; open-ended versions.
- **Files:** `Backend/requirements.txt`, `ML/pyproject.toml`.
- **Depends on:** nothing.
- **Implementation:** add `tzdata`, lock tested versions, separate test packages.
- **Acceptance:** a clean install passes the suites without extra steps.
- **Tests:** clean install on Windows and Linux; resolve F1.
- **Risks/decisions:** low.

**2.2 Glucose classification**
- **Why:** nothing can currently be called critical.
- **Current state:** every reading is `unclassified`. Legacy numeric bands in `Backend/app/config.py` are marked as needing clinical validation and are unused here.
- **Files:** SB classification module (new), SB `services/gmp_patient_data.py`.
- **Depends on:** D7 and GL-1.
- **Implementation:** a versioned rule with units, meal context and source.
- **Acceptance:** every boundary value gives the approved class; unknown context stays unclassified.
- **Tests:** boundaries, units, missing context.
- **Risks/decisions:** thresholds need clinical approval. Do not reuse the legacy bands by default.

**2.3 Connect glucose events**
- **Why:** the regeneration and hold workflow never runs otherwise.
- **Current state:** `send_glucose_event` has no caller; the app writes readings directly to Firestore.
- **Files:** SB `services/gmp_events.py` and the chosen ingestion point.
- **Depends on:** 1.2, 2.2, 4.1 and the ingestion decision.
- **Implementation:** reliable delivery with retries and stable event ids.
- **Acceptance:** each critical reading reaches GMP once in effect, even after an outage.
- **Tests:** duplicates, outage, ordering, and critical-to-clearance over HTTP.
- **Risks/decisions:** choose a server endpoint or a database trigger. Do not switch on before 4.1.

**2.4 Fix the concurrency test expectation**
- **Why:** a real suite failure hides future problems.
- **Current state:** `Aborted` writes surface as `CreateOutcomeUnknown`.
- **Files:** `Backend/app/store.py`, `Backend/app/gmp/meal_plans/plan_store.py`, `Backend/tests/test_gmp_meal_plans_firestore.py`.
- **Depends on:** nothing.
- **Implementation:** re-read after an unknown outcome and classify it, or accept it in the test if callers already retry safely.
- **Acceptance:** repeated runs pass with exactly one winner.
- **Tests:** the race test repeated on the emulator.
- **Risks/decisions:** do not simply loosen the test without checking callers.

**2.5 Decide on legacy code and correct stale documents**
- **Why:** reduces exposure and confusion.
- **Current state:** DMS routers and the old task-plan system are still mounted; documents listed in 6.2 are out of date.
- **Files:** `Backend/app/main.py`, legacy modules, the documents in 6.2.
- **Depends on:** PL-06.
- **Implementation:** unmount first; remove later only with approval.
- **Acceptance:** the deployed API exposes only agreed GMP routes.
- **Tests:** route list check and full suite.
- **Risks/decisions:** confirm nothing uses those routes.

### Group 3: ML improvements and integration

**3.1 Controlled-glucose meal adjustment**
- **Why:** the agreed rule is not implemented.
- **Current state:** empty rule registry in `glucose.py`.
- **Files:** `ML/dms_ml/meal_plan/glucose.py`, `generator.py`, `validator.py`; `lifecycle.py`.
- **Depends on:** 2.2 and the GL decisions.
- **Implementation:** an approved, versioned rule with limits, explained in the plan.
- **Acceptance:** the change is measurable, within limits, and recorded; no rule means no change.
- **Tests:** compare with a fixed seed so rotation is not mistaken for an effect.
- **Risks/decisions:** needs clinical approval. Alternatively, formally amend the agreed rule.

**3.2 Critical regeneration content**
- **Why:** the regenerated plan uses the same targets and is not necessarily lower in carbohydrate.
- **Files:** same as 3.1.
- **Current state:** one probe gave 114–154 g per day before and 104–171 g after.
- **Depends on:** clinical decision.
- **Implementation:** define what must differ, or state clearly that it is only a new plan.
- **Acceptance:** behaviour matches the written decision and the patient message.
- **Tests:** before-and-after comparisons across profiles.
- **Risks/decisions:** patients may otherwise assume the new plan treats the reading.

**3.3 Preferences and optional trained model**
- **Why:** real personalization is limited to meal familiarity.
- **Current state:** no likes or dislikes; no model.
- **Files:** engine ranking in `builder.py`; SB and app preference fields.
- **Depends on:** D8 and an adequate library (1.4).
- **Implementation:** start with explicit likes and dislikes. Consider a ranking model only if real, consented data exists.
- **Acceptance:** preferences change ranking and never override safety filters.
- **Tests:** safety unchanged with preferences on and off.
- **Risks/decisions:** if the project must include machine learning, decide this explicitly.

### Group 4: Patient app and doctor dashboard

**4.1 Install the hold page**
- **Why:** without it a held patient cannot be released.
- **Current state:** ready but not installed.
- **Files:** `Doctor_Hold_Dashboard/` into the dashboard repository, plus its `gmpBaseUrl` setting.
- **Depends on:** a GMP address for real use; can be installed earlier.
- **Implementation:** apply the supplied patch and configure the address.
- **Acceptance:** a linked doctor clears a hold in a browser; an unlinked one cannot.
- **Tests:** dashboard suite (407 passed in the trial) and a browser test.
- **Risks/decisions:** approval to change the dashboard repository.

**4.2 Clear message for rate limits**
- **Why:** patients see a generic error when comparing many meals.
- **Current state:** a ready patch is not applied.
- **Files:** `Patient_App/lib/gmp_meal_plan.dart`, `patches/optional_rate_limit_429.patch`, and the integrated copy.
- **Depends on:** nothing.
- **Implementation:** apply the patch and review the limit of 30 per minute.
- **Acceptance:** Arabic and English messages tell the patient to wait.
- **Tests:** a 429 widget test; replacement flow with limits on.
- **Risks/decisions:** low. Keep both copies identical.

**4.3 Notify patients of regenerations and holds**
- **Why:** a patient could follow a superseded plan.
- **Current state:** visible only on reload.
- **Files:** `Patient_App/lib/`, SB notification service.
- **Depends on:** 2.3.
- **Implementation:** a notification that opens the current plan or hold card, without health details in the preview.
- **Acceptance:** delivered once per event in the chosen language.
- **Tests:** foreground, background and signed-out states.
- **Risks/decisions:** approve wording, including safety advice.

### Group 5: Testing and validation

**5.1 Continuous integration**
- **Why:** nothing currently runs automatically.
- **Current state:** no workflow files.
- **Files:** `.github/workflows/` (new).
- **Depends on:** 2.1.
- **Implementation:** engine, Backend, emulator, Flutter and dashboard jobs in parallel.
- **Acceptance:** each change shows separate results; skips are listed.
- **Tests:** the workflow itself, including a deliberate failure.
- **Risks/decisions:** access to the second repository for cross-backend tests.

**5.2 Staging end-to-end test**
- **Why:** real sign-in, Firestore rules and devices are untested.
- **Current state:** all runs used test tokens or the demo server.
- **Files:** `Backend/integration/`, app opt-in tests, staging configuration.
- **Depends on:** Groups 1, 2 and 6.1.
- **Implementation:** synthetic accounts through every step in section 7.
- **Acceptance:** the whole chain passes on staging and a physical phone, in Arabic and English.
- **Tests:** normal, refusal, critical, hold, clearance, outage and expired sign-in.
- **Risks/decisions:** synthetic patients only.

**5.3 Clinical review of generated plans**
- **Why:** software tests do not show that plans are appropriate.
- **Current state:** none done.
- **Files:** review record in `Audits_And_Reports/`.
- **Depends on:** 1.3 to 1.5.
- **Implementation:** qualified reviewers assess a sample across profiles against written criteria.
- **Acceptance:** criteria met and every issue resolved.
- **Tests:** turn each accepted finding into an automated test.
- **Risks/decisions:** name the reviewers. This is a one-time check before release, not approval of each plan.

### Group 6: Final deployment and acceptance

**6.1 Hosting and staging infrastructure**
- **Why:** GMP runs only locally.
- **Current state:** Dockerfile never built; indexes not deployed.
- **Files:** `Backend/Dockerfile`, `DEPLOYMENT.md`, `firestore.indexes.gmp.json`.
- **Depends on:** 1.1 and 2.1.
- **Implementation:** separate staging and production projects, secrets, indexes, shared rate limits if more than one instance runs.
- **Acceptance:** a clean deployment passes the startup check and health check.
- **Tests:** container build, restart, rollback.
- **Risks/decisions:** hosting choice and cost.

**6.2 Operations readiness**
- **Why:** health data needs recovery and monitoring.
- **Current state:** backup code and runbook exist; no real restore drill.
- **Files:** `Backend/app/gmp/meal_plans/backup.py`, `RUNBOOK.md`.
- **Depends on:** 6.1 and the retention decision.
- **Implementation:** scheduled backup, alerts, access review, retention.
- **Acceptance:** a timed restore succeeds; failed events raise an alert.
- **Tests:** restore drill and alert test.
- **Risks/decisions:** retention period and legal requirements.

**6.3 Final acceptance and limited pilot**
- **Why:** the last gate before real patients.
- **Current state:** not started.
- **Files:** release records and an acceptance checklist.
- **Depends on:** everything above that affects safety.
- **Implementation:** sign-off, then a small monitored pilot with a stop procedure.
- **Acceptance:** all critical requirements verified on staging and written approvals recorded.
- **Tests:** repeat 5.2 on the exact release candidate.
- **Risks/decisions:** your approval, clinical approval, and any ethics or institutional approval.

---

## 12. Recommended next step

**Task 1.1: make the startup check and the engine use the same SHA-256.**

Why this one first:

- The defect is confirmed and blocks every possible release.
- It needs no clinical decision and changes no agreed behaviour.
- It is limited to one backend file, its test and one document.
- Its test creates a reusable check for each later release.

It does not make GMP ready for patients by itself. While it is being done, these decisions unblock the most work:

1. How patients get nutrition targets (D4).
2. Whether unreviewed patient allergies and restrictions are accepted (D3).
3. How medications are handled when there is no prescription (D6).
4. Which food sources may be used, including local dishes (D5).
5. The policy values and tolerances (release settings).
6. What counts as critical glucose, and how late or alternating readings are treated (D7, GL items).

No implementation has been started.
