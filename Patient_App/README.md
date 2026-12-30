# GMP: Patient app files (Flutter, `patient_interface/`)

These are the GMP files of the canonical DMS patient app.

**This folder is not a Flutter project.** The app is `patient_interface/` in the DMS repository (`DMS-Backend`). Sign-in, theme, translations, app state and package dependencies belong to that app and are not duplicated here, so do not add a `pubspec.yaml` or run `flutter pub get` in this folder.

## Files

| Path | Contents |
|---|---|
| `lib/gmp_meal_plan.dart` | API client and models: plan request, active plan, history, status, replacement. |
| `lib/gmp_meal_plan_screen.dart` | Request a 7 / 14 / 30 / 90-day plan, view it day by day, history, hold card. |
| `lib/gmp_meal_replacement_screen.dart` | Choose a meal, see the calculated nutrition and suitability, confirm. |
| `lib/gmp_patient_info.dart`, `lib/gmp_patient_info_screen.dart` | The information GMP uses (allergies, restrictions, sex, measurements). |
| `lib/gmp_food_preferences.dart`, `lib/gmp_food_preferences_screen.dart` | **Not in DMS yet.** Foods the patient likes or dislikes: client and screen. They change the order of meals only. |
| `lib/gmp_errors.dart` | The message and the waiting time when GMP limits requests (HTTP 429). |
| `lib/gmp_demo.dart` | Demo mode with a local demo backend. |
| `test/gmp_*_test.dart` | Widget and end-to-end tests (fake HTTP clients, synthetic data). |
| `patches/gmp_app_integration_hooks.patch` | The small changes to existing app files: navigation entries in `auth_screen.dart`, `profile_screen.dart`, `next_plan.dart`, and the GMP texts (English / Arabic) in `l10n.dart`. The DMS repository already contains these changes; the patch applies them to the DMS code at its base `b1d2ee2` (from the DMS root: `git apply <path to GMP>/Patient_App/patches/gmp_app_integration_hooks.patch`). |
| `check_integration.py` | Compares these files with the app, and analyzes and tests them in a temporary copy of it (see below). |
| `not_in_dms_yet.json` | The GMP files that the DMS app does not contain yet. `check_integration.py` reports them as such; every other difference fails. |
| `patches/optional_rate_limit_429.patch` | **Applied, kept as history:** the clear message for "too many requests" (HTTP 429). It was made for DMS commit `8dfa309` and is in DMS since `9d6d28e`, merged as `9140bfb`. Do not apply it again to a current DMS. |

## Waiting for the merge in DMS: food preferences

Made for DMS commit `9140bfb`. Copy these four files into `patient_interface/`:

| File | Change |
|---|---|
| `lib/gmp_food_preferences.dart` | new |
| `lib/gmp_food_preferences_screen.dart` | new; holds its own English and Arabic texts |
| `lib/gmp_meal_plan_screen.dart` | changed: the entry to the new screen, shown only while the backend has the function on |
| `test/gmp_food_preferences_test.dart` | new |

No shared DMS file changes, no package is added and no patch is needed. After the merge, remove the entries from `not_in_dms_yet.json` (the check fails until then) and set `DMS_COMMIT` in `.github/workflows/ci.yml` to the new commit. When to switch the function on: `../Backend/DEPLOYMENT.md`, section 2.

## Installing

To use the files, copy `lib/` and `test/` into `patient_interface/` and apply the hooks patch. The two texts for "too many requests" in `l10n.dart` are newer than that patch. Add them with `git apply --ignore-whitespace --include=patient_interface/lib/l10n.dart <path of optional_rate_limit_429.patch>`. A DMS at `9140bfb` or later already contains all of this, except the files listed in `not_in_dms_yet.json`.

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
