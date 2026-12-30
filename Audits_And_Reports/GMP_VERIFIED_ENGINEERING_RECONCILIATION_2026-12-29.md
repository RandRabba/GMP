# GMP: verified engineering reconciliation

**Date:** 29 December 2026
**Code audited:** GMP `main` at `bc35533`, plus the uncommitted work listed in section 1.
**Type of work:** verification only. The audit added only this report. Section 12 records a later code change. Nothing was staged, committed, pushed or deployed.

> **Later status:** the scoring rule in section 2 is still the valid one. The scores below are the starting point, not the
> current result. Current: 71.6% (conservative 69.8%), in `SUBMISSION_2026-12-29/GMP_VERIFIED_ENGINEERING_MATRIX.md`. R26, R39, R42
> and R45 have been at 100% since the later cross-backend tests.

This report measures engineering. **It does not measure clinical readiness.** All patients and events were synthetic, and no clinical rule was approved.

## Summary

| Measurement | Result |
|---|---|
| 1. Verified engineering implementation | **64.3%** |
| 2. Requirements with passing tests | **65.6%** by weight (28 of 45) |
| 3. Integration and deployment readiness | **38.1%** integration-verified; **0%** deployment-verified |

- **80% is not reached.** Engineering work alone, with no decisions, data or hosting, could bring measurement 1 to about 70% at most (section 7).
- **No real patient can receive a plan today.** Every production registry is empty and 21 release settings are blank.
- **The recent work is present and its tests pass.** This covers release integrity, strict JSON, unclassified readings and the doctor-clearance rule.
- **Two tests fail.** Both failed before the recent work too.
- **Update, later the same day:** doctor access now matches D1 exactly (section 12). The three measurements are unchanged.
- **Next task:** make the test baseline reproducible and green (section 8, task 1).

---

## 1. Repository state

This is the state at the time of the audit. Section 12 lists the files changed afterwards.

| Item | Value |
|---|---|
| Path and branch | `C:\Users\VICTUS\Desktop\GMP`, `main` |
| HEAD | `bc35533b76ec4aa323e3814d39425c32f7e15c18` |
| origin/main | Same commit, confirmed against GitHub |
| Staged files / stashes | None / none |

**Modified, 12 files:**
- `Backend/DEPLOYMENT.md`
- `Backend/app/gmp/meal_plans/`: `lifecycle.py`, `orchestrator.py`, `plan_store.py`, `preflight.py`
- `Backend/app/routers/gmp_meal_plans.py`
- `Backend/tests/`: `test_gmp_meal_plans.py`, `test_gmp_meal_plans_firestore.py`, `test_gmp_preflight.py`
- `ML/dms_ml/meal_plan/catalogue.py`, `ML/tests/test_meal_plan.py`
- `Patient_App/README.md`

**Untracked before this report, 6 files:**
- `.vscode/settings.json`
- `Audits_And_Reports/GMP_COMPLETE_PROGRESS_AUDIT_AND_ROADMAP_2026-12-29.md`
- `Backend/app/gmp/meal_plans/release_inputs.py`
- `Backend/tests/`: `test_gmp_release_integrity.py`, `test_gmp_release_strict_json.py`
- `Patient_App/check_integration.py`

**Previous work:** nothing was altered or lost. The Backend and engine files are identical to the copies tested at the end of the previous task. The other files match their earlier checksums.

**Risk:** all of this work exists only in the working tree. It is not in Git or on GitHub.

**DMS-Backend:** commit `8dfa309`. All 735 tracked files match the checksums taken earlier today, and nothing is staged. Git lists 7 generated Flutter plugin files as modified. They were already listed before this work and differ only in line endings.

---

## 2. How requirements were scored

**Matrix used.** The latest complete scope has **45 requirements**:
- R01 to R38 from `Documentation/GMP_REQUIREMENT_COMPLETION_MATRIX.xlsx`;
- R39 to R45 from `Documentation/GMP_SCOPE_RECONCILIATION_AUDIT.md`, section 3, which were never scored before.

That audit also proposed merging R08 and moving R23 out of GMP, but the proposal was never frozen. Both are therefore kept here, and section 7 shows the effect of removing them.

**Two labels per requirement.** The engineering status says what was proven. The gate says what else stands in the way, and does not change the score.

| Engineering status | Meaning here | Score |
|---|---|---|
| DEPLOYMENT VERIFIED | Proven in a hosted environment | 100% |
| INTEGRATION VERIFIED | Tests pass, and it was proven across the actual components it needs, running locally | 100% |
| LOCALLY VERIFIED | Built and tested, but with synthetic data only, not proven across components, or with a failing test | 60% |
| PARTIALLY IMPLEMENTED | An essential part is missing | 30% |
| IMPLEMENTED — NOT VERIFIED | Code exists without evidence. No requirement ended here | 30% |
| NOT IMPLEMENTED | The deliverable is absent | 0% |

Weights follow the project's existing priorities: critical 3, high 2, medium 1, low 0.5. The total is 94.5. The scores of 100, 60, 30 and 0 are the project's existing rubric.

"INTEGRATION VERIFIED" still means local: test sign-in tokens, an in-memory or emulated database, and synthetic patients.

---

## 3. Requirements matrix

### 3.1 Status and score

| ID | Requirement | Priority (weight) | Engineering status | Gate | Score | Remaining |
|---|---|---|---|---|---|---|
| R01 | Generate complete plans for 7 / 14 / 30 / 90 days for a real patient | C (3) | LOCALLY VERIFIED | CLINICAL APPROVAL REQUIRED | 60% | A release, and a much larger library (R15, R16) |
| R02 | Refuse other durations | L (0.5) | INTEGRATION VERIFIED | None | 100% | None |
| R03 | Validate every plan independently (nutrition + safety) | C (3) | INTEGRATION VERIFIED | None | 100% | None |
| R04 | Personal portion sizes within limits | H (2) | LOCALLY VERIFIED | CLINICAL APPROVAL REQUIRED | 60% | 6 portion values |
| R05 | Meal variety over the plan | M (1) | LOCALLY VERIFIED | OPEN DECISION | 60% | 2 variety values; more meals |
| R06 | Generate for real patients without any approval | C (3) | LOCALLY VERIFIED | CLINICAL APPROVAL REQUIRED | 60% | 21 release settings are blank; no release registered |
| R07 | Retrieve the patient's data from the System Backend via API | C (3) | INTEGRATION VERIFIED | None | 100% | Run against a real System Backend deployment |
| R08 | Use age, sex, height, weight, BMI | H (2) | LOCALLY VERIFIED | CLINICAL APPROVAL REQUIRED | 60% | A released protocol. Inactive today |
| R09 | Use medications | M (1) | PARTIALLY IMPLEMENTED | CLINICAL APPROVAL REQUIRED | 30% | Medication rule (D6); a way to state "none" |
| R10 | Use glucose readings / patterns | H (2) | PARTIALLY IMPLEMENTED | CLINICAL APPROVAL REQUIRED | 30% | Classifier, event delivery, rule for patterns (D7, GL-1) |
| R11 | Determine nutritional targets without a doctor | C (3) | PARTIALLY IMPLEMENTED | CLINICAL APPROVAL REQUIRED | 30% | Protocol (D4); activity level is not collected; protein and fat not targeted |
| R12 | Plans respect the targets | C (3) | INTEGRATION VERIFIED | None | 100% | None |
| R13 | Missing values never become zero | C (3) | INTEGRATION VERIFIED | None | 100% | None |
| R14 | Value classification measured > calculated > estimated | M (1) | INTEGRATION VERIFIED | None | 100% | None |
| R15 | A food database adequate for real patients | C (3) | PARTIALLY IMPLEMENTED | BLOCKED BY EXTERNAL DEPENDENCY | 30% | Many more foods, local foods, approval (D5) |
| R16 | Meal templates adequate for 90 days and for restricted / allergic patients | C (3) | PARTIALLY IMPLEMENTED | CLINICAL APPROVAL REQUIRED | 30% | Many more meals; confirmed amounts |
| R17 | Meal and food names in Arabic and English | H (2) | NOT IMPLEMENTED | OPEN DECISION | 0% | Arabic names and a supplier (D5) |
| R18 | Bahrain Food Composition Database as a source | M (1) | NOT IMPLEMENTED | BLOCKED BY EXTERNAL DEPENDENCY | 0% | Licence (D5) |
| R19 | A food known to contain the allergen is never offered | C (3) | INTEGRATION VERIFIED | None | 100% | A positive HTTP case needs suitable food data |
| R20 | Unknown allergen information is never "safe" | C (3) | INTEGRATION VERIFIED | None | 100% | None |
| R21 | Allergic patients actually receive plans | C (3) | PARTIALLY IMPLEMENTED | BLOCKED BY EXTERNAL DEPENDENCY | 30% | Allergen evidence or labels; more meals |
| R22 | Dietary restrictions honoured, and restricted patients receive plans | H (2) | PARTIALLY IMPLEMENTED | BLOCKED BY EXTERNAL DEPENDENCY | 30% | Restriction data for each food |
| R23 | Patient-entered allergies / restrictions are usable without a doctor's review | C (3) | LOCALLY VERIFIED | OPEN DECISION | 60% | Decision D3. Off by default, so unavailable today |
| R24 | Patient isolation and authentication | C (3) | INTEGRATION VERIFIED | None | 100% | Real Firebase sign-in |
| R25 | Replace one meal safely; full re-validation; exactly one meal changes | C (3) | INTEGRATION VERIFIED | None | 100% | None in the rule itself |
| R26 | Concurrent requests: one winner, no corruption | H (2) | LOCALLY VERIFIED | None | 60% | Fix the loser's error type |
| R27 | Plan history, previous versions preserved | H (2) | INTEGRATION VERIFIED | None | 100% | None |
| R28 | GMP API endpoints | C (3) | INTEGRATION VERIFIED | None | 100% | Explain the resets |
| R29 | Patient app shows plans and replacement | C (3) | LOCALLY VERIFIED | BLOCKED BY EXTERNAL DEPENDENCY | 60% | Real sign-in and a device |
| R30 | App handles "too many requests" | L (0.5) | PARTIALLY IMPLEMENTED | None | 30% | Apply the prepared patch (needs a DMS-Backend change) |
| R31 | Persistent storage (Firestore) | C (3) | LOCALLY VERIFIED | BLOCKED BY EXTERNAL DEPENDENCY | 60% | A real non-production project |
| R32 | Backup / restore | M (1) | LOCALLY VERIFIED | BLOCKED BY EXTERNAL DEPENDENCY | 60% | Platform backups; a restore drill |
| R33 | Deployment (hosting, URL, secrets) | H (2) | NOT IMPLEMENTED | BLOCKED BY EXTERNAL DEPENDENCY | 0% | Hosting decision (PL-10) |
| R34 | Logging / monitoring | M (1) | PARTIALLY IMPLEMENTED | BLOCKED BY EXTERNAL DEPENDENCY | 30% | A platform |
| R35 | Configuration checks | L (0.5) | INTEGRATION VERIFIED | None | 100% | None |
| R36 | Rate limiting | M (1) | INTEGRATION VERIFIED | None | 100% | Limits are kept in memory per instance |
| R37 | Automated tests | H (2) | LOCALLY VERIFIED | None | 60% | tzdata, pinned versions, 2 failures, CI |
| R38 | End-to-end tests with real services | H (2) | PARTIALLY IMPLEMENTED | BLOCKED BY EXTERNAL DEPENDENCY | 30% | Staging, real Firebase, a device |
| R39 | Meal preservation: keep the patient's suitable confirmed meals; otherwise the smallest change (portion, then one ingredient); a new meal last. Never replace the whole meal by default. | H (2) | LOCALLY VERIFIED | None | 60% | A cross-backend test with confirmed meals |
| R40 | Ingredient-level substitution of an unsafe or unsuitable ingredient, with re-validation | H (2) | PARTIALLY IMPLEMENTED | CLINICAL APPROVAL REQUIRED | 30% | Release support, then approved rules |
| R41 | Food preferences (and dislikes) considered in meal selection | M (1) | NOT IMPLEMENTED | OPEN DECISION | 0% | Decision D8 |
| R42 | Meal-slot configuration per patient (breakfast / lunch / dinner + 0-4 snacks; not identical for every patient) | M (1) | LOCALLY VERIFIED | OPEN DECISION | 60% | A cross-backend test with snacks; optional main meals (D12) |
| R43 | Automatic delivery only after validation: stored and visible only when every check passes; otherwise a refusal with reasons | C (3) | INTEGRATION VERIFIED | None | 100% | None |
| R44 | Real namespaced food references (bahrain_fct:..., usda_fdc:...); never synthetic ids in production | M (1) | INTEGRATION VERIFIED | None | 100% | None |
| R45 | Patient information entry used by GMP (allergies, restrictions, sex, height / weight) available to the patient | H (2) | LOCALLY VERIFIED | None | 60% | Run the app against a local System Backend |

### 3.2 Evidence

Every file, function and test named below was confirmed to exist in the current working tree. The Python and Flutter tests named were run today and passed unless marked.

| ID | Source code | Tests | Integration evidence from today | Deployment |
|---|---|---|---|---|
| R01 | `ML/dms_ml/meal_plan/generator.py` generate_meal_plan<br>`ML/dms_ml/meal_plan/builder.py` build_days | `ML/tests/test_meal_plan.py` test_every_supported_duration_gives_a_complete_validated_plan<br>`Backend/tests/test_gmp_meal_plans.py` test_valid_bundle_gives_a_stored_visible_validated_plan | All four lengths generated in the full-chain run (synthetic patient and settings) and over HTTP on the demo server. Real candidate foods: 0/63 to 9/63 target combinations | None |
| R02 | `Backend/app/routers/gmp_meal_plans.py` _duration | `ML/tests/test_meal_plan.py` test_unsupported_durations_are_refused_by_the_contract | 10 days answered 422 over HTTP | None |
| R03 | `ML/dms_ml/meal_plan/validator.py` validate_plan<br>`ML/dms_ml/meal_plan/validator.py` verify_meal_plan | `ML/tests/test_meal_plan_validator.py` test_the_unchanged_plan_passes_every_check<br>`Backend/tests/test_gmp_meal_plans.py` test_failed_independent_validation_is_never_visible | All 8 plans stored by the full-chain run carry a passed validation | None |
| R04 | `ML/dms_ml/meal_plan/portions.py` fit_template_variants | `ML/tests/test_meal_replacement.py` test_different_approved_targets_give_different_portions_of_the_same_meal<br>`ML/tests/test_meal_plan_validator.py` test_portion_outside_permitted_scale | Exercised in the full chain with synthetic limits only | None |
| R05 | `ML/dms_ml/meal_plan/builder.py` _rank | `ML/tests/test_meal_plan.py` test_variety_rule_is_respected<br>`ML/tests/test_meal_plan_validator.py` test_variety_violation | Exercised in the full chain, with the limit loosened to 7 uses a week | None |
| R06 | `ML/dms_ml/meal_plan/release.py` build_release<br>`Backend/app/gmp/meal_plans/orchestrator.py` production_engine_config<br>`Backend/app/gmp/meal_plans/release_inputs.py` load_pinned | `Backend/tests/test_gmp_released_configuration.py` test_a_released_configuration_generates_production_plans_without_any_approval<br>`Backend/tests/test_gmp_release_integrity.py` test_the_unchanged_official_release_is_accepted_by_preflight_and_engine | Full chain used the official release builder with synthetic settings; no approval step exists | None |
| R07 | `Backend/app/gmp/meal_plans/data_source.py` SystemBackendClient | `Backend/tests/test_gmp_dms_integration.py` test_s01_complete_patient_bundle_crosses_the_real_connection_and_production_still_refuses<br>`Backend/tests/test_gmp_dms_integration.py` test_s10_dms_unavailable_or_slower_than_the_timeout | 15/15 over local HTTP with the actual System Backend code, test tokens and an in-memory store | None |
| R08 | `ML/dms_ml/meal_plan/target_protocol.py` calculate_targets<br>`ML/dms_ml/meal_plan/target_protocol.py` resting_energy | `ML/tests/test_target_protocol.py` test_published_equations_and_bmi_are_computed_exactly<br>`Backend/tests/test_gmp_calculated_targets.py` test_a_plan_is_generated_from_calculated_targets_and_records_them | Backend and engine only; not run with System Backend data | None |
| R09 | `ML/dms_ml/meal_plan/eligibility.py` check_eligibility | `ML/tests/test_meal_plan.py` test_active_medication_blocks_when_no_rule_is_approved | "No prescription" reaches GMP as "not collected", which strict settings refuse | None |
| R10 | `Backend/app/gmp/meal_plans/lifecycle.py` on_glucose_event<br>`ML/dms_ml/meal_plan/glucose.py` glucose_context | `Backend/tests/test_gmp_meal_plans.py` test_first_critical_event_is_accepted_fast_and_regenerates_once_atomically<br>`Backend/tests/test_gmp_meal_plans.py` test_still_critical_after_the_attempt_sets_a_hold_and_blocks_generation | Critical, regeneration, hold and clearance verified with events sent by a test. No real event source | None |
| R11 | `ML/dms_ml/meal_plan/target_protocol.py` with_plan_targets<br>`Backend/app/gmp/meal_plans/orchestrator.py` with_targets | `Backend/tests/test_gmp_calculated_targets.py` test_missing_patient_data_means_no_targets_and_a_clear_refusal | None with System Backend data. Today only a doctor can enter targets | None |
| R12 | `ML/dms_ml/meal_plan/validator.py` _check<br>`ML/dms_ml/meal_plan/targets.py` check_targets | `ML/tests/test_meal_plan.py` test_meal_and_daily_totals_reconcile_and_meet_targets | Targets fetched from the System Backend were met by every stored plan (validator) | None |
| R13 | `ML/dms_ml/meal_plan/contracts.py` NutrientInterval | `Backend/tests/test_gmp_nutrient_honesty.py` test_a_stored_plan_never_turns_an_unreported_nutrient_into_zero<br>`Backend/tests/test_gmp_dms_integration.py` test_s04_missing_height_and_weight_stay_missing | Verified across the System Backend connection (S04) | None |
| R14 | `ML/dms_ml/meal_plan/contracts.py` NutrientSource | `ML/tests/test_meal_replacement.py` test_measured_calculated_and_estimated_values_keep_their_class_through_assessment_and_plan | Stored plans keep the source of each value (41 measured, 73 calculated) | None |
| R15 | `ML/dms_ml/meal_plan/catalogue_candidate.py` | `ML/tests/test_phase3_catalogue_categories.py` test_the_draft_package_is_complete_traceable_and_nothing_is_approved | 39 generic USDA candidate foods; 0 released | None |
| R16 | `ML/dms_ml/meal_plan/templates.py` TemplateRegistry<br>`ML/dms_ml/meal_plan/template_candidate.py` | `ML/tests/test_phase3_catalogue_categories.py` test_the_draft_package_is_complete_traceable_and_nothing_is_approved | 19 drafts: at best 9/63 target combinations; 0/154 with any allergen | None |
| R17 | `Backend/app/routers/gmp_meal_plans.py` _meal_names | None | 0 of 39 foods have an Arabic name. The app can show one if it is sent | None |
| R18 | None | None | Excluded until written permission exists | None |
| R19 | `ML/dms_ml/meal_plan/contracts.py` allergen_verdict<br>`ML/dms_ml/meal_plan/restrictions.py` FoodFilter | `ML/tests/test_meal_plan.py` test_allergic_patient_never_receives_the_allergen<br>`Backend/tests/test_gmp_meal_replacement.py` test_an_allergy_recorded_after_generation_is_applied_to_the_replacement | Backend with engine. Over HTTP the milk-allergy demo patient was refused, so no allergic patient received a plan over HTTP | None |
| R20 | `ML/dms_ml/meal_plan/contracts.py` allergen_verdict<br>`ML/dms_ml/meal_plan/release.py` _allergen_status | `ML/tests/test_meal_replacement.py` test_unknown_allergen_information_is_never_treated_as_safe<br>`Backend/tests/test_gmp_dms_integration.py` test_s03_unreviewed_allergies_and_restrictions_are_never_sent_as_confirmed | Verified across the System Backend connection (S02, S03) | None |
| R21 | `ML/dms_ml/meal_plan/allergen_evidence.py` resolve | `ML/tests/test_per_allergen_eligibility.py` test_a_generated_plan_for_a_peanut_allergic_patient_uses_only_foods_with_peanut_absent | Works with synthetic data only. Real candidate data: 0 of 154 runs | None |
| R22 | `ML/dms_ml/meal_plan/restrictions.py` FoodFilter | `ML/tests/test_meal_plan.py` test_dietary_restriction_requires_confirmed_compatibility | No candidate food has restriction data, so every restricted patient is refused | None |
| R23 | `DMS-Backend/backend/app/services/patient_info.py` GMP_ACCEPT_UNREVIEWED_PATIENT_ALLERGIES | `Backend/tests/test_gmp_dms_integration.py` test_s03_unreviewed_allergies_and_restrictions_are_never_sent_as_confirmed | Tried both ways over HTTP: refused with the default settings, plan generated with both settings on | None |
| R24 | `Backend/app/gmp/meal_plans/identity.py` FirebaseTokenVerifier<br>`Backend/app/gmp/meal_plans/service_auth.py` verify_assertion | `Backend/tests/test_gmp_meal_plans.py` test_patient_isolation<br>`Backend/tests/test_gmp_dms_integration.py` test_s07_unauthorized_requests<br>`Backend/tests/test_gmp_dms_integration.py` test_s08_invalid_expired_and_revoked_tokens<br>`Backend/tests/test_gmp_dms_integration.py` test_s09_wrong_missing_or_replayed_service_assertion | S07 to S09 over HTTP with test tokens | None |
| R25 | `Backend/app/gmp/meal_plans/replacements.py` confirm<br>`ML/dms_ml/meal_plan/replacement.py` assess_replacement | `Backend/tests/test_gmp_meal_replacement.py` test_confirming_activates_a_new_validated_plan_with_one_meal_changed<br>`ML/tests/test_meal_replacement.py` test_validator_rejects_a_plan_where_more_than_one_meal_changed | App client to Backend over HTTP passed with rate limits off; failed with default limits (see R30) | None |
| R26 | `Backend/app/gmp/meal_plans/plan_store.py` commit_state<br>`Backend/app/gmp/meal_plans/orchestrator.py` _commit | `Backend/tests/test_gmp_meal_plans_firestore.py` test_concurrent_plan_requests_never_produce_two_active_plans<br>`Backend/tests/test_gmp_meal_plans_firestore.py` test_threads_racing_for_the_same_revision_exactly_one_wins | Emulator: always one winner, but one test FAILS because some losers get an unexpected error type | None |
| R27 | `Backend/app/gmp/meal_plans/lifecycle.py` _activated<br>`Backend/app/routers/gmp_meal_plans.py` meal_plan_history | `Backend/tests/test_gmp_meal_plans.py` test_replacement_supersedes_and_keeps_history<br>`Backend/tests/test_gmp_meal_replacement.py` test_d2_sequence_replacement_before_the_one_regeneration_then_hold_then_doctor_clearance | Full chain: versions 1 and 2 stayed in history as superseded | None |
| R28 | `Backend/app/routers/gmp_meal_plans.py` request_meal_plan<br>`Backend/app/routers/gmp_meal_plans.py` active_meal_plan | `Backend/tests/test_gmp_meal_plans.py` test_requests_need_a_valid_firebase_token<br>`Backend/tests/test_gmp_meal_plans.py` test_read_endpoints_answer_503_when_the_store_cannot_be_read | App demo flow over HTTP passed. See the connection-reset finding in section 5 | None |
| R29 | `Patient_App/lib/gmp_meal_plan_screen.dart`<br>`Patient_App/lib/gmp_meal_replacement_screen.dart` | `Patient_App/test/gmp_meal_plan_test.dart`<br>`Patient_App/test/gmp_meal_replacement_test.dart` | Demo flow against a local demo Backend. All 14 GMP files match the app | None |
| R30 | `Patient_App/lib/gmp_meal_plan.dart` | None | Replacement flow fails with default limits and shows a generic error | None |
| R31 | `Backend/app/store.py` FirestoreStore<br>`Backend/app/gmp/meal_plans/plan_store.py` stage_plan | `Backend/tests/test_gmp_meal_plans_firestore.py` test_full_plan_round_trip_and_document_sizes<br>`Backend/tests/test_gmp_meal_plans_firestore.py` test_ledger_replay_records_and_lifecycle_survive_a_backend_restart | Emulator only | None |
| R32 | `Backend/app/gmp/meal_plans/backup.py` export_lines<br>`Backend/app/gmp/meal_plans/backup.py` restore | `Backend/tests/test_gmp_backup.py` test_export_restore_round_trip_into_an_empty_store_brings_back_the_same_plans | SQLite and emulator | None |
| R33 | `Backend/Dockerfile` | None | A container definition exists but was never built | None |
| R34 | `Backend/app/main.py` gmp_request_log<br>`Backend/app/routers/gmp_meal_plans.py` _pid | `Backend/tests/test_gmp_production_engineering.py` test_logs_contain_route_templates_and_pseudonymous_ids_only | Logs only; no monitoring or alerts | None |
| R35 | `Backend/app/gmp/meal_plans/preflight.py` check<br>`Backend/app/gmp/meal_plans/release_inputs.py` load_pinned | `Backend/tests/test_gmp_preflight.py` test_each_production_misconfiguration_is_an_error<br>`Backend/tests/test_gmp_release_integrity.py` test_a_wrong_sha256_is_rejected | Builder, startup check and engine agree. With no configuration the check exits 1 | None |
| R36 | `Backend/app/gmp/meal_plans/rate_limit.py` SlidingWindowLimiter | `Backend/tests/test_gmp_production_engineering.py` test_endpoints_answer_429_with_retry_after | App flow passes only with limits off, which is consistent with the limiter acting | None |
| R37 | `Backend/tests/`<br>`ML/tests/` | `Backend/tests/test_gmp_m21_plan_requests.py` test_the_route_only_reads (**fails**) | 2 known failing tests. Installed as documented on Windows, 135 Backend and 186 engine tests fail | None |
| R38 | `Backend/integration/run_dms_integration.py` | `Backend/tests/test_gmp_dms_integration.py` test_s01_complete_patient_bundle_crosses_the_real_connection_and_production_still_refuses | Local harness only | None |
| R39 | `ML/dms_ml/meal_plan/preservation.py` preserve_meal<br>`ML/dms_ml/meal_plan/preservation.py` preservation_options | `ML/tests/test_meal_plan.py` test_a_suitable_confirmed_meal_is_kept_exactly<br>`ML/tests/test_meal_plan.py` test_portion_adjustment_is_preferred_over_substitution | None: no cross-backend test patient has confirmed meals | None |
| R40 | `ML/dms_ml/meal_plan/templates.py` SubstitutionRule<br>`ML/dms_ml/meal_plan/preservation.py` preserve_meal | `ML/tests/test_meal_plan.py` test_one_substitution_is_used_when_no_portion_change_fits<br>`ML/tests/test_meal_plan_generation.py` test_unapproved_substitutions_are_never_used | None: the release builder always writes an empty substitution list | None |
| R41 | None | None | Not in the patient-data contract | None |
| R42 | `ML/dms_ml/meal_plan/assessment.py` slot_configuration_for<br>`ML/dms_ml/meal_plan/contracts.py` SlotConfiguration | `ML/tests/test_meal_plan.py` test_slot_configuration_rules<br>`ML/tests/test_meal_plan_generation.py` test_the_request_slots_come_from_the_patients_own_targets | Only the three-meal structure crossed the System Backend connection | None |
| R43 | `Backend/app/gmp/meal_plans/orchestrator.py` _generate<br>`Backend/app/gmp/meal_plans/plan_store.py` visible_plan | `Backend/tests/test_gmp_meal_plans.py` test_failed_independent_validation_is_never_visible<br>`Backend/tests/test_gmp_meal_plans_firestore.py` test_staged_plan_is_invisible_until_the_state_commit | Full chain returned plans or refusals with reasons; also verified on the emulator | None |
| R44 | `ML/dms_ml/meal_plan/contracts.py` _food_ref | `ML/tests/test_meal_plan.py` test_food_refs_reject_ing_ids_and_unknown_namespaces<br>`ML/tests/test_meal_plan_architecture.py` test_no_synthetic_ing_identifiers_in_the_library | All 25 foods in every stored full-chain plan are usda_fdc references | None |
| R45 | `Patient_App/lib/gmp_patient_info_screen.dart`<br>`Patient_App/lib/gmp_patient_info.dart` | `Patient_App/test/gmp_patient_info_test.dart` | App and System Backend tested separately (System Backend: 39 passed, 1 skipped). Their end-to-end test was not run | None |

In R26, the test `test_threads_racing_for_the_same_revision_exactly_one_wins` **fails**.

### 3.3 Ratings changed from the old matrix

| ID | Old | New | Reason |
|---|---|---|---|
| R06 | Partial | Locally verified | The release path now works from builder to engine. What is missing is configuration, not code |
| R07 | Isolated | Integration verified | The System Backend code is now committed, and 15 of 15 connection tests pass against it |
| R08 | Partial | Locally verified | The calculation is complete and tested in the engine and Backend. It lacks an approved protocol |
| R23 | Missing | Locally verified | The code exists. With both settings on, the refused patient received a plan |
| R26 | Integrated | Locally verified | **Lowered:** one concurrency test fails |
| R37 | Integrated | Locally verified | **Lowered:** two failures, undeclared dependency, no CI |

---

## 4. Recent work, checked in the current code

All items are present in the working tree and their tests passed today, except the one failure noted in item 6.

| # | Item | Code | Tests | Result |
|---|---|---|---|---|
| 1 | Release-input integrity (B2) | `release_inputs.py` load_pinned, used by `preflight.py` and `orchestrator.py` | `test_gmp_release_integrity.py` | **Verified** |
| 2 | Strict JSON for pinned inputs | `catalogue.py` strict_json, called by `load_pinned` and `load_catalogue` | `test_gmp_release_strict_json.py`, `test_meal_plan.py` | **Verified** for catalogue, templates, policy, category rules and target protocol |
| 3 | Unclassified readings do not close an episode (L1) | `lifecycle.py` on_glucose_event | 4 `test_an_unclassified_reading_...` tests | **Verified** |
| 4 | Critical reading measured before a clearance | `lifecycle.py` _before_last_clearance | `test_a_late_critical_reading_from_before_the_clearance_cannot_undo_it` and others | **Technically verified, awaiting clinical approval** |
| 5 | Durable event ledger and retries | `plan_store.py` record_event, event_seen | `test_duplicate_delivery_and_retry_of_a_late_reading_change_nothing` | **Verified.** Ledger entries kept measurement and processing times |
| 6 | Concurrent clearance and events | `orchestrator.py` _commit; `plan_store.py` commit_state | `test_concurrent_clearance_and_old_critical_readings_always_end_cleared` (5 rounds, emulator) | **Verified.** The separate general race test for R26 fails |
| 7 | Doctor permissions (D1) | `gmp_meal_plans.py` clinician routes | `test_the_linked_doctor_sees_the_hold_and_others_cannot`; `test_the_only_doctor_routes_of_the_meal_plan_api_are_hold_view_and_clearance` | **Verified** after the change in section 12 |
| 8 | Exactly one regeneration (D2) | `lifecycle.py` claim_attempt, complete_attempt | `test_concurrent_events_and_claims_allow_exactly_one_attempt` | **Verified** |
| 9 | Plan history kept | `lifecycle.py` _activated | `test_replacement_supersedes_and_keeps_history` | **Verified** |
| 10 | Critical Glucose Hold | `lifecycle.py` on_glucose_event; `replacements.py` _state_problem | `test_still_critical_after_the_attempt_sets_a_hold_and_blocks_generation` | **Verified.** Plan request and replacement both returned 409 |
| 11 | Only a linked doctor clears | `gmp_meal_plans.py` clear_generation_hold; `data_source.py` linked_doctor | `test_doctor_clearance_releases_the_hold_and_generation_resumes` | **Verified.** Unlinked doctor 403, linked doctor cleared |

**D1 observation, now resolved.** The audit found that a linked doctor could also open a read-only assessment preview. The decision was to remove it. See section 12.

---

## 5. Test results from today

All suites ran on copies of the files as they were during the audit. Section 12 has the results after the D1 change. The counts cover different programs and must not be added together.

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| Backend, no emulator | 1,991 | 1 | 147 |
| Engine | 392 | 0 | 7 |
| Engine contract match with the System Backend (2 of those 7 skips) | 2 | 0 | 0 |
| Firestore emulator | 146 | 1 | 0 |
| GMP with the System Backend over HTTP | 15 | 0 | 0 |
| System Backend GMP tests, on a copy | 39 | 0 | 1 |
| Patient app GMP widget tests; analyzer reports no issues | 60 | 0 | 4 |
| Dashboard with the hold page added, on a copy | 407 | 0 | 1 |
| App demo flow, default limits | 1 | 0 | 0 |
| App replacement flow, default limits | 0 | 1 | 0 |
| App replacement flow, limits off | 1 | 0 | 0 |

**Failures**
- **`test_the_route_only_reads`** (Backend): finds no route in the app's route list. It belongs to the older task-plan code. Versions are not pinned, and a newer FastAPI is the likely cause.
- **`test_threads_racing_for_the_same_revision_exactly_one_wins`** (emulator): there was exactly one winner, but some losers get an unexpected error type.
- **Replacement flow with default limits:** the app shows a generic error. It passes with limits off. An earlier audit traced this to the 31st assessment in a minute being refused.

**Documented install on Windows.** Without the undeclared `tzdata` package, the Backend has 135 failures and the engine has 186 failures plus 27 errors. The table above supplies `tzdata` separately.

**Skipped tests.** The 147 Backend skips need the emulator or the second backend, and were covered by the separate runs. The other 5 engine skips need the licensed Bahrain file, a USDA archive or a module that is not in this repository.

**New finding: intermittent connection resets.** Two plan requests for 30 and 90 days to the local demo server ended with "connection reset", in four runs of up to 20 requests each. The server logged no error. In the rerun, repeating the same request ID returned the plan. The cause is **unknown**: it may be specific to Windows or to the test client.

**Full-chain run (local, synthetic).** System Backend over HTTP; GMP called in process:
- The plan was created, a controlled reading was only recorded, and the first critical reading regenerated the plan once.
- The next critical reading set a hold. The plan request and the replacement were both refused.
- An unlinked doctor was refused, and the linked doctor cleared the hold.
- A critical reading measured 5 minutes before the clearance was only recorded, and its resend was treated as a duplicate.
- Plans of 14, 30 and 90 days were created, and 10 days was refused.

This run needed loosened synthetic settings: unknown medications allowed, a meal allowed 7 times a week, and portions up to twice the reference size.

---

## 6. Operational readiness

| Area | State | What is missing |
|---|---|---|
| Production catalogues | Loader works; registry **empty** | Configuration and data: 39 candidate foods, none approved |
| USDA subset | Loader works; production subset **not set**. The 25-food file is marked synthetic test only | Configuration and data |
| Category rule sets | Mechanism works; registry **empty**. 36-cell matrix unapproved | Configuration. Optional: cross-category replacement stays refused |
| Approved adjustment rules | Registry **empty** | **Implementation and clinical rule:** no code changes meals by glucose |
| Production policies | Mechanism works; registry **empty**; 16 of 22 values blank | Configuration and decisions |
| Released target protocols | Calculator works; registry **empty** | Configuration, plus activity level is not collected |
| Production template registries | Mechanism works; registry **empty**; 19 drafts | Configuration and data |
| Release settings | 21 blank: 16 policy values and 5 release fields | Decisions. The builder correctly refuses |
| Glucose events from DMS | GMP receiver works. The DMS sender has **no caller**, and every reading is sent as unclassified | **Implementation** (DMS) and a clinical classification |
| Doctor hold page | Built and tested on a copy; **not installed** in DMS-Backend | Installation and address |
| Sign-in and authorization | Verified with test tokens | A real Firebase sign-in |
| Hosting | **None.** The container was never built, and Docker is not available on this computer | Hosting decision. The documented command uses `backend/`, but the folder is `Backend/`, so it would fail on Linux |
| CI and deployment workflows | **None** in the repository | Implementation |
| Browser or device evidence | **None** from today, and no real-service run at any time | A staging environment and a device |

**Startup check.** With no configuration it correctly exits with 1. Missing release inputs are only a warning, so a service could start and then refuse every plan. That is safe for patients but easy to overlook.

**Meal-plan coverage with the actual candidate foods.** This used synthetic release settings and 63 target combinations of 1,400 to 2,600 kcal. The search was limited to 20,000 steps, below the configured 200,000, so results may be slightly low.

| Tolerance | 7 days | 14 days | 30 days | 90 days |
|---|---|---|---|---|
| ±10% | 0/63 | 0/63 | 0/63 | 0/63 |
| ±15% | 2/63 | 2/63 | 2/63 | 2/63 |
| ±20% | 9/63 | 9/63 | 9/63 | 9/63 |

- With any one of the 14 allergens added to the 11 successful cases, **0 of 154** produced a plan.
- The most common cause was that no meal fitted a slot. Length was not the limit.
- The test allowed frequent repeats, so stricter variety limits would lower these results.

---

## 7. Completion measurements

The denominator is the 45 requirements with a total weight of 94.5.

| Measurement | Calculation | Result |
|---|---|---|
| 1. Verified engineering implementation | Weight × score from section 2 | **64.3% (60.75/94.5)** |
| 2. Requirements with passing tests | Weight of requirements rated locally or integration verified with no failing test. R26 and R37 are excluded | **65.6% (62/94.5)**, or 28 of 45 |
| 3a. Integration readiness | Weight of integration-verified requirements | **38.1% (36/94.5)**, or 16 of 45 |
| 3b. Deployment readiness | Weight of deployment-verified requirements | **0%**, or 0 of 45 |

Status counts: 16 integration verified, 14 locally verified, 11 partially implemented, 4 not implemented. Of the 19 critical requirements, 10 are integration verified.

**How firm is 64.3%?** The arithmetic is exact, but the ratings and the 60% and 30% scores are judgements.

| Variation | Result |
|---|---|
| Old ratings kept for R06, R08 and R23 | 60.8% |
| All old ratings kept for R01 to R38 | 61.2% |
| R08 and R23 removed, as the unfrozen proposal suggested | 64.5% |
| All 45 requirements weighted equally | 61.6% |
| Only R01 to R38: old ratings, then today's | 60.9%, then 64.4% |

**A figure to avoid.** Giving full credit to anything locally tested and half to partial work gives 81.7%. It should **not** be reported as reaching 80%, because it counts work that was never proven across components or with real data.

**Most of the movement is not new functionality.** The step from 60.9% to 64.4% on the original 38 comes from re-rating six requirements, one of them helped by the B2 fix. The total then also includes seven requirements that were not scored before.

**Highest value reachable by engineering alone: 69.9%.** This assumes R26, R30, R37, R39, R40, R42 and R45 all become integration verified. Reaching 80% needs 9.5 more weighted points from decisions, food data or hosting.

**Evidence that would change these figures:** a hosted staging run, real sign-in, a device run, and a released data set.

---

## 8. Ranked next engineering tasks

None of these needs a clinical decision. Effort is relative: small means a few files, medium means several files and new test scenarios. Points are the most that measurement 1 could gain.

| Rank | Task | Impact | Testability | Depends on | Risk | Effort |
|---|---|---|---|---|---|---|
| **1** | **Reproducible, green test baseline:** declare `tzdata`, pin tested versions, fix the route test and the losing-writer error | R26, and part of R37 | High: suites pass from a clean install | Nothing | Low. The error change touches storage code, so check its callers | Small |
| 2 | **More cross-backend scenarios:** confirmed meals, snacks, an allergic patient, and patient-information entry from the app | R39, R42, R45: up to 2.1 points | High, extends the existing harness | Nothing | Low, tests only | Medium |
| 3 | **CI workflow** for Backend, engine and emulator | Completes R37. Tasks 1 and 3 together: up to 1.7 points | High | Task 1; access to the second repository for cross-backend jobs | Low | Small to medium |
| 4 | **Find the cause of the connection resets** | Protects R28 | Medium, intermittent | Nothing | Low | Small |
| 5 | **Store the measurement time of the reading that closes an episode**, without changing behaviour | Makes the open late-reading decision possible | High | Nothing | Medium: changes the stored state format | Small |
| 6 | **Release support for ingredient substitutions** | R40: up to 1.5 points, only once approved rules exist | High with synthetic rules | Nothing to build; rules to use | Medium, safety-relevant | Medium |
| 7 | **Fix the container instructions and build the image** | Prepares R33 | Needs Docker | Docker | Low | Small |

**Ready, but they need your permission to change DMS-Backend:** the "too many requests" message (R30, up to 0.4 points) and installing the doctor hold page.

---

## 9. Unresolved decisions

These are policy questions, not engineering tasks. Nothing here was decided or approved by this audit.

**Glucose**
- The rule for critical readings measured before a doctor's clearance is built but **awaits clinical approval**.
- An older critical reading that arrives after a **normal reading** closed the episode still opens a new episode. This is unresolved.
- The maximum age of a reading and the handling of future-dated readings are unresolved.
- What counts as critical, and whether controlled readings change meals (D7, GL-1).
- Repeated critical and normal readings, a hold set soon after a regeneration, and a hold for a patient without a plan.

**Nutrition and data**
- Target protocol (D4), medication rule (D6), release and policy values.
- Food sources, Arabic names and local dishes (D5). Allergen and dietary evidence.

**Product and operations**
- Unreviewed patient allergies and restrictions (D3).
- Preferences (D8), retention (D9), outcomes (D10), duration advice (D11), optional main meals (D12).
- Hosting (PL-10), Firebase project (PL-07), older DMS routes in this Backend (PL-06).

D codes follow `Documentation/GMP_REMAINING_BLOCKERS.md`. GL and PL codes follow `Audits_And_Reports/GMP_DECISION_REGISTER.md`.

---

## 10. Production blockers

1. No released catalogue, templates or policy.
2. The food library is too small, and no allergic or restricted patient can be served.
3. Targets exist only when a doctor enters them.
4. Unreviewed allergies and restrictions are refused by default.
5. A patient without prescriptions cannot be recorded as taking no medication.
6. No glucose classification and no event delivery, so the critical-glucose protection never runs in practice.
7. The hold page is not installed, so doctors have no screen for clearing a hold.
8. No hosting, staging, CI or real sign-in test.

---

## 11. Engineering completion is not clinical readiness

| Stage | State |
|---|---|
| Implemented | Most components |
| Locally tested | Yes, with two failing tests and one failing app flow |
| Independently verified | Rerun today on copies, by the same assistant that wrote the recent changes. **No separate reviewer has checked it** |
| Integrated | Locally only, with synthetic data |
| Deployed | **No** |
| Clinically approved | **No**: no rule, food, meal, target protocol or threshold |

A higher engineering percentage would not make GMP safe or approved for real patients.

---

## 12. Update: doctor access limited to D1

**Decision confirmed on 29 December 2026.** In GMP, a doctor can do exactly three things:

1. View the active Critical Glucose Hold.
2. View the hold history.
3. Clear the hold, only when linked to the patient and authorized.

### What was found

| Doctor surface | Where it was | Now |
|---|---|---|
| Assessment preview | GMP Backend route only. No dashboard page, menu item or DMS-Backend file used it | Removed (404) |
| Plan and meal-replacement history | GMP Backend route, and a table on the hold page | Removed (404), with its table, API call and texts |
| Active hold and hold history | GMP Backend route and the hold page | Kept |
| Clear the hold | GMP Backend route and the hold page | Kept, authorization unchanged |

The second row was not named in the audit. It was removed because D1 allows exactly three functions and excludes meal-plan and replacement review.

### What was preserved

- All assessment, nutrition, allergy, glucose, generation and validation logic. No engine file changed.
- The patient's own assessment, plan, history and replacement records.
- The function that assesses a stored snapshot (`assess_snapshot_for_clinician` in `orchestrator.py`). It is still tested, but no route calls it, so it is currently unused.

### Files changed

- `Backend/app/routers/gmp_meal_plans.py`: two routes removed.
- `Backend/app/gmp/meal_plans/orchestrator.py`: description text only.
- `Backend/DEPLOYMENT.md`: audit-log description.
- `Backend/tests/`: `test_gmp_assessment.py`, `test_gmp_production_engineering.py`, `test_gmp_meal_replacement.py`.
- `Doctor_Hold_Dashboard/doctor_dashboard/js/`: `pages/gmp-hold.js`, `ui/gmp-hold-ui.js`, `data/gmp-clinician.js`.
- `Doctor_Hold_Dashboard/doctor_dashboard/tests/`: `gmp-hold.test.js`, `gmp-hold-contract.test.js`, `fixtures/gmp_clinician_contract.json`.
- `Doctor_Hold_Dashboard/patches/gmp_hold_dashboard_integration.patch`: 16 unused texts removed in each language.
- Documents: `README.md`, `Doctor_Hold_Dashboard/README.md`, `Documentation/GMP_SCOPE_RECONCILIATION_AUDIT.md` and this report.

### Test evidence after the change

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| Backend, no emulator | 1,995 | 1 | 148 |
| Engine | 392 | 0 | 7 |
| Firestore emulator | 147 | 1 | 0 |
| GMP with the System Backend over HTTP | 15 | 0 | 0 |
| Dashboard with the hold page added, on a copy | 407 | 0 | 1 |

- The two failures are the same two as in section 5.
- **The exposure was real:** on the old code, the new access tests fail because a linked doctor receives a successful answer from both removed routes.
- **Full-chain check:** both removed routes answered 404 to a linked and an unlinked doctor. The linked doctor could view and clear the hold, and the unlinked doctor got 403 for both. Plan generation, refusals and the hold rules gave the same results as before.

### Effect on the measurements

None: 64.3%, 65.6% and 38.1% stand. No requirement in the matrix covers this restriction separately, and no rating depended on the removed routes.

### Remaining limits

- **DMS-Backend has its own doctor page**, `doctor_dashboard/review.html` ("Clinical review"). It handles nutrition-target approval and allergy and restriction review through the System Backend, not through GMP. It was not changed. Removing it would need a change in DMS-Backend and depends on decisions D3 and D4, because today only a doctor can enter targets.
- The hold page is still not installed in DMS-Backend and has not been run in a browser.
- The older task-plan and doctor-link routes in this Backend remain (decision PL-06). They do not serve the assessment preview or meal plans of the current system.
