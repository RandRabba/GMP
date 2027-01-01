# GMP: Patient app files (Flutter, `patient_interface/`)

These are the GMP files of the canonical DMS patient app.

**This folder is not a Flutter project.** The app is `patient_interface/` in the DMS repository (`DMS-Backend`). Sign-in, theme, translations, app state and package dependencies belong to that app and are not duplicated here, so do not add a `pubspec.yaml` or run `flutter pub get` in this folder.

## Files

| Path | Contents |
|---|---|
| `lib/gmp_meal_plan.dart` | API client and models: plan request, active plan, history, status, replacement. |
| `lib/gmp_meal_plan_screen.dart` | Request a 7 / 14 / 30 / 90-day plan, view it day by day, history, hold card. |
| `lib/gmp_meal_replacement_screen.dart` | Choose a meal, see the calculated nutrition and suitability, confirm. |
| `lib/gmp_allergy.dart` | The allergy notice and warnings next to a plan, with their English and Arabic texts. |
| `lib/gmp_patient_info.dart`, `lib/gmp_patient_info_screen.dart` | The information GMP uses (allergies, restrictions, sex, measurements). |
| `lib/gmp_food_preferences.dart`, `lib/gmp_food_preferences_screen.dart` | Foods the patient likes or dislikes: client and screen. They change the order of meals only. |
| `lib/gmp_errors.dart` | The message and the waiting time when GMP limits requests (HTTP 429). |
| `lib/gmp_demo.dart` | Demo mode with a local demo backend. |
| `test/gmp_*_test.dart` | Widget and end-to-end tests (fake HTTP clients, synthetic data). |
| `patches/gmp_app_integration_hooks.patch` | The small changes to existing app files: navigation entries in `auth_screen.dart`, `profile_screen.dart`, `next_plan.dart`, and the GMP texts (English / Arabic) in `l10n.dart`. The DMS repository already contains these changes; the patch applies them to the DMS code at its base `b1d2ee2` (from the DMS root: `git apply <path to GMP>/Patient_App/patches/gmp_app_integration_hooks.patch`). |
| `check_integration.py` | Compares these files with the app, and analyzes and tests them in a temporary copy of it (see below). |
| `not_in_dms_yet.json` | The GMP files that the DMS app does not contain yet. **Now:** the files of the allergy notice (see below). `check_integration.py` reports listed files as such; every other difference fails. |
| `patches/optional_rate_limit_429.patch` | **Applied, kept as history:** the clear message for "too many requests" (HTTP 429). It was made for DMS commit `8dfa309` and is in DMS since `9d6d28e`, merged as `9140bfb`. Do not apply it again to a current DMS. |

## Not in DMS yet: the allergy notice

Made for DMS commit `b7ad1d5`. Copy these files into `patient_interface/`:

| File | Change |
|---|---|
| `lib/gmp_allergy.dart` | new; holds its own English and Arabic texts |
| `lib/gmp_meal_plan.dart` | changed: reads `allergy_check` from the backend's answers |
| `lib/gmp_meal_plan_screen.dart` | changed: notice, warnings, hidden meals, new check when the patient comes back to the screen or to the app, allergy text in a refusal |
| `lib/gmp_meal_replacement_screen.dart` | changed: notice, warnings, allergy text |
| `test/gmp_allergy_test.dart` | new |
| `test/gmp_meal_plan_test.dart`, `test/gmp_demo_test.dart`, `test/gmp_demo_e2e_test.dart` | changed: the new allergy text; a higher test screen, because the notice stands above the plan |

No shared DMS file changes and no package is added. After the merge, empty `not_in_dms_yet.json` and update its test in `../Backend/tests/test_gmp_patient_app_check.py`, and set `DMS_COMMIT` in `.github/workflows/ci.yml`.

What the patient sees with a plan:

| Answer of the backend (`allergy_check`) | Screen |
|---|---|
| `unchanged` | the notice and the plan |
| `changed` | the notice and "Do not follow this plan"; no meals and no replace buttons |
| `not_checked`, missing or unknown | the notice, a warning and the plan. A change that this screen already knows stays shown |

**Drafts:** all these texts, and hiding the meals after a change, still need a doctor's review. The questions are in `../Audits_And_Reports/GMP_OWNER_DECISION_FORM.md`, section 8.

## Merged in DMS: food preferences

Made for DMS commit `9140bfb` and merged by pull request 2 as `b7ad1d5`. It changed only these four files of `patient_interface/`:

| File | Change |
|---|---|
| `lib/gmp_food_preferences.dart` | new |
| `lib/gmp_food_preferences_screen.dart` | new; holds its own English and Arabic texts |
| `lib/gmp_meal_plan_screen.dart` | changed: the entry to the new screen, shown only while the backend has the function on |
| `test/gmp_food_preferences_test.dart` | new |

No shared DMS file changed and no package was added. `DMS_COMMIT` in `.github/workflows/ci.yml` is this commit. The function is off by default. When to switch the function on: `../Backend/DEPLOYMENT.md`, section 2.

## Installing

To use the files, copy `lib/` and `test/` into `patient_interface/` and apply the hooks patch. The two texts for "too many requests" in `l10n.dart` are newer than that patch. Add them with `git apply --ignore-whitespace --include=patient_interface/lib/l10n.dart <path of optional_rate_limit_429.patch>`. A DMS at `b7ad1d5` or later already contains all of this.

The app's Firebase configuration is not included here; it stays in `patient_interface/`.

## Changing GMP's Flutter code

1. Edit and run the code in the full app: open `DMS-Backend/patient_interface` in its own VS Code window. Dart errors are shown there as usual.
2. Copy the changed `gmp_*` files to this folder, so both copies stay identical. Changes to shared app files belong in the DMS repository; if they are GMP hooks, update the hooks patch too.
3. From the GMP folder, run:

```
python Patient_App/check_integration.py                    # are the two copies identical?
python Patient_App/check_integration.py --analyze --test   # also run the Dart analyzer and the GMP widget tests
```

`--analyze` also covers the four Dart tests in `Backend/integration`. For these files in VS Code, see `Backend/TESTING.md`, section 7. The end-to-end tests are skipped here. To run them against local test servers, use `Backend/integration/run_dms_integration.py --patient-app` (`Backend/TESTING.md`, section 5); with `--device` it runs the whole app on an Android virtual device.

The check never changes the app. It needs Flutter on `PATH` and an app whose packages were already fetched. If the app is not in `../DMS-Backend/patient_interface`, add `--app <path>`.

### Why VS Code shows no Dart errors for this folder

`.vscode/settings.json` excludes only `Patient_App` from Dart analysis, because imports of the app's own files cannot resolve here (they caused more than 2,000 false errors). **Real errors in this copy are therefore not shown in the GMP window either**, so run the check with `--analyze` before committing.

The setting works when the GMP folder is opened on its own. In a workspace with several folders, the Dart extension does not apply it; use separate windows for GMP and the app.
