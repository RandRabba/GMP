# GMP: remaining decisions

29 December 2026. No open decision was made or assumed in this work.

**The codes D1 to D12 are those of `Documentation/GMP_REMAINING_BLOCKERS.md`.** `GMP_DECISION_REGISTER.md` uses D1 to D7 for different nutrition questions. Name the document whenever a code is approved. For each open decision, `../GMP_TASK12_CRITICAL_PATH_PREPARATION_2026-12-30.md` (section 3) lists the options, the evidence and who decides.

## 1. Decided

| Code | Decision |
|---|---|
| D1 = (b) | In GMP a doctor can only see the active hold, see the hold history, and clear the hold. This does not change the Clinical Review page of DMS |
| D2 = (a) | The first critical event causes exactly one new plan. If readings stay critical, a hold stops new plans until the linked doctor clears it |
| Replacements | Only an active hold blocks a meal replacement |

## 2. Needed for the next points

Decision D3 (section 3) is worth the most for the least work: up to 1.2 points, and both answers are already tested.

| Decision | Requirement | What GMP does until then | Who |
|---|---|---|---|
| **May the work be committed to a new branch and pushed?** | R37 | CI cannot run | Project lead |
| **Unsafe ingredient:** may GMP exchange one ingredient under an approved rule, for example for an allergy, instead of dropping the whole meal? | R40 | It drops the meal. This is the safer behaviour. The exchange is built and tested, and needs a rule that names the reason | Project lead with a nutrition specialist |
| **May the prepared "too many requests" patch be applied in the DMS app?** Answered: it is merged in DMS as `9140bfb` | R30, complete | The app shows the waiting time | - |
| **Hosting (PL-10) and Firebase project (PL-07)** | R31, R33, R38; platform part of R32 and R34 | Nothing is deployed | Project lead |

## 3. Open decisions D3 to D12

| Code | Question | Requirement | What GMP does until then |
|---|---|---|---|
| D3 | May allergies and restrictions entered by patients be used without a doctor's review? Both answers work and are tested | R23 | Refuses the plan |
| D4 | How are nutrition targets calculated: equation, activity, carbohydrate share, tolerance, ages, protein and fat? | R08, R11 | A doctor must enter the targets in DMS. The calculation is ready and tested with invented values. The form for the approved values is `ML/data/release/gmp_target_protocol_settings_v1.json`; every value is blank |
| D5 | Which food sources may be used? Who supplies Arabic names and local dishes? Is there a licence for the Bahrain database? | R15 to R18 | Nothing is released |
| D6 | How do medications affect a plan? | R09 | Refuses the plan |
| D7 | Which readings are critical, and may patterns change meals? (with GL-1) | R10 | No reading is classified, so the hold never starts |
| D8 | Are food preferences used? | R41 | Not collected. Storage and ranking are built and switched off; the app needs a screen |
| D9 | How long are data kept, and is there a PDF export? | - | No limit |
| D10 | How are results of a plan measured? | - | Not measured |
| D11 | Does GMP recommend a plan length? | - | The patient chooses |
| D12 | Can main meals be optional? | R42 (gate) | Targets that a doctor enters must contain breakfast, lunch and dinner: the System Backend refuses them otherwise. GMP itself plans exactly the meals in the targets |

## 4. Approvals of values and data

- **Release values:** 16 policy values and 5 release fields are blank. They include 6 portion values and 2 variety values (R01, R04, R05, R06).
- **Reviewer:** no person is registered, so no food, meal or substitution rule can be released.
- **Evidence for foods:** allergens and dietary restrictions per food (R21, R22). In the audit's trial with the candidate data, no patient with an allergy could receive a plan (0 of 154 cases).
- **Glucose rules in use are proposals:** a critical reading measured before the doctor's clearance does not undo it. An older critical reading that arrives after a normal one opens a new episode. The doctor should confirm or change both.
- **Monitoring limits** are engineering values that the project lead should confirm.
- **Backups:** how often, how many to keep, and where. The command has no default.

## 5. How to record a decision

Write down the document and code, the chosen option, the name and role of the person, the date, and the evidence. `GMP_DOCTOR_QUICK_DECISION_FORM.md` has these fields. A spoken or assumed approval is not enough to release data.
