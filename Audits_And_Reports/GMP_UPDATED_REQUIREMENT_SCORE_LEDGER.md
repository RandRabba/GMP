# GMP: updated requirement score ledger

30 December 2026, after the local score improvement task. All evidence uses synthetic data.

**Note on four more lunch, dinner and snack drafts, 2 January 2027: no score changed.** With synthetic approvals, all 14 allergies and both tested pairs now get a 7-day plan. Nothing is approved. The evidence and its limits are in section 13.

**Note on plans for patients with an allergy, 2 January 2027: no score changed.** GMP has allergen evidence for the 15 added foods, four more draft meals, a new plan after a changed allergy, and no fava beans. Nothing is approved, and the app and DMS do not use the new plan yet. The evidence and its limits are in section 12.

**Note on the first tests on a real phone, 2 January 2027: no score changed.** The whole app ran on one Android phone against local test servers, with a test sign-in and synthetic data. R38 stays at 30%. The evidence and its limits are in section 10.

**Note on the allergy notice, 1 January 2027: no score changed.** When the patient's allergies change after a plan was made, the app now hides the meals. This is merged in GMP (`db785b1`) and in DMS (`fd4c18e`). The tests and their limits are in section 9.

**Update after the first hosted run, 31 December 2026: R33 changes from 0% to 60% declared (+1.2 points) and to 30% conservative (+0.6 points).** GMP and a DMS test copy ran for a short time on Render Free with synthetic accounts: 15 PASS, 0 FAIL, and only `isolation` NOT RUN, because nothing is clinically released. No other score, no weight and no rule changed. Both services were deleted afterwards. The evidence and its limits are in section 8.

**Rating rule for R33, recorded on 30 December 2026 BEFORE any hosted run:** section 7. At that time R33 was 0% and nothing was hosted.

**Update after the merge of the food preferences screen in DMS, 30 December 2026: R41 changes from 30% to 60% in both scores (+0.3 points each).** The screen is in DMS commit `b7ad1d5`, and GMP was tested against that commit on one computer. No other score, no weight and no rule changed. It is not 100%: no catalogue is released, and the function is off. **CI against `b7ad1d5` is green:** [GitHub Actions run 52859088987](https://github.com/RandRabba/GMP/actions/runs/52859088987) (CI run 13), commit `e352174`: all 9 jobs green (reported by the project owner). The evidence is in section 6.

**Update after the Arabic names and the food preferences screen, 30 December 2026: R17 changes from 30% to 60% (+0.6 points). R41 stays at 30% in the declared score until its screen is merged in DMS, as R30 did; its conservative rating changes from 0% to 30% (+0.3 points).** No other score, no weight and no rule changed. No catalogue was released, and DMS did not contain the screen at that time. The reasons and the evidence are in section 6.

**Update after the merge of the app change in DMS, 30 December 2026: R30 changes from 30% to 100% (+0.35 points).** Proven: the merged app (DMS commit `9140bfb`) against a local GMP server with the default limits, with synthetic data. The evidence is in section 5. **CI for this change is green:** [GitHub Actions run 52808451275](https://github.com/RandRabba/GMP/actions/runs/52808451275) (CI run 6), commit `b48808d`: all 9 jobs, including the patient app job with this test, in 4m 27s. A physical phone and a hosted server were not tested.

**Update after the tests on a real Firestore project, 30 December 2026: R31 changes from 60% to 100% (+1.2 points).** No other score, weight or rule changed. The evidence, with both runs, is in section 4. **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**

**Update after the first green CI run, 30 December 2026: R37 changes from 60% to 100% (+0.8 points).** Evidence: [GitHub Actions run 52766873999](https://github.com/RandRabba/GMP/actions/runs/52766873999), commit `2c5ce69`: all 9 jobs green (result reported by the project lead). **15 worksheet tests were skipped in that run**, because `openpyxl` was not installed. **The later changes are covered by a second run:** [GitHub Actions run 52782371084](https://github.com/RandRabba/GMP/actions/runs/52782371084) (CI run 4), commit `5c7bdf2`: all 9 jobs green. That commit contains them: `openpyxl` is installed for the 15 worksheet tests, the storage failure tests also cover `update`, and the access rule tests are part of CI. The number of skipped tests in that run was not read from its log.

**Update after the 80% sprint, 30 December 2026: all 45 scores and both totals are unchanged.** Five defects were fixed in R25, R26, R27, R28, R31, R36 and R37 (`GMP_80_PERCENT_COMPLETION_SPRINT_REPORT.md`). For R23, only the answers (a) and (c) to decision D3 are built; (b) needs a change in DMS.

| | Points of 94.5 | Percent |
|---|---|---|
| **Declared, now** | **73.00** | **77.2%** |
| **Conservative, now** | **70.10** | **74.2%** |
| Missing to 75% (declared) | 0: 2.125 above it | |
| Missing to 75% (conservative) | 0.775 | |
| Missing to 80% (declared) | 2.60 | |
| Requirements with passing tests (60% or more, declared) | 77.5 | 82.0% (37 of 45) |
| Integration verified (100%, declared; unchanged) | 53.5 | 56.6% (26 of 45) |
| History: declared, after the merge of the R41 screen and before the hosted run of R33 | 71.80 | 76.0% |
| History: conservative, at the same time | 69.50 | 73.5% |
| History: declared, after the update of R17 and before the merge of the R41 screen | 71.50 | 75.7% |
| History: conservative, at the same time | 69.20 | 73.2% |
| History: declared, after the R30 evidence and before the update of R17 and R41 | 70.90 | 75.0% |
| History: conservative, at the same time | 68.30 | 72.3% |
| History: declared, after the R31 evidence and before the R30 evidence | 70.55 | 74.7% |
| History: conservative, at the same time | 67.95 | 71.9% |
| History: declared, after the CI evidence and before the R31 evidence | 69.35 | 73.4% |
| History: conservative, at the same time | 66.75 | 70.6% |
| History: declared, before the CI evidence | 68.55 | 72.5% |
| History: conservative, before the CI evidence | 65.95 | 69.8% |

- **Rubric (unchanged):** 100% proven on this computer across the real components, 60% built and locally verified, 30% an essential part is missing, 0% absent.
- **Weights:** critical 3, high 2, medium 1, low 0.5.
- **The conservative score is lower in five rows:** R11, R32, R33, R34 and R40. The reasons are in `GMP_INDEPENDENT_VERIFICATION_REPORT.md`, section 2; for R33 in section 7 below. R41 is now 60% in both scores (section 6 below).

## 1. All 45 requirements

The five status columns are separate on purpose. **"Invented values only"** means that the real components worked together, but with values that nobody approved. **Deployed is "No" everywhere:** nothing is hosted now. The GMP service ran once for a short time as a test (R33, section 8), and those services were deleted.

| ID | Requirement | Weight | Declared | Points | Conservative | Implemented | Locally tested | Integration tested | Approved | Deployed |
|---|---|---|---|---|---|---|---|---|---|---|
| R01 | Complete plans for 7, 14, 30 and 90 days for a real patient | 3 | 60% | 1.8 | 60% | Yes | Yes | Invented values only | Not given | No |
| R02 | Refuse other durations | 0.5 | 100% | 0.5 | 100% | Yes | Yes | Yes | Not needed | No |
| R03 | Independent validation of every plan | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R04 | Personal portion sizes within limits | 2 | 60% | 1.2 | 60% | Yes | Yes | Invented values only | Not given | No |
| R05 | Meal variety | 1 | 60% | 0.6 | 60% | Yes | Yes | Invented values only | Not given | No |
| R06 | Real patients without an approval step | 3 | 60% | 1.8 | 60% | Yes | Yes | Invented values only | Not given | No |
| R07 | Patient data from the System Backend | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R08 | Use age, sex, height, weight, BMI | 2 | 60% | 1.2 | 60% | Yes | Yes | Invented values only | Not given | No |
| R09 | Use medications | 1 | 30% | 0.3 | 30% | Partly | Partly | No | Not given | No |
| R10 | Use glucose readings and patterns | 2 | 30% | 0.6 | 30% | Partly | Partly | Injected events only | Not given | No |
| R11 | Nutrition targets without a doctor | 3 | 60% | 1.8 | 30% | Yes | Yes | Invented values only | Not given | No |
| R12 | Plans respect the targets | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R13 | Missing values never become zero | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R14 | Measured, calculated or estimated values stay labelled | 1 | 100% | 1 | 100% | Yes | Yes | Yes | Not needed | No |
| R15 | A food database adequate for real patients | 3 | 30% | 0.9 | 30% | Partly | Partly | No | Not given | No |
| R16 | Enough meals for 90 days and for restricted patients | 3 | 30% | 0.9 | 30% | Partly | Partly | No | Not given | No |
| R17 | Meal and food names in Arabic and English | 2 | 60% | 1.2 | 60% | Yes | Yes | Real names, synthetic release | Names: project lead (D5-2) | No |
| R18 | Bahrain Food Composition Database | 1 | 30% | 0.3 | 30% | Partly | Partly | No | No licence | No |
| R19 | A known allergen is never offered | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R20 | Unknown allergen information is never "safe" | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R21 | Allergic patients receive plans | 3 | 30% | 0.9 | 30% | Partly | Partly | No | Not given | No |
| R22 | Restrictions honoured; restricted patients receive plans | 2 | 30% | 0.6 | 30% | Partly | Partly | Invented values only | Not given | No |
| R23 | Patient-entered allergies usable without review | 3 | 60% | 1.8 | 60% | Yes | Yes | Yes, both settings | Not given (D3) | No |
| R24 | Patient isolation and sign-in | 3 | 100% | 3 | 100% | Yes | Yes | Yes, test sign-in | Not needed | No |
| R25 | Replace exactly one meal, re-validated | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R26 | Concurrent requests: one winner | 2 | 100% | 2 | 100% | Yes | Yes | Yes, emulator | Not needed | No |
| R27 | Plan history kept | 2 | 100% | 2 | 100% | Yes | Yes | Yes | Not needed | No |
| R28 | GMP API | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R29 | App shows plans and replacement | 3 | 100% | 3 | 100% | Yes | Yes | Yes, test sign-in | Not needed | No |
| R30 | App handles "too many requests" | 0.5 | 100% | 0.5 | 100% | Yes | Yes | Yes | Not needed | No |
| R31 | Firestore storage | 3 | 100% | 3 | 100% | Yes | Yes | Yes, real test project | Not needed | No |
| R32 | Backup and restore | 1 | 100% | 1 | 60% | Yes | Yes | Yes | Not needed | No |
| R33 | Deployment (hosting, address, secrets) | 2 | 60% | 1.2 | 30% | Yes | Yes | Short hosted test, nothing released | Not needed | No: test services deleted |
| R34 | Logging and monitoring | 1 | 100% | 1 | 60% | Yes | Yes | Yes | Not needed | No |
| R35 | Configuration checks | 0.5 | 100% | 0.5 | 100% | Yes | Yes | Yes | Not needed | No |
| R36 | Rate limiting | 1 | 100% | 1 | 100% | Yes | Yes | Yes | Not needed | No |
| R37 | Automated tests | 2 | 100% | 2 | 100% | Yes | Yes | Yes (GitHub Actions) | Not needed | No |
| R38 | End-to-end with real services | 2 | 30% | 0.6 | 30% | Partly | Partly | Local only | Not needed | No |
| R39 | Keep the patient's own meals | 2 | 100% | 2 | 100% | Yes | Yes | Yes | Not needed | No |
| R40 | Substitute an unsafe or unsuitable ingredient | 2 | 60% | 1.2 | 30% | Yes | Yes | Invented values only | Not given | No |
| R41 | Food preferences | 1 | 60% | 0.6 | 60% | Yes; off by default | Yes | Synthetic release, merged app | Project lead (D8) | No |
| R42 | Meal slots per patient | 1 | 100% | 1 | 100% | Yes | Yes | Yes | Not needed | No |
| R43 | Visible only after validation | 3 | 100% | 3 | 100% | Yes | Yes | Yes | Not needed | No |
| R44 | Real food references only | 1 | 100% | 1 | 100% | Yes | Yes | Yes | Not needed | No |
| R45 | Patient information entry | 2 | 100% | 2 | 100% | Yes | Yes | Yes | Not needed | No |

## 2. The 19 open requirements, largest gain first

R37 left this list on 30 December 2026: its evidence, "All jobs green", now exists for commit `2c5ce69`. R31 left it on the same day: 15 passed on a real non-production Firestore project (section 4). R30 left it on the same day: the merged app passed against the default limits (section 5).

**The points are estimates:** the most a row can still earn if its last column is achieved. None of these rows can be completed inside GMP alone.

| ID | Requirement | Points left | Exactly what is missing | Possible locally? | Needs | Evidence that would complete it |
|---|---|---|---|---|---|---|
| R15 | A food database adequate for real patients | 2.1 | Approved foods, including local ones (D5) | No | Data, clinical | A released food list |
| R16 | Enough meals for 90 days and for restricted patients | 2.1 | Many more meals with confirmed amounts | No | Data, clinical | Plans for all durations and restricted patients from released meals |
| R21 | Allergic patients receive plans | 2.1 | Allergen evidence for enough foods | No | Data | A plan for an allergic patient from released foods (0 of 154 runs today) |
| R10 | Use glucose readings and patterns | 1.4 | A definition of a critical reading (D7); the event from DMS | No | Clinical, DMS | A real DMS event that changes or stops a plan |
| R22 | Restrictions honoured; restricted patients receive plans | 1.4 | Restriction data for the foods | No | Data | A plan for a restricted patient from released foods |
| R38 | End-to-end with real services | 1.4 | Hosting, real sign-in, a phone | No | External | One synthetic patient completes the flow on a phone |
| R01 | Complete plans for 7, 14, 30 and 90 days for a real patient | 1.2 | A release with approved values; enough meals for 90 days | No | Clinical, data | A validated 90-day plan from the approved release |
| R06 | Real patients without an approval step | 1.2 | 21 release values, a named reviewer, a registered release | No | Clinical | A real release accepted by the start check and used for a plan |
| R11 | Nutrition targets without a doctor | 1.2 | An approved target protocol (D4) | No | Clinical, DMS | A plan without any targets entered by a doctor, from the approved protocol |
| R23 | Patient-entered allergies usable without review | 1.2 | Decision D3 | No | Doctor, project lead | The existing tests, with the chosen setting |
| R04 | Personal portion sizes within limits | 0.8 | 6 approved portion values | No | Clinical | The integrated plan test with the approved values |
| R08 | Use age, sex, height, weight, BMI | 0.8 | An approved target protocol; the activity level | No | Clinical, DMS | Targets from the approved protocol, across both backends |
| R17 | Meal and food names in Arabic and English | 0.8 | A released catalogue. The names are ready: 39 of 39 foods, 19 of 19 meals | No | The release decisions | The app shows released Arabic names |
| R40 | Substitute an unsafe or unsuitable ingredient | 0.8 | Decision U-1 to U-4; approved rules | No | Clinical, project lead | The existing tests, with an approved rule |
| R33 | Deployment (hosting, address, secrets) | 0.8 | A released catalogue: without it the check `isolation` has no plan to try. The test services were deleted, so a new hosted run is needed too | No | The release decisions, then external | `Backend/integration/staging_check.py` against the hosted service: exit status 0, 16 PASS (section 7) |
| R09 | Use medications | 0.7 | A medication rule (D6); a way to state "none" | No | Clinical, DMS | Both cases across both backends |
| R18 | Bahrain Food Composition Database | 0.7 | The licence and the data | No | Licence | A plan with foods of the real database |
| R41 | Food preferences | 0.4 | A released catalogue, and the function switched on. The screen is merged in DMS | No | The release decisions | A patient's choices order a plan made from the released catalogue |
| R05 | Meal variety | 0.4 | 2 approved variety values | No | Clinical, project lead | The same test with the approved values |

## 3. Code and tests per requirement

| ID | Code | Tests |
|---|---|---|
| R01 | `ML/dms_ml/meal_plan/generator.py` generate_meal_plan<br>`ML/dms_ml/meal_plan/builder.py` build_days | `ML/tests/test_meal_plan.py` test_every_supported_duration_gives_a_complete_validated_plan<br>`Backend/tests/test_gmp_meal_plans.py` test_valid_bundle_gives_a_stored_visible_validated_plan<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_h4_every_longer_plan_is_complete_validated_and_read_back (14, 30 and 90 days). Synthetic release |
| R02 | `Backend/app/routers/gmp_meal_plans.py` _duration | `ML/tests/test_meal_plan.py` test_unsupported_durations_are_refused_by_the_contract<br>Refused over HTTP (10 days: 422) |
| R03 | `ML/dms_ml/meal_plan/validator.py` validate_plan<br>`ML/dms_ml/meal_plan/validator.py` verify_meal_plan | `ML/tests/test_meal_plan_validator.py` test_the_unchanged_plan_passes_every_check<br>`ML/tests/test_plan_corruption.py` test_no_single_changed_value_passes<br>`Backend/tests/test_gmp_meal_plans.py` test_failed_independent_validation_is_never_visible<br>Every plan stored by the cross-backend tests was validated first |
| R04 | `ML/dms_ml/meal_plan/portions.py` fit_template_variants | `ML/tests/test_meal_replacement.py` test_different_approved_targets_give_different_portions_of_the_same_meal<br>`ML/tests/test_meal_plan_validator.py` test_portion_outside_permitted_scale<br>Cross-backend plans with synthetic limits |
| R05 | `ML/dms_ml/meal_plan/builder.py` _rank | `ML/tests/test_meal_plan.py` test_variety_rule_is_respected<br>`ML/tests/test_meal_plan_validator.py` test_variety_violation<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_h4_every_longer_plan_is_complete_validated_and_read_back: the limit holds in every 7 days, with a loosened synthetic value |
| R06 | `ML/dms_ml/meal_plan/release.py` build_release<br>`Backend/app/gmp/meal_plans/orchestrator.py` production_engine_config<br>`Backend/app/gmp/meal_plans/release_inputs.py` load_pinned | `Backend/tests/test_gmp_released_configuration.py` test_a_released_configuration_generates_production_plans_without_any_approval<br>`Backend/tests/test_gmp_release_integrity.py` test_the_unchanged_official_release_is_accepted_by_preflight_and_engine<br>The official release builder with synthetic settings feeds the cross-backend tests. No approval step exists |
| R07 | `Backend/app/gmp/meal_plans/data_source.py` SystemBackendClient | `Backend/tests/test_gmp_dms_integration.py` test_s01_complete_patient_bundle_crosses_the_real_connection_and_production_still_refuses<br>`Backend/tests/test_gmp_dms_integration.py` test_s10_dms_unavailable_or_slower_than_the_timeout<br>Every cross-backend test uses this connection to the actual System Backend code |
| R08 | `ML/dms_ml/meal_plan/target_protocol.py` calculate_targets<br>`ML/dms_ml/meal_plan/target_protocol.py` resting_energy | `ML/tests/test_target_protocol.py` test_published_equations_and_bmi_are_computed_exactly<br>`Backend/tests/test_gmp_calculated_targets.py` test_a_plan_is_generated_from_calculated_targets_and_records_them<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_h1_age_sex_height_weight_and_bmi_decide_the_targets_without_a_doctor, test_h2_missing_or_declined_information_gives_no_targets_and_no_plan. Synthetic protocol |
| R09 | `ML/dms_ml/meal_plan/eligibility.py` check_eligibility | `ML/tests/test_meal_plan.py` test_active_medication_blocks_when_no_rule_is_approved<br>"No prescription" reaches GMP as "not collected", which strict settings refuse |
| R10 | `Backend/app/gmp/meal_plans/lifecycle.py` on_glucose_event<br>`ML/dms_ml/meal_plan/glucose.py` glucose_context<br>`Backend/app/gmp/meal_plans/orchestrator.py` run_pending_regeneration | `Backend/tests/test_gmp_meal_plans.py` test_first_critical_event_is_accepted_fast_and_regenerates_once_atomically<br>`Backend/tests/test_gmp_meal_plans.py` test_still_critical_after_the_attempt_sets_a_hold_and_blocks_generation<br>`Backend/tests/test_gmp_storage_failures.py` test_a_change_survives_the_failure_of_any_storage_operation<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_f6_a_repeated_glucose_event_counts_once_and_failures_do_not_clear_the_hold. Events were injected; DMS does not send any |
| R11 | `ML/dms_ml/meal_plan/target_protocol.py` with_plan_targets<br>`Backend/app/gmp/meal_plans/orchestrator.py` with_targets<br>`ML/dms_ml/meal_plan/target_protocol.py` MacronutrientRule<br>`ML/scripts/build_target_protocol.py` protocol_from | `Backend/tests/test_gmp_calculated_targets.py` test_missing_patient_data_means_no_targets_and_a_clear_refusal<br>`ML/tests/test_target_protocol.py` test_protein_and_fat_rules_change_the_plan_and_hold_on_every_day, test_approved_settings_become_a_file_that_is_used_only_after_its_registration<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_h1_age_sex_height_weight_and_bmi_decide_the_targets_without_a_doctor, test_h3_a_replacement_keeps_the_calculated_targets_and_new_weight_counts_from_then_on, test_h6_approved_protein_and_fat_rules_reach_the_plan_through_the_protocol_file. Synthetic protocol |
| R12 | `ML/dms_ml/meal_plan/validator.py` _check<br>`ML/dms_ml/meal_plan/targets.py` check_targets | `ML/tests/test_meal_plan.py` test_meal_and_daily_totals_reconcile_and_meet_targets<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_b1_a_snack_slot_is_planned_within_its_targets_and_read_back |
| R13 | `ML/dms_ml/meal_plan/contracts.py` NutrientInterval | `Backend/tests/test_gmp_nutrient_honesty.py` test_a_stored_plan_never_turns_an_unreported_nutrient_into_zero<br>`Backend/tests/test_gmp_dms_integration.py` test_s04_missing_height_and_weight_stay_missing<br>`Backend/tests/test_gmp_dms_integration.py` test_s04_missing_height_and_weight_stay_missing |
| R14 | `ML/dms_ml/meal_plan/contracts.py` NutrientSource | `ML/tests/test_meal_replacement.py` test_measured_calculated_and_estimated_values_keep_their_class_through_assessment_and_plan<br>Kept in every stored cross-backend plan; `Backend/tests/test_gmp_cross_backend_scenarios.py` test_a7_estimated_portions_are_kept_only_when_the_policy_accepts_them |
| R15 | `ML/dms_ml/meal_plan/catalogue_candidate.py` | `ML/tests/test_phase3_catalogue_categories.py` test_the_draft_package_is_complete_traceable_and_nothing_is_approved<br>39 generic USDA candidate foods; 0 released |
| R16 | `ML/dms_ml/meal_plan/templates.py` TemplateRegistry<br>`ML/dms_ml/meal_plan/template_candidate.py` | `ML/tests/test_phase3_catalogue_categories.py` test_the_draft_package_is_complete_traceable_and_nothing_is_approved<br>19 drafts: at best 9/63 target combinations; 0/154 with any allergen |
| R17 | `Backend/app/routers/gmp_meal_plans.py` _meal_names<br>`Backend/app/gmp/meal_plans/library.py` shown_arabic_name<br>`ML/dms_ml/meal_plan/release.py` build_release | `Backend/tests/test_gmp_released_configuration.py` test_released_arabic_names_reach_the_patient_with_the_plan_and_the_meal_choices<br>`ML/tests/test_release.py` test_a_wrong_arabic_name_refuses_the_release<br>`Backend/integration/gmp_live_screens_test.dart`: the plan screen in Arabic and English, placeholder names<br>`ML/tests/test_arabic_names.py`: the 58 real names<br>`Backend/tests/test_gmp_released_configuration.py` test_the_projects_own_arabic_names_reach_the_patient_and_the_list_of_foods<br>`Backend/integration/gmp_food_preferences_live_test.dart`: the real names in the app |
| R18 | `ML/dms_ml/meal_plan/catalogue_source.py` source_records<br>`ML/dms_ml/meal_plan/catalogue_publish.py` publish | `ML/tests/test_food_catalogue.py` test_bahrain_shaped_records_become_a_validated_plan_of_bahrain_foods, test_an_allergen_recorded_for_a_bahrain_food_keeps_it_out_of_the_plan, test_a_different_file_is_refused<br>Engine only, with invented records in the format of the database. The actual database was not used: no licence |
| R19 | `ML/dms_ml/meal_plan/contracts.py` allergen_verdict<br>`ML/dms_ml/meal_plan/restrictions.py` FoodFilter | `ML/tests/test_meal_plan.py` test_allergic_patient_never_receives_the_allergen<br>`Backend/tests/test_gmp_meal_replacement.py` test_an_allergy_recorded_after_generation_is_applied_to_the_replacement<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_c2_a_reviewed_allergy_reaches_the_engine_and_only_verified_foods_are_planned, test_c7_an_allergy_entered_after_the_plan_stops_a_replacement |
| R20 | `ML/dms_ml/meal_plan/contracts.py` allergen_verdict<br>`ML/dms_ml/meal_plan/release.py` _allergen_status | `ML/tests/test_meal_replacement.py` test_unknown_allergen_information_is_never_treated_as_safe<br>`Backend/tests/test_gmp_dms_integration.py` test_s03_unreviewed_allergies_and_restrictions_are_never_sent_as_confirmed<br>`Backend/tests/test_gmp_dms_integration.py` test_s02_missing_allergy_confirmation; `Backend/tests/test_gmp_cross_backend_scenarios.py` test_c3_the_patients_own_meals_with_an_unsafe_or_unverified_food_are_not_used |
| R21 | `ML/dms_ml/meal_plan/allergen_evidence.py` resolve | `ML/tests/test_per_allergen_eligibility.py` test_a_generated_plan_for_a_peanut_allergic_patient_uses_only_foods_with_peanut_absent<br>Works with synthetic data only. Real candidate data: 0 of 154 runs |
| R22 | `ML/dms_ml/meal_plan/restrictions.py` FoodFilter | `ML/tests/test_meal_plan.py` test_dietary_restriction_requires_confirmed_compatibility<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_c5_a_restriction_without_evidence_blocks_the_plan, test_h5_a_restricted_patient_receives_a_plan_of_foods_confirmed_for_the_restriction. Synthetic data; no candidate food has real restriction data |
| R23 | `DMS-Backend/backend/app/services/patient_info.py` GMP_ACCEPT_UNREVIEWED_PATIENT_ALLERGIES | `Backend/tests/test_gmp_dms_integration.py` test_s03_unreviewed_allergies_and_restrictions_are_never_sent_as_confirmed<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_c1_an_allergy_the_doctor_has_not_reviewed_blocks_the_plan. test_c1b_with_the_setting_on_an_unreviewed_allergy_is_used_and_still_protects_the_patient |
| R24 | `Backend/app/gmp/meal_plans/identity.py` FirebaseTokenVerifier<br>`Backend/app/gmp/meal_plans/service_auth.py` verify_assertion | `Backend/tests/test_gmp_meal_plans.py` test_patient_isolation<br>`Backend/tests/test_gmp_meal_plans.py` test_an_account_id_that_gmp_cannot_store_is_refused_clearly_and_nothing_is_stored<br>`Backend/tests/test_gmp_dms_integration.py` test_s07_unauthorized_requests<br>`Backend/tests/test_gmp_dms_integration.py` test_s08_invalid_expired_and_revoked_tokens<br>`Backend/tests/test_gmp_dms_integration.py` test_s09_wrong_missing_or_replayed_service_assertion<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_d3_only_the_patient_and_the_linked_doctor_can_enter_or_read, test_e1_only_the_linked_doctor_views_and_clears_the_hold; test tokens |
| R25 | `Backend/app/gmp/meal_plans/replacements.py` confirm<br>`ML/dms_ml/meal_plan/replacement.py` assess_replacement | `Backend/tests/test_gmp_meal_replacement.py` test_confirming_activates_a_new_validated_plan_with_one_meal_changed<br>`ML/tests/test_meal_replacement.py` test_validator_rejects_a_plan_where_more_than_one_meal_changed<br>`Backend/tests/test_gmp_storage_failures.py` test_a_change_survives_the_failure_of_any_storage_operation<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_b5_a_snack_is_replaced_by_another_snack_and_nothing_else_changes; `Backend/integration/gmp_live_screens_test.dart` |
| R26 | `Backend/app/gmp/meal_plans/plan_store.py` commit_state<br>`Backend/app/gmp/meal_plans/orchestrator.py` _commit | `Backend/tests/test_gmp_meal_plans_firestore.py` test_concurrent_plan_requests_never_produce_two_active_plans<br>`Backend/tests/test_gmp_meal_plans_firestore.py` test_threads_racing_for_the_same_revision_exactly_one_wins<br>`Backend/tests/test_gmp_storage_failures.py` test_plans_replacements_critical_readings_and_clearances_at_the_same_time<br>`Backend/tests/test_gmp_commit_contention.py`<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_f5_requests_at_the_same_time_leave_one_active_plan. Emulator: every worker with its own Firestore client |
| R27 | `Backend/app/gmp/meal_plans/lifecycle.py` _activated<br>`Backend/app/routers/gmp_meal_plans.py` meal_plan_history | `Backend/tests/test_gmp_meal_plans.py` test_replacement_supersedes_and_keeps_history<br>`Backend/tests/test_gmp_random_histories.py` test_a_random_history_follows_the_documented_rules<br>`Backend/tests/test_gmp_meal_replacement.py` test_d2_sequence_replacement_before_the_one_regeneration_then_hold_then_doctor_clearance<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_e3_removed_doctor_routes_stay_removed_and_patient_functions_work |
| R28 | `Backend/app/routers/gmp_meal_plans.py` request_meal_plan<br>`Backend/app/routers/gmp_meal_plans.py` active_meal_plan | `Backend/tests/test_gmp_meal_plans.py` test_requests_need_a_valid_firebase_token<br>`Backend/tests/test_gmp_meal_plans.py` test_read_endpoints_answer_503_when_the_store_cannot_be_read<br>`Backend/tests/test_gmp_storage_failures.py` test_a_client_that_disconnects_gets_the_same_plan_by_repeating_the_request, test_impatient_repeats_while_the_first_request_still_runs_create_one_plan, test_a_view_or_check_answers_503_when_any_storage_operation_fails<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_f4_the_same_request_twice_is_one_plan |
| R29 | `Patient_App/lib/gmp_meal_plan_screen.dart`<br>`Patient_App/lib/gmp_meal_replacement_screen.dart` | `Patient_App/test/gmp_meal_plan_test.dart`<br>`Patient_App/test/gmp_meal_replacement_test.dart`<br>`Backend/integration/gmp_device_test.dart`: the whole app on an Android virtual device with both backends; `Backend/integration/gmp_live_screens_test.dart`. No physical phone, no real sign-in |
| R30 | `Patient_App/lib/gmp_meal_plan.dart` GmpRateLimited<br>`Patient_App/lib/gmp_errors.dart` gmpErrorText, gmpBlockedUntil | `Patient_App/test/gmp_rate_limit_test.dart` (8 tests, fake answers)<br>`Backend/integration/gmp_rate_limit_live_test.dart` (2 tests: the real app code and a local GMP server with the default limits) |
| R31 | `Backend/app/store.py` FirestoreStore<br>`Backend/app/gmp/meal_plans/plan_store.py` stage_plan | `Backend/tests/test_gmp_meal_plans_firestore.py` test_full_plan_round_trip_and_document_sizes<br>`Backend/tests/test_gmp_meal_plans_firestore.py` test_ledger_replay_records_and_lifecycle_survive_a_backend_restart<br>`Backend/tests/test_gmp_storage_failures.py` test_a_change_survives_the_failure_of_any_storage_operation<br>`Backend/tests/test_gmp_firestore_real_project.py`: 15 passed on the real test project `gmp-verification-test` (section 4). All other storage and cross-backend tests: emulator or SQLite only |
| R32 | `Backend/app/gmp/meal_plans/backup.py` export_lines<br>`Backend/app/gmp/meal_plans/backup.py` restore<br>`Backend/app/gmp/meal_plans/backup.py` ownership_problems<br>`Backend/app/gmp/meal_plans/backup.py` unreadable<br>`Backend/app/gmp/meal_plans/backup.py` rotate | `Backend/tests/test_gmp_backup.py` test_export_restore_round_trip_into_an_empty_store_brings_back_the_same_plans<br>`Backend/tests/test_gmp_backup.py` test_an_interrupted_restore_never_shows_a_patient_without_the_later_hold, test_a_backup_that_mixes_patients_or_plans_is_refused_and_writes_nothing, test_verify_reads_every_plan_as_the_service_does_and_names_an_unreadable_one, test_a_failed_scheduled_backup_keeps_every_earlier_one_and_leaves_no_half_file<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_g2_after_a_total_loss_the_scheduled_backup_brings_back_plans_and_holds, SQLite and emulator. No platform backup exists |
| R33 | `Backend/Dockerfile`<br>`Backend/app/gmp/meal_plans/serve.py` main | `Backend/tests/test_gmp_serve.py` test_production_does_not_start_with_a_missing_or_invalid_configuration<br>`Backend/tests/test_gmp_container.py`<br>`Backend/integration/staging_check.py` against the hosted test service: 15 PASS, 1 NOT RUN (section 8). GitHub Actions also builds the image and starts it |
| R34 | `Backend/app/main.py` gmp_request_log<br>`Backend/app/routers/gmp_meal_plans.py` _pid<br>`Backend/app/gmp/meal_plans/metrics.py`<br>`Backend/app/gmp/meal_plans/monitor.py` Delivery | `Backend/tests/test_gmp_production_engineering.py` test_logs_contain_route_templates_and_pseudonymous_ids_only<br>`Backend/tests/test_gmp_monitoring.py` test_the_monitor_reports_a_real_failure_over_http_and_is_quiet_otherwise, test_an_alert_that_cannot_be_delivered_is_reported_kept_and_sent_later<br>`Backend/tests/test_gmp_storage_failures.py` test_storage_failures_refused_logins_and_repeats_are_counted_without_ids<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_g1_when_the_system_backend_stops_the_monitor_tells_somebody. The receiver was a local stand-in |
| R35 | `Backend/app/gmp/meal_plans/preflight.py` check<br>`Backend/app/gmp/meal_plans/release_inputs.py` load_pinned<br>`Backend/app/gmp/meal_plans/serve.py` main | `Backend/tests/test_gmp_preflight.py` test_each_production_misconfiguration_is_an_error<br>`Backend/tests/test_gmp_release_integrity.py` test_a_wrong_sha256_is_rejected<br>`Backend/tests/test_gmp_serve.py` test_it_serves_with_a_complete_configuration_and_nothing_is_released<br>Builder, start-up check and engine agree on the same release files |
| R36 | `Backend/app/gmp/meal_plans/rate_limit.py` SlidingWindowLimiter | `Backend/tests/test_gmp_production_engineering.py` test_endpoints_answer_429_with_retry_after<br>Active by default in the app's own flow, which it interrupted in the first audit (see R30) |
| R37 | `.github/workflows/ci.yml` | `Backend/tests/`<br>`ML/tests/`<br>All suites pass locally (`GMP_TEST_EVIDENCE.md`). GitHub Actions run 52766873999: all 9 jobs green for commit `2c5ce69`; 15 worksheet tests skipped. Run 52782371084: all 9 jobs green for commit `5c7bdf2` |
| R38 | `Backend/integration/run_dms_integration.py`<br>`Backend/integration/staging_check.py` | `Backend/tests/test_gmp_dms_integration.py` test_s01_complete_patient_bundle_crosses_the_real_connection_and_production_still_refuses<br>`Backend/tests/test_gmp_cross_backend_scenarios.py`<br>Local only |
| R39 | `ML/dms_ml/meal_plan/preservation.py` preserve_meal<br>`ML/dms_ml/meal_plan/preservation.py` preservation_options | `ML/tests/test_meal_plan.py` test_a_suitable_confirmed_meal_is_kept_exactly<br>`ML/tests/test_meal_plan.py` test_portion_adjustment_is_preferred_over_substitution<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_a1_a_confirmed_meal_travels_from_the_photo_to_the_stored_plan, test_a3_a_corrected_meal_replaces_the_earlier_version_and_a_change_is_recorded |
| R40 | `ML/dms_ml/meal_plan/templates.py` SubstitutionRule<br>`ML/dms_ml/meal_plan/preservation.py` preserve_meal<br>`ML/dms_ml/meal_plan/release.py` build_release | `ML/tests/test_meal_plan.py` test_one_substitution_is_used_when_no_portion_change_fits<br>`ML/tests/test_meal_plan_generation.py` test_unapproved_substitutions_are_never_used<br>`ML/tests/test_release.py` test_no_substitution_rule_can_be_released_while_no_reviewer_is_registered, test_a_wrong_substitution_rule_refuses_the_release<br>`ML/tests/test_unsuitable_food_exchange.py` test_the_one_food_with_the_patients_allergen_is_exchanged_and_the_plan_is_validated, test_no_plan_ever_contains_the_allergen_whatever_the_rules_say<br>`ML/tests/test_preservation_oracle.py` test_the_engine_and_the_separate_calculation_decide_the_same<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_a8_an_ingredient_is_replaced_only_under_an_approved_rule, test_a9_a_food_with_the_patients_allergen_is_exchanged_only_under_a_rule_for_that_case. Synthetic rules |
| R41 | `Patient_App/lib/gmp_food_preferences.dart`, `gmp_food_preferences_screen.dart`<br>`Backend/app/gmp/meal_plans/preferences.py` apply<br>`ML/dms_ml/meal_plan/builder.py` build_days_with_preferences | `ML/tests/test_food_preferences.py` test_a_liking_never_admits_a_food_the_patient_must_not_eat, test_a_dislike_never_costs_the_patient_one_of_their_own_meals<br>`Backend/tests/test_gmp_food_preferences.py` test_off_by_default_nothing_is_offered_stored_or_used<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_a10_food_preferences_kept_by_gmp_order_the_meals_and_never_beat_the_allergy<br>`Patient_App/test/gmp_food_preferences_test.dart`<br>`Backend/integration/gmp_food_preferences_live_test.dart`. Off by default; the screen is in DMS since `b7ad1d5` |
| R42 | `ML/dms_ml/meal_plan/assessment.py` slot_configuration_for<br>`ML/dms_ml/meal_plan/contracts.py` SlotConfiguration | `ML/tests/test_meal_plan.py` test_slot_configuration_rules<br>`ML/tests/test_meal_plan_generation.py` test_the_request_slots_come_from_the_patients_own_targets<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_b1_a_snack_slot_is_planned_within_its_targets_and_read_back, test_b6_four_snacks_a_day_and_several_confirmed_snacks |
| R43 | `Backend/app/gmp/meal_plans/orchestrator.py` _generate<br>`Backend/app/gmp/meal_plans/plan_store.py` visible_plan | `Backend/tests/test_gmp_meal_plans.py` test_failed_independent_validation_is_never_visible<br>`Backend/tests/test_gmp_meal_plans_firestore.py` test_staged_plan_is_invisible_until_the_state_commit<br>`Backend/tests/test_gmp_storage_failures.py` test_a_change_survives_the_failure_of_any_storage_operation<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_f3_a_storage_failure_leaves_the_current_plan_and_the_retry_creates_one_plan |
| R44 | `ML/dms_ml/meal_plan/contracts.py` _food_ref | `ML/tests/test_meal_plan.py` test_food_refs_reject_ing_ids_and_unknown_namespaces<br>`ML/tests/test_meal_plan_architecture.py` test_no_synthetic_ing_identifiers_in_the_library<br>All 25 foods in every stored full-chain plan are usda_fdc references |
| R45 | `Patient_App/lib/gmp_patient_info_screen.dart`<br>`Patient_App/lib/gmp_patient_info.dart` | `Patient_App/test/gmp_patient_info_test.dart`<br>`Backend/tests/test_gmp_cross_backend_scenarios.py` test_d1_what_the_patient_enters_is_what_gmp_receives; `Backend/integration/gmp_live_screens_test.dart` |

## 4. Evidence for R31: a real Firestore test project

Reported by the project owner from the terminal on 30 December 2026. Synthetic data only.

| Item | Value |
|---|---|
| Project | `gmp-verification-test`: dedicated, not production |
| Tested commit | `5c7bdf2` |
| Check before the deployment | `Backend/integration/check_test_project.py`: `CONFIRMED`, exit status 0 |
| Deployed, only to this project | `Backend/firestore.indexes.gmp.json` (4 indexes) and `Backend/firestore.gmp-test.rules`: "Deploy complete!" |

`Backend/tests/test_gmp_firestore_real_project.py` was run twice:

| Run | Result | Explanation |
|---|---|---|
| 1, minutes after the deployment | **8 failed, 7 passed** | All 8 failures: "a required index is missing or still being built" |
| 2, without a code change | **15 passed, 0 skipped**, 102.23 s, exit status 0 | The run that counts |

| Plan, run 2 | Created | Read |
|---|---|---|
| 7 days | 1.2 s | 0.3 s |
| 90 days | 3.9 s | 0.8 s |

- **Of the 15 tests, 8 use the real project.** The other 7 check the protections of the test file itself. The 8 that failed in run 1 are the 8 that need the project.
- **Condition for 100%:** 15 passed on a real non-production project. It is met by run 2.
- **Lesson from run 1:** a finished deployment does not mean finished indexes. Wait until all indexes show **Enabled** (`Backend/TESTING.md`, section 4a).
- **Not proven:** real sign-in, access by a signed-in user, the rules of DMS, hosting, and load from many patients.
- **Not in the repository:** the full test output and pictures of the console.
- **Production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.**

## 5. Evidence for R30: the merged app and the default request limits

**Proven:** the merged app (DMS commit `9140bfb`) against a local GMP server with the default limits, with synthetic data. **CI for this change is green:** [GitHub Actions run 52808451275](https://github.com/RandRabba/GMP/actions/runs/52808451275) (CI run 6), commit `b48808d`: all 9 jobs, including the patient app job with this test, in 4m 27s. A physical phone and a hosted server were not tested.

**The change in DMS**, reported by the project owner on 30 December 2026:

| Item | Value |
|---|---|
| Commit and merge | `9d6d28e`, merged into the `main` branch of DMS by pull request 1 as `9140bfb` |
| `flutter test test/gmp_rate_limit_test.dart` | 8 passed |
| First full `flutter test` | 510 passed, 4 skipped; 2 files failed to load, because `lib/firebase_options.dart` is not in the repository |
| Second full run, with a temporary dummy `firebase_options.dart` that was not committed | 588 passed, 4 skipped, 0 failed |

`9140bfb` differs from the earlier commit `8dfa309` only in the 6 files of the app change. The System Backend is the same.

**The test with the default limits**, run in temporary copies on 30 December 2026. `Backend/integration/gmp_rate_limit_live_test.dart` uses the app's screens and network code against a GMP server of its own, where `DMS_GMP_RATE_LIMITS` is not set. Nothing answers in place of the server.

| Checked on the screen | Meal replacement | Plan request |
|---|---|---|
| Requests accepted within one minute | 30 | 10 |
| The next request | Refused: 429 with `Retry-After` | Refused: 429 with `Retry-After` |
| Message | Shows the server's seconds | Shows the server's seconds |
| Buttons | Locked for the whole wait; a tap sends nothing | The same |
| After the wait | A meal check succeeds | A new plan is made |

| Run | Result |
|---|---|
| The new test alone, 3 times | 2 passed each time |
| The whole patient app job (`run_dms_integration.py --skip-scenarios --patient-app`) | 68 and 24 passed, 0 skipped; the 24 include the 2 new tests |
| **The same test with the app code of `8dfa309`** | **2 failed, as expected:** the server answered 429, and the app showed "Something went wrong. Please try again." |
| Dart analyzer | No issues |
| Cross-backend tests (SQLite) | 76 passed, 0 skipped |
| Backend tests of the limits, start check, staging check and replacement | 117 passed |

- **Not repeated here:** the full `flutter test` of DMS, the doctor page in a browser, and the app on an Android virtual device.
- **Not proven:** a physical phone, a hosted server, real sign-in, and a limit shared by several server instances.

## 6. Evidence for R17 and R41: Arabic names and food preferences

Run on 30 December 2026 on one computer, with synthetic patients and a release with synthetic settings. The first tests used a temporary copy of DMS commit `9140bfb` with GMP's files on top; the tests after the merge used DMS commit `b7ad1d5`. **[GitHub Actions run 52837700141](https://github.com/RandRabba/GMP/actions/runs/52837700141) (CI run 10), commit `0dd8111`: all 9 jobs green in 5m 15s, still against DMS `9140bfb`.** **CI against `b7ad1d5`:** [GitHub Actions run 52859088987](https://github.com/RandRabba/GMP/actions/runs/52859088987) (CI run 13), commit `e352174`: all 9 jobs green (reported by the project owner).

| Requirement | Before | Now | Why it is higher | Why it is not 100% |
|---|---|---|---|---|
| R17 | 30% | 60% | The missing part was the real names. All 39 foods and 19 meals now have one, supplied and reviewed by the project lead (D5-2) | No catalogue is released, so no patient can receive the names. Local dishes stay open |
| R41 | 30% (conservative 0%) | 60% (both) | D8 is (a), the screen is built and tested with live local servers, and it is merged in DMS | No catalogue is released, and the function is off |

**R41 followed the precedent of R30.** R30 stayed at 30% until its app change was merged in DMS, and so did R41: the merge was the missing part. It is done, so the declared rating is 60%, "built and locally verified". **The conservative rating is also 60%, by the standard used for R17.** Both have the same open point: no catalogue is released, so no patient can use the function yet. R17 is rated 60% in the conservative score with that point open, so a lower rating for R41 would use a second standard. That the function is off adds no missing part: it is a finished setting, and it stays off because no catalogue is released. The conservative rating was 0% while D8 was open and no screen existed, and 30% until the merge.

| Total | Calculation | Points of 94.5 | Percent |
|---|---|---|---|
| Declared | 70.90 + 2 x (0.6 - 0.3) + 1 x (0.6 - 0.3) = 70.90 + 0.60 + 0.30 | 71.80 | 76.0% |
| Conservative | 68.30 + 2 x (0.6 - 0.3) + 1 x (0.6 - 0) = 68.30 + 0.60 + 0.60 | 69.50 | 73.5% |

**Before the merge** (DMS `9140bfb` with GMP's files on top):

| Test run | Passed | Failed | Skipped |
|---|---|---|---|
| Engine (`ML`), full | 702 | 0 | 7 |
| Backend, full | 2305 | 0 | 309 |
| Cross-backend, SQLite | 76 | 0 | 0 |
| Patient app: widget tests | 111 | 0 | 0 |
| Patient app: with live local servers | 29 | 0 | 0 |
| Dart analyzer | No issues | | |

- **No new skip.** The 309 and 7 are the same as before: tests that need the Firestore emulator, a real test project, the DMS code or data files that are not in the repository. The cross-backend run covers 76 of the 309.
- **Proven for the names:** every food and meal has its supplied name, no unknown id is named, every name passes the text screen, and every English name and nutrient value is unchanged. The app shows Arabic in Arabic and English in English.
- **Proven for the preferences:** a choice made in the app is stored, the next plan follows it, and another patient does not see it. A liked food that the patient is allergic to is not planned, suggested or accepted. Disliking all 39 foods still gives a complete, validated plan. No portion and no target changes.

| Planted error | Noticed by |
|---|---|
| One name missing | `ML/tests/test_arabic_names.py` |
| Two names swapped | The same |
| A liked food passes the allergy filter | The engine test and the live test. The independent validator also refused such a plan |
| A disliked food is excluded | The engine test and the live test |
| A failed save loses the choices | `Patient_App/test/gmp_food_preferences_test.dart` |
| The entry is shown while the function is off | The same |

**After the merge** (30 December 2026; a new temporary export of DMS `b7ad1d5`):

| Item | Result |
|---|---|
| Merge in DMS | Pull request 2, `main` is now `b7ad1d5`. It differs from `9140bfb` only in the 4 GMP files of `patient_interface` |
| Comparison (`check_integration.py`) | All 19 GMP app files are identical in DMS. The list of exceptions is empty |
| Dart analyzer | No issues |
| Patient app: widget tests | 111 passed, 0 failed, 0 skipped |
| Patient app: with live local servers, including the 5 food preferences tests | 29 passed, 0 failed, 0 skipped |
| Cross-backend, SQLite | 76 passed, 0 failed, 0 skipped |
| Full DMS app suite, reported by the project owner | 631 passed, 4 skipped, 0 failed: 553 in the full run, and 78 layout tests with a temporary `firebase_options.dart` that was deleted |

- **Not proven:** a physical phone or virtual device, a hosted server, real sign-in, and a released catalogue.

## 7. Rating rule for R33, recorded before the first hosted run

Recorded on 30 December 2026. At this moment no GMP or DMS test service is hosted and no run has been made. The general rubric does not change; this rule says what it means for R33. "Exit status", PASS and NOT RUN are those of `Backend/integration/staging_check.py` (16 checks).

| Rating | Condition |
|---|---|
| 0% | No hosted service, or only one of the two test services answers over https |
| 30% | Both test services answer over https, but any check of `staging_check.py` fails, or a check other than `isolation` is NOT RUN |
| 60% | Exit status 3 with 15 PASS and only `isolation` NOT RUN, because it needs a clinical release. The unedited report is saved |
| 100% | Exit status 0, 16 PASS |

- **Conservative rating:** 30% in the 60% case.
- **R38 does not change** through this test.
- **Today:** R33 is 0% in both scores. The totals stay 71.80 (76.0%) declared and 69.50 (73.5%) conservative.
- **What the 60% case would add:** 1.2 points declared and 0.6 conservative. It is not counted.
- The steps are in `GMP_RENDER_TEST_GUIDE.md`.

## 8. Evidence for R33: the first hosted run

Run on 31 December 2026, about 00:24 to 01:00 (Asia/Hebron), with synthetic accounts only. The rule in section 7 was pushed in commit `e3cc233` before the run and has not been changed since. Its line "Today" describes 30 December.

**Result by the rule: 60% declared, 30% conservative.** Exit status 3, 15 PASS, 0 FAIL, and only `isolation` NOT RUN.

| Evidence | Value |
|---|---|
| Unedited report | [`staging-report-20261231-004127.json`](staging-report-20261231-004127.json), a copy of the original, byte for byte |
| SHA256 | `77B20D78E1AD7BDC3A8243FF7185780FF7696B6B846B826EF6A87FC7EA7F4D50`. The file has Windows line endings (CRLF); a copy with other line endings has another hash |
| Read from the report | Project `gmp-render-test`, kind "hosted service", 16 checks, slowest answer 1.81 s, a request after 70 s without traffic worked. Finished at 22:42:53 UTC on 30 December, which is 00:42:53 on 31 December in Hebron |
| Secrets in the report | None found: no account address, password, token or key |

Reported by the project owner; not visible in the report:

| Item | Value |
|---|---|
| Host | Render Free, region Frankfurt; no payment card was requested |
| DMS test copy | `https://dms-gmp-test.onrender.com`, commit `b7ad1d5`, deployed in 1m 28s; `/health/firebase` answered `connected` |
| GMP | `https://gmp-render-test.onrender.com`, commit `e3cc233`, Docker, deployed in 45.2s; `/gmp/health` answered `ok` with `production_inputs_ready` False |
| Firebase | Project `gmp-render-test`, Spark plan |
| Exit status | 3 |
| Cleanup | Both services were suspended, and both addresses stopped answering. The 3 synthetic accounts were deleted. The service account key was deleted and then refused (`RefreshError`), and the local key file was deleted. Both Render services were deleted |
| Left in the project | Synthetic documents in `gmpServiceAssertions`, `gmp_mealplan_requests` and `gmp_mealplan_snapshots` |

| Total | Calculation | Points of 94.5 | Percent |
|---|---|---|---|
| Declared | 71.80 + 2 x (0.6 - 0) | 73.00 | 77.2% |
| Conservative | 69.50 + 2 x (0.3 - 0) | 70.10 | 74.2% |

**Limits:**

- **A short run on a free host with synthetic data.** Nothing is hosted now.
- **Not production:** production Firestore remains untested, and nothing was deployed to `dmsa-d5604`.
- **Not load:** one caller, and no test over a longer time.
- **Not a phone:** the patient app was not used, so R38 stays at 30%.
- **Not a clinical release:** a plan request was refused, as intended. No plan was made on the hosted service.
- **`isolation` was not run:** there was no plan of another patient to try. The report says that the hold is protected. That one patient cannot read another patient's plan is tested only locally.

## 9. Allergy notice: a fix without a score change

1 January 2027. **No score, weight or rule changed:** 73.00 declared and 70.10 conservative, of 94.5 points.

**The problem:** a plan stayed on the screen without a warning when an allergy was recorded after the plan was made.

**The fix:** GMP compares the patient's allergy information now with the information that the plan was made from, and answers `unchanged`, `changed` or `not_checked`. After a change the app hides the meals and says that the plan must not be followed. When the comparison is not possible, it shows the plan with a warning. A notice stands above every plan. The app asks again when the patient comes back to the plan or to the app.

| Item | Result |
|---|---|
| Merge in GMP | Pull request 1, merge commit `db785b1`. Its 9 checks were green (reported by the project owner); they used DMS `b7ad1d5` |
| Merge in DMS | Pull request 3, merge commit `fd4c18e`. It differs from `b7ad1d5` only in 8 GMP files of `patient_interface` |
| Full DMS app suite before the merge, reported by the project owner | Analyzer without issues; 676 passed, 4 skipped (they need local servers) |

Before the merge, on one computer, with a temporary copy of DMS `b7ad1d5` and GMP's files on top:

| Item | Result |
|---|---|
| Backend | 2361 passed, 310 skipped (they need an emulator, a real test project or the DMS servers) |
| ML | 702 passed, 7 skipped |
| Firestore tests with a local emulator | 388 passed, 8 skipped (they need a real project) |
| Two planted errors: a change treated as "unchanged", and the notice removed | Both found by the tests |

After the merge, on the same computer, with a new temporary clone of DMS `fd4c18e`:

| Item | Result |
|---|---|
| Comparison (`check_integration.py`) | All 21 GMP app files are identical in DMS. The list of exceptions is empty |
| Dart analyzer | No issues |
| Patient app: widget tests | 156 passed, 0 failed; 4 end-to-end files are skipped here and run in the next line |
| Patient app: with live local servers | 30 passed, 0 failed, 0 skipped |
| Cross-backend, SQLite | 77 passed, 0 failed, 0 skipped |

**Limits:**

- **CI against `fd4c18e` is green:** pull request 2, commit `e80137c`: 9 checks green, merged as `6f976d0` (reported by the project owner).
- **No doctor's review:** the texts, and hiding the meals, are drafts (`GMP_OWNER_DECISION_FORM.md`, section 8).
- **No real phone was used** in these tests, and no virtual device. The tests on a phone came later (section 10). Coming back to the app was simulated in the widget tests. All data is synthetic.

## 10. Tests on a real phone

2 January 2027. **No score, weight or rule changed.** R38 stays at 30%.

Phone: OPPO A74 (CPH2219), Android 13, ColorOS 13, connected by USB. `Backend/integration/gmp_device_test.dart` ran against DMS `fd4c18e` from a temporary clone.

| Run | Started (time of the phone) | GMP | Result |
|---|---|---|---|
| 1 | 00:01 | commit `6f976d0` | 4 passed, 0 failed, 0 skipped: sign-in page and plan with a replaced lunch, patient information, Arabic, a failure and a hold |
| 2 | 00:11 | `6f976d0` with the new test for the allergy notice, which was not committed yet | 5 passed, 0 failed, 0 skipped: the same four and the allergy notice |

**The new test** uses a synthetic patient of its own. The notice stands above the plan. When GMP gets no answer from the System Backend, the plan stays with a warning. After the patient enters an allergy in the app, the meals and the replace buttons are gone, in English and in Arabic (right to left). Nothing overflowed at the phone's text size (90%). With one planted error, where the meals stay visible after the change, this test failed on the same phone and the other four passed.

| Part | Real or not |
|---|---|
| Phone, Android, installation, the whole app | Real, as a debug build |
| GMP and System Backend | Their real code, as local test servers on one computer |
| Network | Real HTTP, but over the USB cable; no Wi-Fi, no internet and no HTTPS |
| Sign-in | **Not real:** a test session. Firebase had made-up settings and no network |
| Data | **Not real:** synthetic patients, foods and settings |
| Typing | **Not real:** the test entered the text; the phone's keyboard was not tested |
| "No answer from the System Backend" | Caused by the test server's own switch, which sends GMP to an address where nothing answers |

**Limits:** one phone and one debug build. Real sign-in, hosted servers, a mobile network and a release build are not tested. Sending the app to the background and back was not tested on the phone. No doctor has reviewed the texts.

## 11. Fifteen more candidate foods and seven draft meals, without a score change

2 January 2027. **No score, weight or rule changed.** Fifteen foods were added as candidates, 13 from USDA SR Legacy (April 2018) and 2 from USDA Foundation Foods: [source, foods and limits](GMP_SR_LEGACY_CANDIDATE_SOURCE.md). GMP now has 54 candidate foods. The new ones are not reviewed or approved, and their allergens are unknown. A release leaves out every one of them, whatever its source, until its food review is approved. The project lead confirmed their Arabic names, so all 54 foods and all meals have one; R17 stays at 60%, because no catalogue is released. The 39 earlier foods, the 19 earlier meals and their hashes are unchanged.

Seven local meals made from these foods were added the same day, so GMP now has 26 draft meals. They are drafts: the amounts are engineering drafts for review, nobody has reviewed them, and none is released while one of its foods has no approved review.

## 12. Plans for patients with an allergy, without a score change

2 January 2027. **No score, weight or rule changed:** 73.00 declared and 70.10 conservative, of 94.5 points. Nothing was approved.

**Decisions of the project lead, 2 January 2027. They are project decisions; no professional has reviewed them.** An allergy that the patient enters is used at once. After a change GMP makes a new plan. Dietary restrictions are not supported in this version, but a recorded one is respected. GMP offers no fava beans, because of the risk in G6PD deficiency.

| Item | State |
|---|---|
| Allergen evidence for the 15 added foods | 130 candidate statements in a file of their own; what is not stated stays unknown |
| Fava beans (food 173753, meal RCP-0105) | Withdrawn, records kept. The numbers in section 11 are from before: now 54 candidate foods with 1 withdrawn, and 30 draft meals with 1 withdrawn |
| Four new draft meals | RCP-0107, RCP-0108, RCP-0109, SNK-0110; all need a review |
| New plan after a changed allergy | Built in GMP (`POST /gmp/meal-plans/renew`). The app does not call it yet |
| The 39 first foods, the 19 first meals, their evidence and hashes | Unchanged |

**Plans with synthetic approvals, 7 days:** when the variety rule allows a meal 7 times in 7 days, 13 of the 14 allergen groups, milk with gluten, and milk with tree nuts get a valid plan. Fish does not: one meal is left for lunch and dinner together. When the rule allows 4 times, no allergy gets a plan, because only one lunch is left.

**Limits:** all of this is synthetic and was tested on one computer. DMS and the app need changes first (`Backend/integration/DMS_INTERFACES.md`, part 4). Decision REL-2 must be "ingredient_level", or patients with an allergy get no plan. More lunches are needed.

## 13. Four more draft meals for patients with an allergy, without a score change

2 January 2027. **No score, weight or rule changed:** 73.00 declared and 70.10 conservative, of 94.5 points. Nothing was approved.

The project lead chose RCP-0207, RCP-0208 and RCP-0209 (lunch and dinner) and SNK-0111 (snack), with their amounts and Arabic names. They are drafts, and nobody has reviewed them. GMP now has 34 draft meals, 1 of them withdrawn ([ingredients and nutrition](GMP_SR_LEGACY_CANDIDATE_SOURCE.md)). They use existing foods and existing evidence only; no food, evidence, policy or engine rule changed, and the 30 earlier meals are unchanged. SNK-0111 uses only foods of the first 39, so it follows the release settings; the other three wait for the review of their foods.

**Plans with synthetic approvals, 7 days:** all 14 allergen groups, milk with gluten, and milk with tree nuts get a valid plan, both when a meal may be used 7 times in 7 days and when it may be used 4 times. This replaces the result in section 12, where fish got no plan and no allergy got one at 4 times.

**Limits:** all of this is synthetic and was tested on one computer. With a limit of 3, six of the 16 cases get no plan: breakfasts are missing for gluten, eggs, tree nuts and both pairs, and lunches and dinners for fish. The variety rule and decision REL-2 are still open, and DMS and the app still need their changes (section 12).
