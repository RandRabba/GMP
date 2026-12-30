# GMP: security and safety review

29 December 2026. This is a review of the code and its tests by the assistant that also worked on them. **It is not an independent security audit or a clinical safety assessment.** Both are needed before real patients use GMP.

Test names without a path are in `Backend/tests/`. `CB` means `test_gmp_cross_backend_scenarios.py`.

## 1. Patient safety

| Rule | How it is enforced | Proof |
|---|---|---|
| Nothing unapproved reaches a patient | Production accepts only registered releases with a matching SHA-256. All registries are empty, so every request is refused | CB `test_a4_...`, `test_a5_...`; `test_gmp_release_integrity.py` |
| Every plan is validated separately | The plan is checked again before it becomes visible | `test_gmp_meal_plans.py` `test_failed_independent_validation_is_never_visible` |
| A known allergen is never offered | Foods are filtered before meals are chosen, and again at each replacement | CB `test_c2_...`, `test_c3_...`, `test_c7_...` |
| A restriction is honoured only with evidence | A food is used only when it is confirmed for the restriction. Without data the plan is refused | CB `test_c5_...`, `test_h5_...` |
| Targets are never guessed | Missing sex, height or weight, or an unregistered protocol, leads to a refusal. Targets entered by a doctor come first | CB `test_h1_...`, `test_h2_...` |
| A contradictory or incomplete protocol gives no targets | Protein, fat and carbohydrate that cannot add up to the energy are refused. The tool refuses every undecided value | `ML/tests/test_target_protocol.py`; CB `test_h6_...` |
| Approved values are used exactly as written | A value of the wrong kind (for example text instead of a number) is refused and never converted. Release files with a future date are refused | `ML/tests/test_target_protocol.py`; `ML/tests/test_release.py` |
| A calculated target belongs to the exact approved protocol | Generation and the separate validation both compare the SHA-256 of the protocol's content with the registered one | `ML/tests/test_target_protocol.py` `test_the_independent_validator_checks_the_protocol_content_too`; CB `test_h6_...` |
| Unknown is never "safe" or zero | Missing allergy answers, medications or nutrients stay "unknown" and lead to a refusal | CB `test_d5_...`; `test_gmp_nutrient_honesty.py` |
| One regeneration, then a hold | The first critical reading creates one new plan. If readings stay critical, a hold stops new plans and replacements | `test_gmp_meal_plans.py` `test_still_critical_after_the_attempt_sets_a_hold_and_blocks_generation` |
| A hold is never lost | Checked under simultaneous requests, storage failures, interrupted restores and a restore after a total loss | `test_gmp_storage_failures.py`; `test_gmp_backup.py`; CB `test_g2_...` |
| Only the linked doctor clears a hold | Checked with the System Backend each time; a written reference is required | CB `test_e1_...`, `test_e2_...`; 13 browser tests |

No threshold, nutrition rule, allergy decision or policy value was changed in this task.

## 2. Access and data protection

| Topic | State | Proof |
|---|---|---|
| Patient sign-in | Firebase token required; a patient sees only their own data | `test_gmp_meal_plans.py` `test_patient_isolation`; `test_gmp_dms_integration.py` S07, S08 |
| Doctor access | Exactly three functions (decision D1). Assessment, plan and replacement views are removed | CB `test_e3_...`; browser test 10 |
| Calls between the backends | Signed, short-lived, single use, for one purpose and one patient | `test_gmp_dms_integration.py` S09 |
| Logs and counters | No names, ids, tokens or health data. Audit lines use pseudonymous ids | `test_logs_contain_route_templates_and_pseudonymous_ids_only`; `test_storage_failures_refused_logins_and_repeats_are_counted_without_ids` |
| Causes of storage failures | Logged with operation, collection and error type, never with an id or the error's own text | `test_gmp_firestore_timeouts.py` `test_the_log_names_the_cause_of_a_firestore_failure_without_ids` |
| Outage of Google's sign-in certificates | 503 "try again", never "sign in again". Nobody is accepted unchecked, and an expired certificate is never used | `test_gmp_service_protection.py` `test_a_certificate_outage_answers_503_and_never_tells_the_patient_to_sign_in_again` |
| Oversized and malformed requests | More than 5 MB: 413, before sign-in is checked and before the body is in memory. Malformed: 422 | `test_gmp_service_protection.py` `test_an_oversized_body_is_refused_before_it_is_in_memory` |
| Direct access to the database | Today's rules of DMS, and the rules for a test project, refuse every client on all 9 GMP collections, also a signed-in patient | `test_gmp_firestore_rules.py`, on the emulator |
| Contents of the container | Fixed base image; every package with its SHA-256; no local key, `.env` or database can get in | `test_gmp_container.py` `test_local_secrets_and_databases_never_reach_the_image` |
| Restriction labels in a release | Each names its source and licence; "vegan" for a food in which milk is present refuses the release | `test_release.py` `test_an_attribute_that_the_allergen_evidence_contradicts_refuses_the_release` |
| Rate limits | On by default; production does not start with them off | `test_endpoints_answer_429_with_retry_after`; `test_gmp_preflight.py` |
| Configuration | Production does not start with missing, weak or repeated secrets, a local address, http, a storage emulator, a wrong key file, or demo mode | `test_gmp_serve.py`; `test_gmp_preflight.py` |
| Alerts | Sent only over https, with their own token, without patient data; redirects are not followed | `test_gmp_monitoring.py` `test_every_alert_is_delivered_once_with_its_own_token_and_no_other_secret` |
| Release files | Duplicate keys, changed content and wrong hashes are refused | `test_gmp_release_strict_json.py`; `test_gmp_release_integrity.py` |
| Secrets and patient data in the repository | None found by a search for file names and known key patterns. This is not a complete audit | Section 4 |

## 3. Known gaps

| Gap | Risk | What closes it |
|---|---|---|
| **DMS sends no glucose events, and nothing classifies readings as critical** | The regeneration and the hold never happen for real patients | Decision D7 and a change in DMS |
| **The hold page is not installed in DMS** | A doctor has no screen to clear a hold | Install the prepared page |
| Firestore's access rules tested only on the emulator | The rules deployed in a real project could differ from the tested file | Run the prepared tests on a real project; they try to read every GMP collection without sign-in |
| Real sign-in never tested | Unknown problems with real Firebase tokens and revocation | A non-production Firebase project |
| Backup files contain patient data and are not encrypted by the tool | Disclosure if a file is copied | Encrypted storage with limited access |
| Rate limits count separately on each server instance | Several instances together allow more requests than intended | A shared limit, or one instance |
| Alerts are sent only to an address that nobody has provided yet | A failure may go unnoticed | An alert service and the people behind it |
| Older DMS routes are still in this backend | More to protect | Decision PL-06 |
| Some glucose cases are not decided: late readings after a normal one, future dates, a hold without a plan | The current behaviour is a proposal, not an approved rule | Doctor's decision |
| No retention period | Patient data are kept without a limit | Decision D9 |
| No independent review | The author may have missed problems | A security and a clinical reviewer |

## 4. Search for secrets and real data

All changed and new files were searched for private keys, service accounts, access tokens, credential files and databases. Nothing was found. Values that look like secrets in the tests are invented for the tests. The production registries are empty.
